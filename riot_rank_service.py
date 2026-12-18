import json
import os
import queue
import sqlite3
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from urllib.parse import quote, urlsplit

import requests


_APP_NAME = "LoLMonitor"
_CONFIG_FILENAME = "riot_api_key.json"
_API_TIMEOUT = 8
_MIN_REQUEST_INTERVAL = 1.21
_CACHE_TTL_SECONDS = 6 * 60 * 60
_SUPPORTED_REGIONS = {
    "br1", "eun1", "euw1", "jp1", "kr", "la1", "la2", "na1",
    "oc1", "ph2", "ru", "sg2", "th2", "tr1", "tw2", "vn2",
}
_REGIONAL_ROUTES = {
    "br1": "americas",
    "la1": "americas",
    "la2": "americas",
    "na1": "americas",
    "eun1": "europe",
    "euw1": "europe",
    "ru": "europe",
    "tr1": "europe",
    "jp1": "asia",
    "kr": "asia",
    "oc1": "sea",
    "ph2": "sea",
    "sg2": "sea",
    "th2": "sea",
    "tw2": "sea",
    "vn2": "sea",
}
_QUEUE_LABELS = {
    "RANKED_SOLO_5x5": "Solo/Duo",
    "RANKED_FLEX_SR": "Flex",
}
_RANK_CACHE = {}
_RANK_CACHE_LOCK = threading.Lock()
_REQUEST_LOCK = threading.Lock()
_LAST_REQUEST_AT = 0.0
_RANK_JOB_QUEUE = queue.Queue()
_RANK_JOB_LOCK = threading.Lock()
_RANK_JOB_THREAD = None
_RANK_JOB_STATUS = {
    "state": "idle",
    "message": "",
    "completed": 0,
    "total": 0,
    "updatedAt": None,
}


class RiotRankError(Exception):
    def __init__(self, message, status_code=None, retry_after=None):
        super().__init__(message)
        self.status_code = status_code
        self.retry_after = retry_after


def _is_uuid(value):
    try:
        uuid.UUID(value)
    except (AttributeError, TypeError, ValueError):
        return False
    return True


def _usable_puuid(value):
    if not isinstance(value, str) or not value.strip():
        return None
    value = value.strip()
    return None if _is_uuid(value) else value


def _usable_summoner_id(value):
    if value is None or isinstance(value, bool):
        return None
    value = str(value).strip()
    if not value or value.isdigit() or _is_uuid(value):
        return None
    return value


def _config_path():
    if getattr(sys, "frozen", False):
        data_dir = os.environ.get("LOCALAPPDATA") or os.path.join(
            os.path.expanduser("~"), "AppData", "Local"
        )
        return os.path.join(data_dir, _APP_NAME, _CONFIG_FILENAME)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), _CONFIG_FILENAME)


def _load_config():
    try:
        with open(_config_path(), "r", encoding="utf-8") as config_file:
            config = json.load(config_file)
    except FileNotFoundError:
        return {"api_key": None, "region": "euw1"}
    except (OSError, ValueError) as error:
        raise RiotRankError(f"Impossible de lire la configuration Riot : {error}") from error
    if not isinstance(config, dict):
        raise RiotRankError("Le fichier de configuration Riot est invalide.")
    api_key = config.get("api_key")
    region = str(config.get("region") or "euw1").casefold()
    if api_key is not None and (not isinstance(api_key, str) or not api_key.strip()):
        raise RiotRankError("La clé Riot enregistrée est invalide.")
    if region not in _SUPPORTED_REGIONS:
        raise RiotRankError("La région Riot enregistrée n’est pas prise en charge.")
    return {"api_key": api_key.strip() if api_key else None, "region": region}


def get_rank_settings():
    config = _load_config()
    return {"configured": bool(config["api_key"]), "region": config["region"]}


def _request_purpose(url):
    path = urlsplit(url).path
    if "/lol/match/v5/matches/" in path:
        return "la lecture du détail de partie Match-V5"
    if "/summoners/" in path:
        return "la résolution du Summoner ID"
    if "/accounts/by-puuid/" in path:
        return "la lecture du Riot ID"
    if "/accounts/by-riot-id/" in path:
        return "la résolution du Riot ID"
    if "/league/v4/entries/" in path:
        return "la lecture des rangs"
    return "l’endpoint Riot demandé"


def _request_json(url, api_key):
    global _LAST_REQUEST_AT
    with _REQUEST_LOCK:
        wait = _MIN_REQUEST_INTERVAL - (time.monotonic() - _LAST_REQUEST_AT)
        if wait > 0:
            time.sleep(wait)
        _LAST_REQUEST_AT = time.monotonic()
    try:
        response = requests.get(
            url,
            headers={"X-Riot-Token": api_key},
            timeout=_API_TIMEOUT,
        )
    except requests.RequestException as error:
        raise RiotRankError("Impossible de joindre l’API Riot.") from error

    if response.status_code == 404:
        return None
    if response.status_code == 401:
        raise RiotRankError(
            f"La clé Riot est invalide ou expirée pendant {_request_purpose(url)}.",
            status_code=401,
        )
    if response.status_code == 403:
        raise RiotRankError(
            f"L’API Riot a refusé {_request_purpose(url)} (HTTP 403). "
            "La clé peut être expirée/invalide ou l’endpoint non autorisé.",
            status_code=403,
        )
    if response.status_code == 429:
        retry_after = response.headers.get("Retry-After")
        try:
            retry_after = max(1, min(300, int(float(retry_after))))
        except (TypeError, ValueError):
            retry_after = 10
        raise RiotRankError(
            "Limite de requêtes Riot atteinte; réessayer plus tard.",
            status_code=429,
            retry_after=retry_after,
        )
    if response.status_code < 200 or response.status_code >= 300:
        raise RiotRankError(
            f"L’API Riot a répondu HTTP {response.status_code}.",
            status_code=response.status_code,
        )
    try:
        return response.json()
    except ValueError as error:
        raise RiotRankError("L’API Riot a renvoyé une réponse invalide.") from error


def test_api_key(api_key, region):
    region = str(region or "").casefold()
    if region not in _SUPPORTED_REGIONS:
        raise RiotRankError("Choisis une région Riot prise en charge.")
    if not isinstance(api_key, str) or not api_key.strip():
        raise RiotRankError("Saisis une clé Riot Developer.")
    url = (
        f"https://{region}.api.riotgames.com/lol/league/v4/"
        "challengerleagues/by-queue/RANKED_SOLO_5x5"
    )
    response = _request_json(url, api_key.strip())
    if not isinstance(response, dict):
        raise RiotRankError("L’API Riot n’a pas confirmé la validité de la clé.")
    return True


def save_rank_settings(api_key, region):
    current = _load_config()
    key = api_key.strip() if isinstance(api_key, str) and api_key.strip() else current["api_key"]
    region = str(region or "").casefold()
    if region not in _SUPPORTED_REGIONS:
        raise RiotRankError("Choisis une région Riot prise en charge.")
    if not key:
        raise RiotRankError("Saisis une clé Riot Developer.")
    test_api_key(key, region)

    path = _config_path()
    temporary_path = path + ".tmp"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        with open(temporary_path, "w", encoding="utf-8") as config_file:
            json.dump(
                {"api_key": key, "region": region},
                config_file,
                ensure_ascii=False,
                indent=2,
            )
        os.replace(temporary_path, path)
    except OSError as error:
        try:
            if os.path.exists(temporary_path):
                os.remove(temporary_path)
        except OSError:
            pass
        raise RiotRankError(f"Impossible d’enregistrer la configuration Riot : {error}") from error
    with _RANK_CACHE_LOCK:
        _RANK_CACHE.clear()
    return {"configured": True, "region": region}


def clear_rank_settings():
    path = _config_path()
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
    except OSError as error:
        raise RiotRankError(f"Impossible d’effacer la configuration Riot : {error}") from error
    with _RANK_CACHE_LOCK:
        _RANK_CACHE.clear()
    return {"configured": False, "region": "euw1"}


def _normalize_entries(entries):
    if not isinstance(entries, list):
        raise RiotRankError("Le format des rangs renvoyé par Riot est invalide.")
    normalized = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        queue_type = entry.get("queueType")
        tier = entry.get("tier")
        if queue_type not in _QUEUE_LABELS or not isinstance(tier, str):
            continue
        tier = tier.upper()
        if tier not in {
            "IRON", "BRONZE", "SILVER", "GOLD", "PLATINUM",
            "EMERALD", "DIAMOND", "MASTER", "GRANDMASTER", "CHALLENGER",
        }:
            continue
        division = entry.get("rank")
        if tier in ("MASTER", "GRANDMASTER", "CHALLENGER"):
            division = None
        elif division not in ("I", "II", "III", "IV"):
            continue
        league_points = entry.get("leaguePoints")
        if isinstance(league_points, bool) or not isinstance(league_points, int):
            continue
        normalized.append({
            "queueType": queue_type,
            "queueLabel": _QUEUE_LABELS[queue_type],
            "tier": tier,
            "division": division,
            "leaguePoints": max(0, league_points),
        })
    return normalized


def _resolve_player_puuid(player, platform, api_key):
    puuid = _usable_puuid(player.get("puuid"))
    summoner_id = _usable_summoner_id(player.get("summoner_id"))
    riot_id = str(player.get("riot_id") or "")
    if not puuid and "#" in riot_id:
        game_name, tag_line = riot_id.rsplit("#", 1)
        regional = _REGIONAL_ROUTES[platform]
        account_url = (
            f"https://{regional}.api.riotgames.com/riot/account/v1/"
            f"accounts/by-riot-id/{quote(game_name, safe='')}/{quote(tag_line, safe='')}"
        )
        account = _request_json(account_url, api_key)
        puuid = _usable_puuid(account.get("puuid")) if isinstance(account, dict) else None

    if not puuid and summoner_id:
        summoner_url = (
            f"https://{platform}.api.riotgames.com/lol/summoner/v4/"
            f"summoners/{quote(str(summoner_id), safe='')}"
        )
        summoner = _request_json(summoner_url, api_key)
        puuid = _usable_puuid(summoner.get("puuid")) if isinstance(summoner, dict) else None

    return puuid


def resolve_player_identity(player, region=None, api_key=None):
    if not isinstance(player, dict):
        return {"puuid": None, "riot_id": None}
    config = _load_config()
    key = api_key.strip() if isinstance(api_key, str) and api_key.strip() else config["api_key"]
    platform = str(region or config["region"]).casefold()
    if platform not in _SUPPORTED_REGIONS:
        raise RiotRankError("Choisis une région Riot prise en charge.")
    riot_id = player.get("riot_id")
    riot_id = riot_id.strip() if isinstance(riot_id, str) and "#" in riot_id else None
    if not key:
        return {"puuid": _usable_puuid(player.get("puuid")), "riot_id": riot_id}

    puuid = _resolve_player_puuid(player, platform, key)
    if puuid and not riot_id:
        account_url = (
            f"https://{_REGIONAL_ROUTES[platform]}.api.riotgames.com/"
            f"riot/account/v1/accounts/by-puuid/{quote(puuid, safe='')}"
        )
        account = _request_json(account_url, key)
        if isinstance(account, dict):
            game_name = account.get("gameName")
            tag_line = account.get("tagLine")
            if isinstance(game_name, str) and game_name and isinstance(tag_line, str) and tag_line:
                riot_id = f"{game_name}#{tag_line}"
    return {"puuid": puuid, "riot_id": riot_id}


def get_player_ranks(player, region=None, api_key=None):
    if not isinstance(player, dict):
        return []
    config = _load_config()
    key = api_key.strip() if isinstance(api_key, str) and api_key.strip() else config["api_key"]
    platform = str(region or config["region"]).casefold()
    if platform not in _SUPPORTED_REGIONS:
        raise RiotRankError("Choisis une région Riot prise en charge.")
    if not key:
        return []

    puuid = _resolve_player_puuid(player, platform, key)
    riot_id = str(player.get("riot_id") or "")
    summoner_id = _usable_summoner_id(player.get("summoner_id"))
    cache_key = f"{platform}:{puuid or summoner_id or riot_id or player.get('summoner_name')}"
    now = time.monotonic()
    with _RANK_CACHE_LOCK:
        cached = _RANK_CACHE.get(cache_key)
        if cached and now - cached[0] < _CACHE_TTL_SECONDS:
            return [dict(entry) for entry in cached[1]]

    if not puuid:
        with _RANK_CACHE_LOCK:
            _RANK_CACHE[cache_key] = (time.monotonic(), [])
        return []

    entries_url = (
        f"https://{platform}.api.riotgames.com/lol/league/v4/"
        f"entries/by-puuid/{quote(str(puuid), safe='')}"
    )
    entries = _request_json(entries_url, key)
    if entries is None:
        raise RiotRankError("Classement du joueur introuvable auprès de Riot.", status_code=404)
    normalized = _normalize_entries(entries)
    with _RANK_CACHE_LOCK:
        _RANK_CACHE[cache_key] = (time.monotonic(), normalized)
    return [dict(entry) for entry in normalized]


def _has_rank_lookup_identity(player):
    if not isinstance(player, dict):
        return False
    if player.get("puuid") or player.get("summoner_id"):
        return True
    if _usable_puuid(player.get("puuid")) or _usable_summoner_id(player.get("summoner_id")):
        return True
    riot_id = player.get("riot_id")
    if isinstance(riot_id, str) and "#" in riot_id:
        return True
    return False


def _match_rank_candidates(players):
    candidates = []
    for player in players:
        rank_entries = player.get("rank_entries_json")
        empty_snapshot = False
        if isinstance(rank_entries, str):
            try:
                snapshot = json.loads(rank_entries)
                empty_snapshot = snapshot == [] or (
                    isinstance(snapshot, list)
                    and any(isinstance(entry, dict) and entry.get("unavailable") for entry in snapshot)
                )
            except ValueError:
                pass
        if (
            (
                rank_entries is None
                or player.get("rank_source") == "current"
                or empty_snapshot
                or not player.get("riot_id")
                or "#" not in str(player.get("riot_id"))
            )
            and _has_rank_lookup_identity(player)
        ):
            candidates.append(player)
    return candidates


def _set_rank_job_status(state, message, completed=0, total=0):
    with _RANK_JOB_LOCK:
        _RANK_JOB_STATUS.update({
            "state": state,
            "message": message,
            "completed": completed,
            "total": total,
            "updatedAt": datetime.now(timezone.utc).isoformat(timespec="microseconds"),
        })


def get_rank_job_status():
    with _RANK_JOB_LOCK:
        return dict(_RANK_JOB_STATUS)


def _enrich_match_from_lcu_history(account_key, game_id):
    from mastery_service import get_lcu_current_summoner, get_lcu_match_history_page
    from match_history_service import import_lcu_match_history

    account_payload, status = get_lcu_current_summoner()
    if status != 200 or not isinstance(account_payload, dict):
        return False, "Compte connecté indisponible."
    account = account_payload.get("account")
    if not isinstance(account, dict) or str(account.get("summonerId")) != str(account_key):
        return False, "Le compte connecté ne correspond plus à la partie."

    page_size = 20
    start = 0
    total_count = None
    while total_count is None or start < total_count:
        history, status = get_lcu_match_history_page(
            account["puuid"],
            start,
            start + page_size,
        )
        if status != 200 or not isinstance(history, dict):
            return False, "Historique du client indisponible."
        records = history.get("games")
        if not isinstance(records, list):
            return False, "Historique du client invalide."
        match = next(
            (
                record
                for record in records
                if isinstance(record, dict)
                and str(record.get("gameId")) == str(game_id)
            ),
            None,
        )
        if match is not None:
            import_lcu_match_history([match], account)
            return True, None
        total_count = history.get("gameCount")
        if not records or (total_count is None and len(records) < page_size):
            break
        start += len(records)
    return False, "Partie absente de l’historique du client."


def _enrich_match_from_lcu_detail(account_key, game_id):
    from mastery_service import get_lcu_current_summoner, get_lcu_match_detail
    from match_history_service import import_lcu_match_history

    account_payload, status = get_lcu_current_summoner()
    account = account_payload.get("account") if status == 200 else None
    if not isinstance(account, dict) or str(account.get("summonerId")) != str(account_key):
        return False, "Le compte connecté ne correspond pas à la partie.", False
    detail, status = get_lcu_match_detail(game_id)
    if status != 200:
        return False, detail.get("error", "Détail de partie indisponible."), status == 404
    import_lcu_match_history([detail], account)
    return True, None, False


def _lcu_player_identity_and_ranks(player):
    from mastery_service import get_lcu_player_ranked_stats, get_lcu_summoner

    puuid = player.get("puuid")
    riot_id = player.get("riot_id")
    summoner_id = player.get("summoner_id")
    if summoner_id and str(summoner_id).isdigit() and (
        not _is_uuid(puuid) or not isinstance(riot_id, str) or "#" not in riot_id
    ):
        summoner, status = get_lcu_summoner(summoner_id)
        if status == 200:
            puuid = summoner.get("puuid") or puuid
            riot_id = riot_id if isinstance(riot_id, str) and "#" in riot_id else (
                _riot_id_from_participant(summoner)
            )
    identity = {"puuid": puuid, "riot_id": riot_id}
    if not isinstance(puuid, str) or not puuid.strip():
        return identity, None, "Identifiant local du joueur indisponible."
    payload, status = get_lcu_player_ranked_stats(puuid)
    if status != 200:
        return identity, None, payload.get("error", "Classement du joueur indisponible.")

    queues = {}
    for entry in payload["queues"]:
        if not isinstance(entry, dict):
            return identity, None, "Format des classements du client invalide."
        queue_type = entry.get("queueType")
        if queue_type in _QUEUE_LABELS:
            if queue_type in queues:
                return identity, None, "Files de classement du client ambiguës."
            queues[queue_type] = entry
    entries = []
    incomplete = False
    for queue_type in _QUEUE_LABELS:
        entry = queues.get(queue_type)
        if entry is None:
            entries.append({"queueType": queue_type, "unavailable": True})
            incomplete = True
            continue
        tier = entry.get("tier")
        if isinstance(tier, str) and tier.upper() == "UNRANKED":
            entries.append({"queueType": queue_type, "unranked": True})
            continue
        normalized = _normalize_entries([{
            "queueType": queue_type,
            "tier": tier,
            "rank": entry.get("division"),
            "leaguePoints": entry.get("leaguePoints"),
        }])
        if not normalized:
            entries.append({"queueType": queue_type, "unavailable": True})
            incomplete = True
            continue
        entries.extend(normalized)
    return identity, entries, "Classement du client partiellement indisponible." if incomplete else None


def _riot_id_from_participant(participant):
    riot_id = participant.get("riotId")
    if isinstance(riot_id, str) and "#" in riot_id:
        return riot_id.strip()
    game_name = participant.get("riotIdGameName") or participant.get("gameName")
    tag_line = participant.get("riotIdTagline") or participant.get("tagLine")
    if isinstance(game_name, str) and game_name.strip() and isinstance(tag_line, str) and tag_line.strip():
        return f"{game_name.strip()}#{tag_line.strip()}"
    return None


def _match_participant_score(player, participant):
    player_puuid = _usable_puuid(player.get("puuid"))
    participant_puuid = _usable_puuid(participant.get("puuid"))
    player_riot_id = str(player.get("riot_id") or "").casefold()
    participant_riot_id = str(_riot_id_from_participant(participant) or "").casefold()
    player_name = str(player.get("summoner_name") or "").strip().casefold()
    participant_name = str(participant.get("summonerName") or "").strip().casefold()
    same_team = (
        player.get("team_id") is not None
        and participant.get("teamId") is not None
        and str(player["team_id"]) == str(participant["teamId"])
    )
    same_champion = (
        player.get("champion_id") is not None
        and participant.get("championId") is not None
        and str(player["champion_id"]) == str(participant["championId"])
    )
    kda_fields = ("kills", "deaths", "assists")
    same_kda = all(
        player.get(field) is not None
        and participant.get(field) is not None
        and str(player[field]) == str(participant[field])
        for field in kda_fields
    )
    if player_puuid and participant_puuid and player_puuid == participant_puuid:
        return 1000
    if player_riot_id and participant_riot_id and player_riot_id == participant_riot_id:
        return 900 + int(same_team) + int(same_champion)
    if player_name and participant_name and player_name == participant_name:
        return 800 + int(same_team) + int(same_champion) + int(same_kda)
    if same_team and same_champion and same_kda:
        return 100
    return None


def _enrich_match_from_riot_match(account_key, game_id, region, api_key):
    from match_history_service import (
        get_match_players_for_rank_capture,
        save_player_identity_snapshot,
    )

    platform = str(region).casefold()
    if platform not in _SUPPORTED_REGIONS:
        raise RiotRankError("Choisis une région Riot prise en charge.")
    match_id = str(game_id).strip()
    if "_" not in match_id:
        match_id = f"{platform.upper()}_{match_id}"
    else:
        prefix, suffix = match_id.split("_", 1)
        match_id = f"{prefix.upper()}_{suffix}"
    match_url = (
        f"https://{_REGIONAL_ROUTES[platform]}.api.riotgames.com/"
        f"lol/match/v5/matches/{quote(match_id, safe='')}"
    )
    match = _request_json(match_url, api_key)
    if not isinstance(match, dict):
        return 0, "Détail Match-V5 indisponible pour cette partie."
    info = match.get("info")
    participants = info.get("participants") if isinstance(info, dict) else None
    if not isinstance(participants, list):
        return 0, "Le détail Match-V5 ne contient pas les joueurs."

    players = get_match_players_for_rank_capture(account_key, game_id)
    used_participants = set()
    resolved = 0
    for player in players:
        scores = [
            (_match_participant_score(player, participant), index, participant)
            for index, participant in enumerate(participants)
            if index not in used_participants and isinstance(participant, dict)
        ]
        scores = [item for item in scores if item[0] is not None]
        if not scores:
            continue
        best_score = max(item[0] for item in scores)
        best = [item for item in scores if item[0] == best_score]
        if len(best) != 1:
            continue
        _, participant_index, participant = best[0]
        puuid = _usable_puuid(participant.get("puuid"))
        riot_id = _riot_id_from_participant(participant)
        if not puuid and not riot_id:
            continue
        save_player_identity_snapshot(
            player["id"],
            puuid=puuid,
            riot_id=riot_id,
        )
        used_participants.add(participant_index)
        resolved += 1
    return resolved, None if resolved else "Aucun joueur de la partie n’a pu être associé au détail Match-V5."


def _candidate_identity(player):
    local_puuid = player.get("puuid")
    if isinstance(local_puuid, str) and local_puuid.strip():
        return "puuid:" + local_puuid.strip().casefold()
    puuid = _usable_puuid(player.get("puuid"))
    if puuid:
        return "puuid:" + puuid.casefold()
    summoner_id = _usable_summoner_id(player.get("summoner_id"))
    if summoner_id:
        return "summoner:" + summoner_id
    if str(player.get("summoner_id") or "").isdigit():
        return "summoner:" + str(player["summoner_id"])
    riot_id = str(player.get("riot_id") or "").strip()
    if riot_id:
        return "riot:" + riot_id.casefold()
    return None


def _collect_player_snapshot(player, region, api_key, source, cache):
    from match_history_service import save_player_identity_snapshot, save_player_rank_snapshot

    cache_key = _candidate_identity(player)
    if cache_key and cache_key in cache:
        identity, entries, error = cache[cache_key]
    else:
        identity, entries, error = _lcu_player_identity_and_ranks(player)
        if (entries is None or error or not identity.get("riot_id")) and api_key:
            try:
                official_player = dict(player)
                official_player.update(identity)
                official_identity = resolve_player_identity(official_player, region, api_key)
                identity = {
                    "puuid": identity.get("puuid") or official_identity.get("puuid"),
                    "riot_id": identity.get("riot_id") or official_identity.get("riot_id"),
                }
                if (entries is None or error) and official_identity.get("puuid"):
                    official_player.update(official_identity)
                    entries = _get_player_ranks_with_retry(official_player, region, api_key)
                    error = None
            except RiotRankError as api_error:
                error = str(api_error)
        if cache_key:
            cache[cache_key] = (identity, entries, error)

    save_player_identity_snapshot(
        player["id"], puuid=identity.get("puuid"), riot_id=identity.get("riot_id")
    )
    if entries is not None:
        save_player_rank_snapshot(player["id"], entries, source)
    has_rank = (entries is not None and not any(
        entry.get("unavailable") for entry in entries if isinstance(entry, dict)
    )) or (
        player.get("rank_entries_json") is not None
        and '"unavailable":true' not in player["rank_entries_json"]
    )
    return has_rank, bool(identity.get("riot_id") and "#" in identity["riot_id"]), error


def _rank_job_worker():
    while True:
        job = _RANK_JOB_QUEUE.get()
        try:
            config = _load_config()
            api_key = config["api_key"]
            region = job.get("region") or config["region"]
            if job["type"] == "match":
                rank_source = job.get("rank_source", "match_end")
                from match_history_service import get_match_players_for_rank_capture

                enrichment_error = None
                for attempt in range(3):
                    enriched, enrichment_error, retryable = _enrich_match_from_lcu_detail(
                        job["account_key"], job["game_id"]
                    )
                    if enriched or not retryable or attempt == 2:
                        break
                    time.sleep(2)
                if not enriched and api_key:
                    try:
                        _, api_error = _enrich_match_from_riot_match(
                            job["account_key"], job["game_id"], region, api_key
                        )
                        if api_error:
                            enrichment_error = api_error
                    except RiotRankError as error:
                        enrichment_error = str(error)
                players = get_match_players_for_rank_capture(
                    job["account_key"],
                    job["game_id"],
                )
                candidates = _match_rank_candidates(players)
                _set_rank_job_status(
                    "running",
                    "Complétion des identifiants et des classements…",
                    0,
                    len(candidates),
                )
                cache = {}
                missing_ranks = 0
                missing_ids = 0
                for index, player in enumerate(candidates, 1):
                    has_rank, has_id, error = _collect_player_snapshot(
                        player, region, api_key, rank_source, cache
                    )
                    missing_ranks += not has_rank
                    missing_ids += not has_id
                    if error:
                        enrichment_error = error
                    _set_rank_job_status(
                        "running",
                        "Complétion des identifiants et des classements…",
                        index,
                        len(candidates),
                    )
                message = f"Complétion terminée : {missing_ids} identité(s) et {missing_ranks} rang(s) indisponibles."
                if enrichment_error:
                    message += f" {enrichment_error}"
                _set_rank_job_status(
                    "unavailable" if missing_ids or missing_ranks or enrichment_error else "completed",
                    message,
                    len(candidates),
                    len(candidates),
                )
                continue

            from match_history_service import (
                get_history_games_for_enrichment,
                get_players_missing_rank_snapshots,
            )
            players = get_players_missing_rank_snapshots(job.get("account_key"))
            matches = {(player["account_key"], player["game_id"]) for player in players}
            if job.get("account_key"):
                matches.update(
                    (job["account_key"], game_id)
                    for game_id in job.get("game_ids", [])
                )
            if not job.get("game_ids"):
                matches.update(get_history_games_for_enrichment(job.get("account_key")))
            detail_errors = 0
            for account_key, game_id in matches:
                enriched, _, _ = _enrich_match_from_lcu_detail(account_key, game_id)
                detail_errors += not enriched
                time.sleep(0.05)
            players = get_players_missing_rank_snapshots(job.get("account_key"))
            cache = {}
            missing_ranks = 0
            missing_ids = 0
            last_error = None
            total = len(players)
            _set_rank_job_status("running", "Complétion des anciennes parties…", 0, total)
            for index, player in enumerate(players, 1):
                has_rank, has_id, error = _collect_player_snapshot(
                    player, region, api_key, "current", cache
                )
                missing_ranks += not has_rank
                missing_ids += not has_id
                if error:
                    last_error = error
                _set_rank_job_status("running", "Complétion des anciennes parties…", index, total)
            message = (
                f"Complétion terminée : {missing_ids} identité(s), {missing_ranks} rang(s) "
                f"et {detail_errors} détail(s) de partie indisponibles."
            )
            if last_error:
                message += f" {last_error}"
            _set_rank_job_status(
                "unavailable" if missing_ids or missing_ranks or detail_errors else "completed",
                message, total, total,
            )
        except RiotRankError as error:
            _set_rank_job_status("error", str(error))
        except (OSError, sqlite3.Error, ValueError, TypeError, RuntimeError) as error:
            _set_rank_job_status(
                "error",
                f"Impossible d’enregistrer les rangs : {error}",
            )
        finally:
            _RANK_JOB_QUEUE.task_done()


def _get_player_ranks_with_retry(player, region, api_key):
    for attempt in range(3):
        try:
            return get_player_ranks(player, region=region, api_key=api_key)
        except RiotRankError as error:
            if error.status_code != 429 or attempt == 2:
                raise
            time.sleep(error.retry_after or 10)
    return []


def _enqueue_rank_job(job):
    global _RANK_JOB_THREAD
    with _RANK_JOB_LOCK:
        if _RANK_JOB_THREAD is not None and _RANK_JOB_THREAD.is_alive():
            _RANK_JOB_QUEUE.put(job)
            return True
        _RANK_JOB_THREAD = threading.Thread(
            target=_rank_job_worker,
            name="LoLMonitorRankCollector",
            daemon=True,
        )
        _RANK_JOB_THREAD.start()
        _RANK_JOB_QUEUE.put(job)
    return True


def start_match_rank_capture(account_key, game_id, rank_source="match_end"):
    if rank_source not in ("match_end", "current"):
        raise ValueError("La provenance du rang doit être match_end ou current.")
    config = _load_config()
    _set_rank_job_status(
        "queued",
        "Complétion des joueurs et récupération de leurs rangs…",
    )
    _enqueue_rank_job({
        "type": "match",
        "account_key": str(account_key),
        "game_id": str(game_id),
        "region": config["region"],
        "rank_source": rank_source,
    })
    return True


def start_current_rank_enrichment(region=None, account_key=None, game_ids=None):
    config = _load_config()
    region = str(region or config["region"]).casefold()
    if region not in _SUPPORTED_REGIONS:
        raise RiotRankError("Choisis une région Riot prise en charge.")
    with _RANK_JOB_LOCK:
        _RANK_JOB_STATUS.update({
            "state": "queued",
            "message": "Récupération des rangs actuels en attente…",
            "completed": 0,
            "total": 0,
            "updatedAt": datetime.now(timezone.utc).isoformat(timespec="microseconds"),
        })
    _enqueue_rank_job({
        "type": "backfill",
        "region": region,
        "account_key": str(account_key) if account_key else None,
        "game_ids": [str(game_id) for game_id in game_ids or []],
    })
    return get_rank_job_status()
