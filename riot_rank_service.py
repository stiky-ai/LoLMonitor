import json
import os
import queue
import sqlite3
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from urllib.parse import quote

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
        raise RiotRankError(f"Impossible de joindre l’API Riot : {error}") from error

    if response.status_code == 404:
        return None
    if response.status_code == 401:
        raise RiotRankError("La clé Riot est invalide ou expirée.", status_code=401)
    if response.status_code == 403:
        raise RiotRankError("L’API Riot a refusé la clé ou cet endpoint.", status_code=403)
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

    puuid = _usable_puuid(player.get("puuid"))
    summoner_id = _usable_summoner_id(player.get("summoner_id"))
    riot_id = str(player.get("riot_id") or "")
    cache_key = f"{platform}:{puuid or summoner_id or riot_id or player.get('summoner_name')}"
    now = time.monotonic()
    with _RANK_CACHE_LOCK:
        cached = _RANK_CACHE.get(cache_key)
        if cached and now - cached[0] < _CACHE_TTL_SECONDS:
            return [dict(entry) for entry in cached[1]]

    if not puuid and "#" in riot_id:
        game_name, tag_line = riot_id.rsplit("#", 1)
        regional = _REGIONAL_ROUTES[platform]
        account_url = (
            f"https://{regional}.api.riotgames.com/riot/account/v1/"
            f"accounts/by-riot-id/{quote(game_name, safe='')}/{quote(tag_line, safe='')}"
        )
        account = _request_json(account_url, key)
        puuid = _usable_puuid(account.get("puuid")) if isinstance(account, dict) else None

    if not puuid and summoner_id:
        summoner_url = (
            f"https://{platform}.api.riotgames.com/lol/summoner/v4/"
            f"summoners/{quote(str(summoner_id), safe='')}"
        )
        summoner = _request_json(summoner_url, key)
        puuid = _usable_puuid(summoner.get("puuid")) if isinstance(summoner, dict) else None

    if not puuid:
        with _RANK_CACHE_LOCK:
            _RANK_CACHE[cache_key] = (time.monotonic(), [])
        return []

    entries_url = (
        f"https://{platform}.api.riotgames.com/lol/league/v4/"
        f"entries/by-puuid/{quote(str(puuid), safe='')}"
    )
    entries = _request_json(entries_url, key)

    normalized = _normalize_entries(entries or [])
    with _RANK_CACHE_LOCK:
        _RANK_CACHE[cache_key] = (time.monotonic(), normalized)
    return [dict(entry) for entry in normalized]


def _has_rank_lookup_identity(player):
    if not isinstance(player, dict):
        return False
    if _usable_puuid(player.get("puuid")) or _usable_summoner_id(player.get("summoner_id")):
        return True
    riot_id = player.get("riot_id")
    return isinstance(riot_id, str) and "#" in riot_id


def _match_rank_candidates(players):
    return [
        player
        for player in players
        if player.get("rank_entries_json") is None
        and _has_rank_lookup_identity(player)
    ]


def _set_rank_job_status(state, message, completed=0, total=0):
    with _RANK_JOB_LOCK:
        _RANK_JOB_STATUS.update({
            "state": state,
            "message": message,
            "completed": completed,
            "total": total,
            "updatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        })


def get_rank_job_status():
    with _RANK_JOB_LOCK:
        return dict(_RANK_JOB_STATUS)


def _candidate_identity(player):
    puuid = _usable_puuid(player.get("puuid"))
    if puuid:
        return "puuid:" + puuid.casefold()
    summoner_id = str(player.get("summoner_id") or "").strip()
    if summoner_id:
        return "summoner:" + summoner_id
    riot_id = str(player.get("riot_id") or "").strip()
    if riot_id:
        return "riot:" + riot_id.casefold()
    summoner_name = str(player.get("summoner_name") or "").strip()
    return "name:" + summoner_name.casefold() if summoner_name else None


def _rank_job_worker():
    while True:
        job = _RANK_JOB_QUEUE.get()
        try:
            config = _load_config()
            api_key = config["api_key"]
            region = job.get("region") or config["region"]
            if not api_key:
                _set_rank_job_status(
                    "unavailable",
                    "Ajoute une clé Riot Developer dans les réglages de l’historique.",
                )
                continue

            from match_history_service import (
                get_match_players_for_rank_capture,
                get_players_missing_rank_snapshots,
                save_player_rank_snapshot,
            )

            if job["type"] == "match":
                players = get_match_players_for_rank_capture(
                    job["account_key"],
                    job["game_id"],
                )
                candidates = _match_rank_candidates(players)
                _set_rank_job_status(
                    "running",
                    "Récupération des rangs de la partie…",
                    0,
                    len(candidates),
                )
                saved_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
                for index, player in enumerate(candidates, 1):
                    entries = _get_player_ranks_with_retry(player, region, api_key)
                    save_player_rank_snapshot(
                        player["id"], entries, "match_end", captured_at=saved_at
                    )
                    _set_rank_job_status(
                        "running",
                        "Récupération des rangs de la partie…",
                        index,
                        len(candidates),
                    )
                _set_rank_job_status(
                    "completed",
                    "Rangs de fin de partie enregistrés.",
                    len(candidates),
                    len(candidates),
                )
                continue

            players = get_players_missing_rank_snapshots(job.get("account_key"))
            unique_players = {}
            for player in players:
                identity = _candidate_identity(player)
                if identity:
                    unique_players.setdefault(identity, []).append(player)
            total = len(unique_players)
            _set_rank_job_status(
                "running",
                "Récupération des rangs actuels des parties importées…",
                0,
                total,
            )
            saved_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
            for index, player_rows in enumerate(unique_players.values(), 1):
                player = player_rows[0]
                entries = _get_player_ranks_with_retry(player, region, api_key)
                for player_row in player_rows:
                    save_player_rank_snapshot(
                        player_row["id"],
                        entries,
                        "current",
                        captured_at=saved_at,
                    )
                _set_rank_job_status(
                    "running",
                    "Récupération des rangs actuels des parties importées…",
                    index,
                    total,
                )
            _set_rank_job_status(
                "completed",
                "Récupération des rangs actuels terminée.",
                total,
                total,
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


def start_match_rank_capture(account_key, game_id):
    config = _load_config()
    if not config["api_key"]:
        return False
    _enqueue_rank_job({
        "type": "match",
        "account_key": str(account_key),
        "game_id": str(game_id),
        "region": config["region"],
    })
    return True


def start_current_rank_enrichment(region=None, account_key=None):
    config = _load_config()
    if not config["api_key"]:
        raise RiotRankError("Ajoute une clé Riot Developer avant de récupérer les rangs.")
    region = str(region or config["region"]).casefold()
    if region not in _SUPPORTED_REGIONS:
        raise RiotRankError("Choisis une région Riot prise en charge.")
    with _RANK_JOB_LOCK:
        if _RANK_JOB_THREAD is not None and _RANK_JOB_THREAD.is_alive():
            if _RANK_JOB_STATUS["state"] in ("running", "queued"):
                return dict(_RANK_JOB_STATUS)
        _RANK_JOB_STATUS.update({
            "state": "queued",
            "message": "Récupération des rangs actuels en attente…",
            "completed": 0,
            "total": 0,
            "updatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        })
    _enqueue_rank_job({
        "type": "backfill",
        "region": region,
        "account_key": str(account_key) if account_key else None,
    })
    return get_rank_job_status()
