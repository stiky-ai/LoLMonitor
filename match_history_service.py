import json
import os
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone


_APP_DATA = os.environ.get("LOCALAPPDATA") or os.path.join(
    os.path.expanduser("~"),
    "AppData",
    "Local",
)
HISTORY_DB_PATH = os.path.join(_APP_DATA, "LoLMonitor", "match_history.sqlite3")
_COLLECTOR_INTERVAL = 2
_END_GAME_MAX_ATTEMPTS = 60
_DEFAULT_PAGE_SIZE = 20
_MAX_PAGE_SIZE = 100
_RANKED_QUEUE_TYPES = {
    "ranked_solo": "RANKED_SOLO_5x5",
    "ranked_flex": "RANKED_FLEX_SR",
}

_COLLECTOR_LOCK = threading.Lock()
_COLLECTOR_THREAD = None
_COLLECTOR_STOP = threading.Event()
_COLLECTOR_STATUS = {
    "state": "stopped",
    "message": "La collecte commencera avec le HUD.",
    "lastSavedAt": None,
    "lastError": None,
}

_QUEUE_LABELS = {
    400: ("normal_draft", "Classique · Draft"),
    420: ("ranked_solo", "Classé · Solo/Duo"),
    430: ("normal_blind", "Classique · Aveugle"),
    440: ("ranked_flex", "Classé · Flex"),
    450: ("aram", "ARAM"),
    490: ("quickplay", "Classique · Partie rapide"),
    700: ("clash", "Clash"),
    830: ("coop_vs_ai", "Co-op vs IA"),
    840: ("coop_vs_ai", "Co-op vs IA"),
    850: ("coop_vs_ai", "Co-op vs IA"),
    900: ("urf", "URF"),
    1020: ("one_for_all", "Un pour tous"),
    1300: ("nexus_blitz", "Nexus Blitz"),
    1400: ("ultimate_spellbook", "Livre des sorts ultime"),
    1700: ("arena", "Arena"),
    1900: ("urf", "URF"),
    2400: ("aram_chaos", "ARAM du chaos"),
    3140: ("practice_tool", "Outil d’entraînement"),
}
_QUEUE_TYPE_LABELS = {
    "RANKED_SOLO_5X5": ("ranked_solo", "Classé · Solo/Duo"),
    "RANKED_FLEX_SR": ("ranked_flex", "Classé · Flex"),
    "NORMAL_5X5_DRAFT": ("normal_draft", "Classique · Draft"),
    "NORMAL_5X5_BLIND": ("normal_blind", "Classique · Aveugle"),
    "ARAM_UNRANKED_5X5": ("aram", "ARAM"),
}
_RANK_TIERS = (
    "IRON", "BRONZE", "SILVER", "GOLD", "PLATINUM",
    "EMERALD", "DIAMOND", "MASTER", "GRANDMASTER", "CHALLENGER",
)
_RANK_DIVISION_POINTS = {"IV": 0, "III": 100, "II": 200, "I": 300}


def _now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _json_text(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)


def _sanitize_payload(value):
    sensitive_keys = {"authorization", "password", "roompassword", "token"}
    if isinstance(value, dict):
        return {
            key: _sanitize_payload(item)
            for key, item in value.items()
            if _key(key) not in sensitive_keys
        }
    if isinstance(value, list):
        return [_sanitize_payload(item) for item in value]
    return value


def _connect(db_path=None):
    path = db_path or HISTORY_DB_PATH
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")
    return connection


@contextmanager
def _database(db_path=None):
    connection = _connect(db_path)
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize_history_database(db_path=None):
    with _database(db_path) as connection:
        schema_version = connection.execute("PRAGMA user_version").fetchone()[0]
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS history_matches (
                id INTEGER PRIMARY KEY,
                account_key TEXT NOT NULL,
                account_name TEXT,
                game_id TEXT NOT NULL,
                played_at TEXT NOT NULL,
                captured_at TEXT NOT NULL,
                game_length_seconds INTEGER,
                mode_key TEXT NOT NULL,
                mode_label TEXT NOT NULL,
                game_mode TEXT,
                game_type TEXT,
                queue_type TEXT,
                queue_id INTEGER,
                is_ranked INTEGER NOT NULL DEFAULT 0,
                result TEXT NOT NULL,
                local_team_id TEXT,
                local_champion_id INTEGER,
                local_champion_name TEXT,
                local_role TEXT,
                local_kills INTEGER,
                local_deaths INTEGER,
                local_assists INTEGER,
                local_total_damage INTEGER,
                local_damage_per_minute REAL,
                local_gold_earned INTEGER,
                local_gold_per_minute REAL,
                local_cs INTEGER,
                lp_delta INTEGER,
                mastery_points_gained INTEGER,
                account_xp_gained INTEGER,
                pre_rank_json TEXT,
                post_rank_json TEXT,
                match_json TEXT NOT NULL,
                source_key TEXT NOT NULL DEFAULT 'lcu',
                is_imported INTEGER NOT NULL DEFAULT 0,
                UNIQUE(account_key, game_id)
            );
            CREATE INDEX IF NOT EXISTS idx_history_matches_account_date
                ON history_matches(account_key, played_at DESC);
            CREATE INDEX IF NOT EXISTS idx_history_matches_mode_date
                ON history_matches(account_key, mode_key, played_at DESC);
            CREATE TABLE IF NOT EXISTS history_mode_records (
                account_key TEXT NOT NULL,
                mode_key TEXT NOT NULL,
                mode_label TEXT NOT NULL,
                wins INTEGER NOT NULL,
                losses INTEGER NOT NULL,
                observed_at TEXT NOT NULL,
                game_id TEXT NOT NULL,
                PRIMARY KEY(account_key, mode_key)
            );
            CREATE TABLE IF NOT EXISTS history_ranked_observations (
                account_key TEXT NOT NULL,
                mode_key TEXT NOT NULL,
                mode_label TEXT NOT NULL,
                wins INTEGER NOT NULL,
                losses INTEGER NOT NULL,
                observed_at TEXT NOT NULL,
                played_at TEXT NOT NULL,
                game_id TEXT NOT NULL,
                post_rank_json TEXT,
                PRIMARY KEY(account_key, mode_key, game_id)
            );
            CREATE INDEX IF NOT EXISTS idx_history_ranked_observations_order
                ON history_ranked_observations(account_key, mode_key, observed_at, game_id);
            CREATE TABLE IF NOT EXISTS history_players (
                id INTEGER PRIMARY KEY,
                match_id INTEGER NOT NULL REFERENCES history_matches(id) ON DELETE CASCADE,
                player_index INTEGER NOT NULL,
                team_id TEXT,
                summoner_id TEXT,
                puuid TEXT,
                summoner_name TEXT,
                riot_id TEXT,
                champion_id INTEGER,
                champion_name TEXT,
                role TEXT,
                profile_icon_id INTEGER,
                level INTEGER,
                kills INTEGER,
                deaths INTEGER,
                assists INTEGER,
                total_damage INTEGER,
                damage_per_minute REAL,
                gold_earned INTEGER,
                gold_per_minute REAL,
                cs INTEGER,
                minions_killed INTEGER,
                neutral_minions_killed INTEGER,
                items_json TEXT NOT NULL,
                spells_json TEXT NOT NULL,
                stats_json TEXT NOT NULL,
                rank_entries_json TEXT,
                rank_source TEXT,
                rank_captured_at TEXT,
                player_json TEXT NOT NULL,
                UNIQUE(match_id, player_index)
            );
            CREATE INDEX IF NOT EXISTS idx_history_players_match_team
                ON history_players(match_id, team_id, player_index);
            """
        )
        migrations = {
            "history_matches": (
                ("local_champion_name", "TEXT"),
                ("source_key", "TEXT NOT NULL DEFAULT 'lcu'"),
                ("is_imported", "INTEGER NOT NULL DEFAULT 0"),
            ),
            "history_players": (
                ("champion_name", "TEXT"),
                ("rank_entries_json", "TEXT"),
                ("rank_source", "TEXT"),
                ("rank_captured_at", "TEXT"),
                ("puuid", "TEXT"),
            ),
        }
        for table, columns in migrations.items():
            existing = {
                row["name"]
                for row in connection.execute(f"PRAGMA table_info({table})").fetchall()
            }
            for name, declaration in columns:
                if name not in existing:
                    connection.execute(
                        f"ALTER TABLE {table} ADD COLUMN {name} {declaration}"
                    )
        if schema_version < 5:
            _backfill_history_ranked_observations(connection)
            connection.execute("PRAGMA user_version = 5")


def _number(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    return None


def _integer(value):
    value = _number(value)
    return int(value) if value is not None else None


def _text(value):
    return str(value).strip() if value is not None and str(value).strip() else None


def _champion_name(value):
    name = _text(value)
    return None if name and name.casefold() == "invalid" else name


def _role_name(value):
    role = _text(value)
    return None if role and role.casefold() == "invalid" else role


def _key(value):
    return "".join(character for character in str(value).lower() if character.isalnum())


def _stats_map(stats):
    if isinstance(stats, dict):
        return {_key(key): value for key, value in stats.items()}
    if isinstance(stats, list):
        return {
            _key(item.get("name")): item.get("value")
            for item in stats
            if isinstance(item, dict) and item.get("name") is not None
        }
    return {}


def _stat(stats, *names):
    normalized = _stats_map(stats)
    for name in names:
        value = _number(normalized.get(_key(name)))
        if value is not None:
            return int(value)
    return None


def _identity_value(value):
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (str, int)):
        return str(value).strip() or None
    return None


def _end_game_account_key(stats):
    for field in ("summonerId", "accountId", "userId"):
        account_key = _identity_value(stats.get(field))
        if account_key is not None:
            return account_key
    return None


def _classify_mode(stats):
    queue_type = _text(stats.get("queueType"))
    queue_id = _integer(stats.get("queueId"))
    game_mode = _text(stats.get("gameMode"))

    if queue_id in _QUEUE_LABELS:
        mode_key, label = _QUEUE_LABELS[queue_id]
        return mode_key, label, queue_type, queue_id
    if queue_type and queue_type.upper() in _QUEUE_TYPE_LABELS:
        mode_key, label = _QUEUE_TYPE_LABELS[queue_type.upper()]
        return mode_key, label, queue_type, queue_id
    if queue_type and queue_type.upper().startswith("RANKED"):
        return "ranked_other", "Classé", queue_type, queue_id
    if game_mode and game_mode.upper() == "ARAM":
        return "aram", "ARAM", queue_type, queue_id
    if game_mode and game_mode.upper() == "KIWI":
        return _QUEUE_LABELS[2400][0], _QUEUE_LABELS[2400][1], queue_type, queue_id
    if game_mode and game_mode.upper() == "CHERRY":
        return "arena", "Arena", queue_type, queue_id
    if game_mode and _key(game_mode) == "practicetool":
        return "practice_tool", _QUEUE_LABELS[3140][1], queue_type, queue_id
    if game_mode:
        return game_mode.lower(), game_mode.replace("_", " ").title(), queue_type, queue_id
    if queue_type:
        return queue_type.lower(), queue_type.replace("_", " ").title(), queue_type, queue_id
    return "unknown", "Mode inconnu", queue_type, queue_id


def _canonicalize_mode(mode_key, mode_label):
    if _key(mode_key) == "practicetool":
        return "practice_tool", _QUEUE_LABELS[3140][1]
    return mode_key, mode_label


def _team_player_rows(teams):
    rows = []
    for team_index, team in enumerate(teams if isinstance(teams, list) else []):
        if not isinstance(team, dict):
            continue
        team_id = _identity_value(team.get("teamId"))
        if team_id is None:
            team_id = _identity_value(team.get("fullId")) or str(team_index)
        players = team.get("players")
        for player in players if isinstance(players, list) else []:
            if isinstance(player, dict):
                rows.append((team, team_id, player))
    return rows


def _riot_id(player):
    value = _text(player.get("riotId") or player.get("riotID"))
    if value:
        return value
    game_name = _text(player.get("gameName"))
    tag_line = _text(player.get("tagLine"))
    if game_name and tag_line:
        return f"{game_name}#{tag_line}"
    summoner_name = _text(player.get("summonerName"))
    return summoner_name if summoner_name and "#" in summoner_name else None


def _find_local_player(stats, rows):
    identity_fields = (
        ("summonerId", stats.get("summonerId")),
        ("accountId", stats.get("accountId")),
        ("userId", stats.get("userId")),
    )
    local_player = stats.get("localPlayer")
    if isinstance(local_player, dict):
        local_id_fields = (
            "summonerId",
            "accountId",
            "userId",
            "puuid",
            "currentAccountId",
        )
        for field in local_id_fields:
            local_id = _identity_value(local_player.get(field))
            if local_id is None:
                continue
            for team, team_id, player in rows:
                if _identity_value(player.get(field)) == local_id:
                    return team, team_id, player

        local_riot_id = _riot_id(local_player)
        if local_riot_id:
            for team, team_id, player in rows:
                player_riot_id = _riot_id(player)
                if player_riot_id and player_riot_id.casefold() == local_riot_id.casefold():
                    return team, team_id, player

        local_champion_id = _identity_value(local_player.get("championId"))
        if local_champion_id is not None:
            candidates = [
                (team, team_id, player)
                for team, team_id, player in rows
                if _identity_value(player.get("championId")) == local_champion_id
            ]
            local_team_id = _identity_value(local_player.get("teamId"))
            if local_team_id is not None:
                team_candidates = [
                    candidate
                    for candidate in candidates
                    if candidate[1] == local_team_id
                ]
                if team_candidates:
                    candidates = team_candidates
            if len(candidates) == 1:
                return candidates[0]

    for field, local_id in identity_fields:
        local_id = _identity_value(local_id)
        if local_id is None:
            continue
        for team, team_id, player in rows:
            if _identity_value(player.get(field)) == local_id:
                return team, team_id, player
    player_team_rows = [
        row
        for row in rows
        if row[0].get("isPlayerTeam") is True
    ]
    if len(player_team_rows) == 1:
        return player_team_rows[0]
    if player_team_rows:
        return player_team_rows[0][0], player_team_rows[0][1], None
    return None, None, None


def _extract_player(stats, team_id, player, index, game_length):
    player_stats = player.get("stats") if isinstance(player.get("stats"), (dict, list)) else {}
    kills = _stat(player_stats, "CHAMPIONS_KILLED", "championsKilled", "kills")
    deaths = _stat(player_stats, "NUM_DEATHS", "numDeaths", "deaths")
    assists = _stat(player_stats, "ASSISTS", "assists")
    damage = _stat(
        player_stats,
        "TOTAL_DAMAGE_DEALT_TO_CHAMPIONS",
        "totalDamageDealtToChampions",
        "damageDealtToChampions",
        "championDamage",
    )
    gold = _stat(player_stats, "GOLD_EARNED", "goldEarned", "totalGold")
    lane_cs = _stat(player_stats, "MINIONS_KILLED", "minionsKilled", "totalMinionsKilled")
    jungle_cs = _stat(
        player_stats,
        "NEUTRAL_MINIONS_KILLED",
        "neutralMinionsKilled",
        "neutralMinionsKilled",
    )
    total_cs = _stat(player_stats, "totalCs", "totalMinionsAndJungle")
    if total_cs is None and (lane_cs is not None or jungle_cs is not None):
        total_cs = (lane_cs or 0) + (jungle_cs or 0)

    damage_per_minute = (
        damage * 60 / game_length
        if damage is not None and game_length and game_length > 0
        else None
    )
    gold_per_minute = (
        gold * 60 / game_length
        if gold is not None and game_length and game_length > 0
        else None
    )
    items = player.get("items") if isinstance(player.get("items"), list) else []
    spells = [
        _integer(player.get("spell1Id")),
        _integer(player.get("spell2Id")),
    ]
    spells = [spell for spell in spells if spell is not None]
    riot_id = _text(
        player.get("riotId")
        or player.get("riotID")
        or player.get("gameName")
        and player.get("tagLine")
        and f"{player['gameName']}#{player['tagLine']}"
    )
    summoner_name = _text(player.get("summonerName"))
    if riot_id is None and summoner_name and "#" in summoner_name:
        riot_id = summoner_name
    return {
        "player_index": index,
        "team_id": team_id,
        "summoner_id": _identity_value(player.get("summonerId")),
        "puuid": _identity_value(player.get("puuid")),
        "summoner_name": summoner_name,
        "riot_id": riot_id,
        "champion_id": _integer(player.get("championId")),
        "champion_name": _champion_name(player.get("championName")),
        "role": _role_name(player.get("detectedTeamPosition") or player.get("selectedPosition")),
        "profile_icon_id": _integer(player.get("profileIconId")),
        "level": _integer(player.get("level")),
        "kills": kills,
        "deaths": deaths,
        "assists": assists,
        "total_damage": damage,
        "damage_per_minute": damage_per_minute,
        "gold_earned": gold,
        "gold_per_minute": gold_per_minute,
        "is_local": False,
        "cs": total_cs,
        "minions_killed": lane_cs,
        "neutral_minions_killed": jungle_cs,
        "items": items,
        "spells": spells,
        "stats": player_stats,
        "raw": player,
    }


def _played_at(stats, captured_at):
    for key in ("gameCreation", "gameStartTime", "dateCreated", "timestamp"):
        value = stats.get(key)
        if isinstance(value, bool):
            continue
        if isinstance(value, (int, float)):
            milliseconds = value if value > 10**12 else value * 1000
            try:
                return datetime.fromtimestamp(milliseconds / 1000, timezone.utc).isoformat(timespec="seconds")
            except (OverflowError, OSError, ValueError):
                continue
        if isinstance(value, str):
            if value.strip().isdigit():
                return _played_at({"timestamp": int(value.strip())}, captured_at)
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=timezone.utc)
                return parsed.astimezone(timezone.utc).isoformat(timespec="seconds")
            except ValueError:
                continue
    return captured_at


def _rank_entry(snapshot, queue_type):
    if not isinstance(snapshot, dict) or not queue_type:
        return None
    queue_map = snapshot.get("queueMap")
    if not isinstance(queue_map, dict):
        return None
    entry = queue_map.get(queue_type)
    if not isinstance(entry, dict):
        target_queue = str(queue_type).casefold()
        entry = next(
            (
                value
                for key, value in queue_map.items()
                if str(key).casefold() == target_queue
            ),
            None,
        )
    if not isinstance(entry, dict):
        return None
    tier = _text(entry.get("tier"))
    division = _text(entry.get("division"))
    tier = tier.upper() if tier else None
    division = division.upper() if division else None
    points = _integer(entry.get("leaguePoints"))
    if tier is None or points is None:
        return None
    return {"tier": tier, "division": division, "leaguePoints": points}


def _confirmed_lp_delta(queue_type, before, after):
    before_entry = _rank_entry(before, queue_type)
    after_entry = _rank_entry(after, queue_type)
    if not before_entry or not after_entry:
        return None
    if (
        before_entry["tier"] != after_entry["tier"]
        or before_entry["division"] != after_entry["division"]
    ):
        return None
    return after_entry["leaguePoints"] - before_entry["leaguePoints"]


def normalize_end_game_stats(
    stats,
    captured_at=None,
    rank_before=None,
    rank_after=None,
    mastery_update=None,
    fallback_account_key=None,
    fallback_account_puuid=None,
    fallback_account_riot_id=None,
):
    if not isinstance(stats, dict):
        raise ValueError("Le bloc de fin de partie doit être un objet.")
    game_id = _identity_value(stats.get("gameId"))
    if game_id is None:
        raise ValueError("Le bloc de fin de partie ne contient pas d’identifiant de partie.")
    account_key = _end_game_account_key(stats) or _identity_value(fallback_account_key)
    if account_key is None:
        raise ValueError("Le bloc de fin de partie ne permet pas d’identifier le compte.")

    captured_at = captured_at or _now_iso()
    game_length = _integer(stats.get("gameLength"))
    mode_key, mode_label, queue_type, queue_id = _classify_mode(stats)
    game_mode = _text(stats.get("gameMode"))
    teams = stats.get("teams") if isinstance(stats.get("teams"), list) else []
    rows = _team_player_rows(teams)
    local_team, local_team_id, local_player = _find_local_player(stats, rows)

    if local_player is None and isinstance(stats.get("localPlayer"), dict):
        local_player = stats["localPlayer"]
        local_team_id = _identity_value(local_player.get("teamId")) or local_team_id
    player_records = [
        _extract_player(stats, team_id, player, index, game_length)
        for index, (_, team_id, player) in enumerate(rows)
    ]
    local_record = next(
        (
            player
            for player in player_records
            if local_player is not None
            and (
                any(
                    _identity_value(player["raw"].get(field)) is not None
                    and _identity_value(player["raw"].get(field))
                    == _identity_value(local_player.get(field))
                    for field in (
                        "summonerId",
                        "accountId",
                        "userId",
                        "puuid",
                        "currentAccountId",
                    )
                )
                or player["raw"] is local_player
            )
        ),
        None,
    )
    if local_record is None and local_player is not None:
        local_record = _extract_player(stats, local_team_id, local_player, -1, game_length)
    for player in player_records:
        player["is_local"] = player is local_record
        player["raw"] = dict(player["raw"])
        player["raw"]["is_local"] = player["is_local"]
    if (
        local_record is not None
        and local_record["puuid"] is None
        and fallback_account_puuid is not None
    ):
        local_record["puuid"] = _identity_value(fallback_account_puuid)
    if local_record is not None and local_record["riot_id"] is None:
        fallback_riot_id = _text(fallback_account_riot_id)
        if fallback_riot_id and "#" in fallback_riot_id:
            local_record["riot_id"] = fallback_riot_id

    result = _text(stats.get("myTeamStatus"))
    if result:
        result_upper = result.upper()
        result = "WIN" if result_upper in ("WIN", "WON", "VICTORY") else (
            "LOSS" if result_upper in ("LOSS", "LOSE", "DEFEAT") else "UNKNOWN"
        )
    else:
        result = "UNKNOWN"
    if result == "UNKNOWN" and local_team:
        result = "WIN" if local_team.get("isWinningTeam") is True else (
            "LOSS" if local_team.get("isWinningTeam") is False else "UNKNOWN"
        )

    is_ranked = bool(stats.get("ranked") is True or (queue_type or "").upper().startswith("RANKED"))
    lp_delta = _confirmed_lp_delta(queue_type, rank_before, rank_after) if is_ranked else None
    mastery_points_gained = None
    if isinstance(mastery_update, dict):
        update_game_id = _identity_value(mastery_update.get("gameId"))
        update_champion_id = _integer(mastery_update.get("championId"))
        local_champion_id = local_record["champion_id"] if local_record else None
        if (
            mastery_update.get("available") is True
            and mastery_update.get("isEstimated") is not True
            and update_game_id == game_id
            and (update_champion_id is None or update_champion_id == local_champion_id)
        ):
            mastery_points_gained = _integer(mastery_update.get("championPointsGained"))

    account_xp_gained = (
        _integer(local_player.get("experienceEarned"))
        if isinstance(local_player, dict)
        else None
    )
    if account_xp_gained is None and local_record is not None:
        account_xp_gained = _integer(local_record["raw"].get("experienceEarned"))
    if account_xp_gained is None:
        account_xp_gained = _integer(stats.get("experienceEarned"))

    return {
        "account_key": account_key,
        "account_name": _text(
            stats.get("summonerName")
            or (
                f"{stats['gameName']}#{stats['tagLine']}"
                if stats.get("gameName") and stats.get("tagLine")
                else None
            )
        ),
        "game_id": game_id,
        "played_at": _played_at(stats, captured_at),
        "captured_at": captured_at,
        "game_length_seconds": game_length,
        "mode_key": mode_key,
        "mode_label": mode_label,
        "game_mode": game_mode,
        "game_type": _text(stats.get("gameType")),
        "queue_type": queue_type,
        "queue_id": queue_id,
        "is_ranked": is_ranked,
        "result": result,
        "local_team_id": local_team_id,
        "local_champion_id": local_record["champion_id"] if local_record else None,
        "local_champion_name": local_record["champion_name"] if local_record else None,
        "local_role": local_record["role"] if local_record else None,
        "local_kills": local_record["kills"] if local_record else None,
        "local_deaths": local_record["deaths"] if local_record else None,
        "local_assists": local_record["assists"] if local_record else None,
        "local_total_damage": local_record["total_damage"] if local_record else None,
        "local_damage_per_minute": local_record["damage_per_minute"] if local_record else None,
        "local_gold_earned": local_record["gold_earned"] if local_record else None,
        "local_gold_per_minute": local_record["gold_per_minute"] if local_record else None,
        "local_cs": local_record["cs"] if local_record else None,
        "mode_wins": _integer(local_record["raw"].get("wins")) if local_record else None,
        "mode_losses": _integer(local_record["raw"].get("losses")) if local_record else None,
        "lp_delta": lp_delta,
        "mastery_points_gained": mastery_points_gained,
        "account_xp_gained": account_xp_gained,
        "rank_before": rank_before if isinstance(rank_before, dict) else None,
        "rank_after": rank_after if isinstance(rank_after, dict) else None,
        "match": _sanitize_payload(stats),
        "players": player_records,
    }


def normalize_imported_match(
    record,
    account_key,
    account_name=None,
    source="opgg",
    captured_at=None,
):
    if not isinstance(record, dict):
        raise ValueError("Chaque partie importée doit être un objet.")
    source_key = _text(source)
    if source_key not in ("opgg", "dpm", "lcu_history"):
        raise ValueError("La source d’import n’est pas prise en charge.")
    account_key = _identity_value(account_key)
    if account_key is None:
        raise ValueError("L’import doit être associé à un compte.")
    game_id = _identity_value(record.get("match_id") or record.get("game_id"))
    if game_id is None:
        raise ValueError("Une partie importée doit avoir un identifiant stable.")
    played_at_value = record.get("played_at") or record.get("created_at")
    if played_at_value is None:
        raise ValueError("Une partie importée doit avoir sa date de début.")

    captured_at = captured_at or _now_iso()
    played_at = _played_at({"timestamp": played_at_value}, None)
    if played_at is None:
        raise ValueError("La date de début de la partie importée est invalide.")
    game_length = _integer(
        record.get("game_length_seconds") or record.get("duration_seconds")
    )
    queue_type = _text(record.get("queue_type"))
    game_mode = _text(record.get("game_mode"))
    queue_id = _integer(record.get("queue_id"))
    derived_mode, derived_label, _, _ = _classify_mode(
        {
            "queueType": queue_type,
            "queueId": queue_id,
            "gameMode": game_mode,
        }
    )
    mode_key = _text(record.get("mode_key")) or derived_mode
    mode_label = _text(record.get("mode_label")) or derived_label
    mode_key, mode_label = _canonicalize_mode(mode_key, mode_label)
    source_players = record.get("players")
    source_players = source_players if isinstance(source_players, list) else []
    players = []

    for index, source_player in enumerate(source_players):
        if not isinstance(source_player, dict):
            continue
        player_stats = source_player.get("stats")
        player_stats = dict(player_stats) if isinstance(player_stats, dict) else {}
        stat_aliases = {
            "CHAMPIONS_KILLED": "kills",
            "NUM_DEATHS": "deaths",
            "ASSISTS": "assists",
            "TOTAL_DAMAGE_DEALT_TO_CHAMPIONS": "total_damage",
            "GOLD_EARNED": "gold_earned",
            "MINIONS_KILLED": "minions_killed",
            "NEUTRAL_MINIONS_KILLED": "neutral_minions_killed",
        }
        for stat_key, source_key_name in stat_aliases.items():
            value = source_player.get(source_key_name)
            if value is not None:
                player_stats.setdefault(stat_key, value)
        player_payload = {
            "summonerId": source_player.get("summoner_id"),
            "puuid": source_player.get("puuid"),
            "summonerName": source_player.get("summoner_name"),
            "riotId": source_player.get("riot_id"),
            "championId": source_player.get("champion_id"),
            "championName": source_player.get("champion_name"),
            "detectedTeamPosition": source_player.get("role"),
            "profileIconId": source_player.get("profile_icon_id"),
            "level": source_player.get("level"),
            "items": source_player.get("items"),
            "stats": player_stats,
        }
        player = _extract_player(
            {},
            _identity_value(source_player.get("team_id")) or "unknown",
            player_payload,
            index,
            game_length,
        )
        player["is_local"] = source_player.get("is_local") is True
        player["items"] = (
            list(source_player["items"])
            if isinstance(source_player.get("items"), list)
            else []
        )
        player["spells"] = (
            list(source_player["spells"])
            if isinstance(source_player.get("spells"), list)
            else []
        )
        player["stats"] = _sanitize_payload(player_stats)
        player_raw = (
            dict(source_player["raw"])
            if isinstance(source_player.get("raw"), dict)
            else dict(player_payload)
        )
        player_raw["is_local"] = player["is_local"]
        player["raw"] = _sanitize_payload(player_raw)
        players.append(player)

    local_index = _integer(record.get("local_player_index"))
    local_player = next(
        (
            player
            for index, player in enumerate(players)
            if player.get("raw", {}).get("is_local") is True
            or (local_index is not None and index == local_index)
        ),
        None,
    )
    if local_player is None:
        target_riot_id = _text(account_name)
        if target_riot_id:
            local_player = next(
                (
                    player
                    for player in players
                    if player["riot_id"]
                    and player["riot_id"].casefold() == target_riot_id.casefold()
                ),
                None,
            )
    local_team_id = _identity_value(
        record.get("local_team_id")
        or (local_player.get("team_id") if local_player else None)
    )
    result_value = (_text(record.get("result")) or "UNKNOWN").upper()
    result = {
        "WIN": "WIN",
        "WON": "WIN",
        "VICTORY": "WIN",
        "VICTOIRE": "WIN",
        "LOSS": "LOSS",
        "LOSE": "LOSS",
        "DEFEAT": "LOSS",
        "DÉFAITE": "LOSS",
    }.get(result_value, "UNKNOWN")
    local_stats = local_player or {}
    ranked_value = record.get("is_ranked")
    is_ranked = (
        ranked_value is True
        or (
            isinstance(ranked_value, str)
            and ranked_value.strip().casefold() in ("true", "1", "yes")
        )
        or mode_key.startswith("ranked")
        or bool(queue_type and queue_type.upper().startswith("RANKED"))
    )
    raw_match = (
        record.get("raw")
        if isinstance(record.get("raw"), dict)
        else record
    )

    return {
        "account_key": account_key,
        "account_name": _text(account_name or record.get("account_name")),
        "game_id": game_id,
        "played_at": played_at,
        "captured_at": captured_at,
        "game_length_seconds": game_length,
        "mode_key": mode_key,
        "mode_label": mode_label,
        "game_mode": game_mode,
        "game_type": _text(record.get("game_type")),
        "queue_type": queue_type,
        "queue_id": queue_id,
        "is_ranked": is_ranked,
        "result": result,
        "local_team_id": local_team_id,
        "local_champion_id": local_stats.get("champion_id"),
        "local_champion_name": local_stats.get("champion_name"),
        "local_role": local_stats.get("role"),
        "local_kills": local_stats.get("kills"),
        "local_deaths": local_stats.get("deaths"),
        "local_assists": local_stats.get("assists"),
        "local_total_damage": local_stats.get("total_damage"),
        "local_damage_per_minute": local_stats.get("damage_per_minute"),
        "local_gold_earned": local_stats.get("gold_earned"),
        "local_gold_per_minute": local_stats.get("gold_per_minute"),
        "local_cs": local_stats.get("cs"),
        "lp_delta": None,
        "mastery_points_gained": None,
        "account_xp_gained": None,
        "rank_before": None,
        "rank_after": None,
        "match": _sanitize_payload(raw_match),
        "players": players,
        "source_key": source_key,
        "is_imported": True,
    }


def normalize_lcu_history_match(record, account, captured_at=None):
    if not isinstance(record, dict):
        raise ValueError("Chaque partie du client doit être un objet.")
    if not isinstance(account, dict):
        raise ValueError("Le compte connecté du client est invalide.")
    account_key = _identity_value(account.get("summonerId"))
    if account_key is None:
        raise ValueError("Le compte connecté ne fournit pas d’identifiant stable.")

    account_name = _text(
        account.get("gameName")
        and account.get("tagLine")
        and f"{account['gameName']}#{account['tagLine']}"
    ) or _text(account.get("displayName") or account.get("name"))
    target_ids = {
        value
        for value in (
            _identity_value(account.get("summonerId")),
            _identity_value(account.get("puuid")),
            _identity_value(account.get("accountId")),
            _identity_value(account.get("currentAccountId")),
        )
        if value is not None
    }

    identities = {
        _identity_value(identity.get("participantId")): identity.get("player", {})
        for identity in record.get("participantIdentities", [])
        if isinstance(identity, dict)
        and _identity_value(identity.get("participantId")) is not None
        and isinstance(identity.get("player"), dict)
    }
    teams = {
        _identity_value(team.get("teamId")): team
        for team in record.get("teams", [])
        if isinstance(team, dict)
        and _identity_value(team.get("teamId")) is not None
    }
    players = []
    local_index = None

    for participant in record.get("participants", []):
        if not isinstance(participant, dict):
            continue
        participant_id = _identity_value(participant.get("participantId"))
        identity = identities.get(participant_id, {})
        participant_ids = {
            value
            for value in (
                _identity_value(identity.get("summonerId")),
                _identity_value(identity.get("puuid")),
                _identity_value(identity.get("accountId")),
                _identity_value(identity.get("currentAccountId")),
            )
            if value is not None
        }
        is_local = bool(target_ids.intersection(participant_ids))
        stats = participant.get("stats")
        stats = stats if isinstance(stats, dict) else {}
        timeline = participant.get("timeline")
        timeline = timeline if isinstance(timeline, dict) else {}
        riot_id = _riot_id(identity)
        items = [
            item_id
            for item_id in (_integer(stats.get(f"item{slot}")) for slot in range(7))
            if item_id is not None and item_id > 0
        ]
        player = {
            "team_id": participant.get("teamId"),
            "summoner_id": identity.get("summonerId"),
            "puuid": identity.get("puuid") or participant.get("puuid"),
            "summoner_name": identity.get("summonerName"),
            "riot_id": riot_id,
            "champion_id": participant.get("championId"),
            "role": timeline.get("lane") or timeline.get("role"),
            "profile_icon_id": identity.get("profileIcon"),
            "level": stats.get("champLevel"),
            "kills": stats.get("kills"),
            "deaths": stats.get("deaths"),
            "assists": stats.get("assists"),
            "total_damage": stats.get("totalDamageDealtToChampions"),
            "gold_earned": stats.get("goldEarned"),
            "minions_killed": stats.get("totalMinionsKilled"),
            "neutral_minions_killed": stats.get("neutralMinionsKilled"),
            "items": items,
            "spells": [
                spell_id
                for spell_id in (
                    _integer(participant.get("spell1Id")),
                    _integer(participant.get("spell2Id")),
                )
                if spell_id is not None
            ],
            "stats": stats,
            "is_local": is_local,
            "raw": {
                "identity": identity,
                "participant": participant,
            },
        }
        if is_local:
            local_index = len(players)
        players.append(player)

    if local_index is None:
        raise ValueError(
            "La partie ne contient pas le compte LoL actuellement connecté."
        )
    local_team_id = _identity_value(players[local_index].get("team_id"))
    local_team = teams.get(local_team_id, {})
    team_result = _text(local_team.get("win"))
    result = {
        "WIN": "WIN",
        "WON": "WIN",
        "VICTORY": "WIN",
        "VICTOIRE": "WIN",
        "FAIL": "LOSS",
        "LOSS": "LOSS",
        "LOSE": "LOSS",
        "DEFEAT": "LOSS",
        "DÉFAITE": "LOSS",
    }.get(team_result.upper() if team_result else "", "UNKNOWN")
    game_id = _identity_value(record.get("gameId"))
    if game_id is None:
        raise ValueError("La partie du client ne fournit pas d’identifiant stable.")
    played_at = record.get("gameCreation") or record.get("gameCreationDate")
    if played_at is None:
        raise ValueError("La partie du client ne fournit pas de date de début.")
    queue_id = _integer(record.get("queueId"))
    mode_key, mode_label, queue_type, _ = _classify_mode(
        {
            "queueId": queue_id,
            "gameMode": record.get("gameMode"),
        }
    )
    raw_match = _sanitize_payload(record)
    return normalize_imported_match(
        {
            "game_id": game_id,
            "played_at": played_at,
            "game_length_seconds": record.get("gameDuration"),
            "mode_key": mode_key,
            "mode_label": mode_label,
            "game_mode": record.get("gameMode"),
            "game_type": record.get("gameType"),
            "queue_id": queue_id,
            "queue_type": queue_type,
            "is_ranked": mode_key.startswith("ranked"),
            "result": result,
            "local_player_index": local_index,
            "local_team_id": local_team_id,
            "players": players,
            "raw": raw_match,
        },
        account_key=account_key,
        account_name=account_name,
        source="lcu_history",
        captured_at=captured_at,
    )


def _merge_json_values(existing, incoming, prefer_incoming=False):
    if isinstance(existing, dict) and isinstance(incoming, dict):
        merged = dict(existing)
        for key, value in incoming.items():
            if key not in merged or merged[key] is None:
                merged[key] = value
            else:
                merged[key] = _merge_json_values(
                    merged[key],
                    value,
                    prefer_incoming=prefer_incoming,
                )
        return merged
    if prefer_incoming and incoming is not None:
        return incoming
    return existing


def _merge_source_key(existing, incoming):
    sources = {
        source
        for source in str(existing or "").split("+")
        if source
    }
    if not sources:
        sources.add("lcu")
    sources.add(incoming)
    return "+".join(
        source
        for source in ("lcu", "lcu_history", "opgg", "dpm")
        if source in sources
    )


def _read_json_value(value, fallback):
    try:
        result = json.loads(value)
    except (TypeError, ValueError):
        return fallback
    return result


def _backfill_history_ranked_observations(connection):
    rows = connection.execute(
        """
        SELECT account_key, account_name, game_id, played_at, captured_at,
               mode_key, source_key, pre_rank_json, post_rank_json, match_json
        FROM history_matches
        WHERE mode_key IN (?, ?)
        ORDER BY account_key, captured_at, game_id
        """,
        tuple(_RANKED_QUEUE_TYPES),
    ).fetchall()
    for row in rows:
        raw_match = _read_json_value(row["match_json"], None)
        if not isinstance(raw_match, dict):
            continue
        source_snapshots = raw_match.get("importedSources")
        end_game_snapshot = (
            source_snapshots.get("lcu")
            if isinstance(source_snapshots, dict)
            else None
        )
        if not isinstance(end_game_snapshot, dict):
            if "lcu" not in str(row["source_key"]).split("+"):
                continue
            end_game_snapshot = raw_match
        if _identity_value(end_game_snapshot.get("gameId")) is None:
            continue
        match = normalize_end_game_stats(
            end_game_snapshot,
            captured_at=row["captured_at"],
            rank_before=_read_json_value(row["pre_rank_json"], None),
            rank_after=_read_json_value(row["post_rank_json"], None),
            fallback_account_key=row["account_key"],
            fallback_account_riot_id=row["account_name"],
        )
        if (
            match["mode_key"] != row["mode_key"]
            or match["mode_wins"] is None
            or match["mode_losses"] is None
        ):
            continue
        _store_ranked_observation(connection, match)


def _store_ranked_observation(connection, match):
    if match["mode_key"] not in _RANKED_QUEUE_TYPES:
        return
    wins = match.get("mode_wins")
    losses = match.get("mode_losses")
    if wins is None or losses is None:
        return
    connection.execute(
        """
        INSERT INTO history_ranked_observations (
            account_key, mode_key, mode_label, wins, losses,
            observed_at, played_at, game_id, post_rank_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(account_key, mode_key, game_id) DO UPDATE SET
            mode_label = excluded.mode_label,
            wins = excluded.wins,
            losses = excluded.losses,
            observed_at = MAX(history_ranked_observations.observed_at, excluded.observed_at),
            played_at = excluded.played_at,
            post_rank_json = COALESCE(
                excluded.post_rank_json,
                history_ranked_observations.post_rank_json
            )
        WHERE excluded.observed_at >= history_ranked_observations.observed_at
        """,
        (
            match["account_key"],
            match["mode_key"],
            match["mode_label"],
            wins,
            losses,
            match["captured_at"],
            match["played_at"],
            match["game_id"],
            _json_text(match["rank_after"]) if match.get("rank_after") else None,
        ),
    )
def _insert_history_player(connection, match_id, player, player_index=None):
    index = player_index if player_index is not None else player["player_index"]
    connection.execute(
        """
        INSERT INTO history_players (
            match_id, player_index, team_id, summoner_id, puuid, summoner_name,
            riot_id, champion_id, champion_name, role, profile_icon_id, level,
            kills, deaths, assists, total_damage, damage_per_minute, gold_earned,
            gold_per_minute, cs, minions_killed, neutral_minions_killed,
            items_json, spells_json, stats_json, rank_entries_json, rank_source,
            rank_captured_at, player_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            match_id,
            index,
            player["team_id"],
            player["summoner_id"],
            player.get("puuid"),
            player["summoner_name"],
            player["riot_id"],
            player["champion_id"],
            player["champion_name"],
            player["role"],
            player["profile_icon_id"],
            player["level"],
            player["kills"],
            player["deaths"],
            player["assists"],
            player["total_damage"],
            player["damage_per_minute"],
            player["gold_earned"],
            player["gold_per_minute"],
            player["cs"],
            player["minions_killed"],
            player["neutral_minions_killed"],
            _json_text(player["items"]),
            _json_text(player["spells"]),
            _json_text(player["stats"]),
            _json_text(player["rank_entries"]) if player.get("rank_entries") is not None else None,
            player.get("rank_source"),
            player.get("rank_captured_at"),
            _json_text(_sanitize_payload(player["raw"])),
        ),
    )


def _match_player_identity_matches(existing, incoming):
    if existing["puuid"] and incoming["puuid"]:
        if existing["puuid"] == incoming["puuid"]:
            return True
    if existing["summoner_id"] and incoming["summoner_id"]:
        return existing["summoner_id"] == incoming["summoner_id"]
    if existing["puuid"] and incoming["puuid"]:
        return False
    if existing["riot_id"] and incoming["riot_id"]:
        return existing["riot_id"].casefold() == incoming["riot_id"].casefold()
    if existing["summoner_name"] and incoming["summoner_name"]:
        return (
            existing["summoner_name"].casefold()
            == incoming["summoner_name"].casefold()
        )
    return False


def _merge_imported_players(connection, match_id, players, source, prefer_incoming):
    existing_rows = connection.execute(
        "SELECT * FROM history_players WHERE match_id = ? ORDER BY player_index",
        (match_id,),
    ).fetchall()
    changed = False
    next_index = max(
        (row["player_index"] for row in existing_rows),
        default=-1,
    ) + 1
    for player in players:
        matches = [
            row for row in existing_rows
            if _match_player_identity_matches(row, player)
        ]
        if len(matches) > 1:
            continue
        existing = matches[0] if matches else None
        if existing is None:
            _insert_history_player(connection, match_id, player, next_index)
            existing_rows.append(
                connection.execute(
                    "SELECT * FROM history_players WHERE match_id = ? AND player_index = ?",
                    (match_id, next_index),
                ).fetchone()
            )
            next_index += 1
            changed = True
            continue

        updates = {}
        for field in (
            "team_id",
            "summoner_id",
            "puuid",
            "summoner_name",
            "riot_id",
            "champion_id",
            "champion_name",
            "role",
            "profile_icon_id",
            "level",
            "kills",
            "deaths",
            "assists",
            "total_damage",
            "damage_per_minute",
            "gold_earned",
            "gold_per_minute",
            "cs",
            "minions_killed",
            "neutral_minions_killed",
        ):
            incoming = player.get(field)
            if incoming is not None and (
                existing[field] is None
                or (prefer_incoming and existing[field] != incoming)
            ):
                updates[field] = incoming

        for field, json_field in (
            ("items_json", "items"),
            ("spells_json", "spells"),
            ("stats_json", "stats"),
        ):
            old_value = _read_json_value(existing[field], {})
            new_value = player.get(json_field)
            if field in ("items_json", "spells_json"):
                old_empty = not old_value
                if new_value and (old_empty or prefer_incoming):
                    updates[field] = _json_text(new_value)
            else:
                merged = _merge_json_values(
                    old_value,
                    new_value if isinstance(new_value, dict) else {},
                    prefer_incoming=prefer_incoming,
                )
                if merged != old_value:
                    updates[field] = _json_text(merged)

        old_raw = _read_json_value(existing["player_json"], {})
        if not isinstance(old_raw, dict):
            old_raw = {"previousRaw": old_raw}
        source_raw = player.get("raw") or {}
        if old_raw == source_raw:
            pass
        else:
            imported_sources = old_raw.setdefault("importedSources", {})
            if imported_sources.get(source) != source_raw:
                imported_sources[source] = source_raw
                updates["player_json"] = _json_text(old_raw)

        if updates:
            assignments = ", ".join(f"{field} = ?" for field in updates)
            connection.execute(
                f"UPDATE history_players SET {assignments} WHERE id = ?",
                list(updates.values()) + [existing["id"]],
            )
            changed = True
    return changed


def _merge_history_match(connection, existing, match, source, prefer_incoming=False):
    updates = {}
    fields = (
        "account_name",
        "played_at",
        "captured_at",
        "game_length_seconds",
        "mode_key",
        "mode_label",
        "game_mode",
        "game_type",
        "queue_type",
        "queue_id",
        "is_ranked",
        "result",
        "local_team_id",
        "local_champion_id",
        "local_champion_name",
        "local_role",
        "local_kills",
        "local_deaths",
        "local_assists",
        "local_total_damage",
        "local_damage_per_minute",
        "local_gold_earned",
        "local_gold_per_minute",
        "local_cs",
        "lp_delta",
        "mastery_points_gained",
        "account_xp_gained",
        "pre_rank_json",
        "post_rank_json",
    )
    value_map = {
        "pre_rank_json": (
            _json_text(match["rank_before"]) if match["rank_before"] else None
        ),
        "post_rank_json": (
            _json_text(match["rank_after"]) if match["rank_after"] else None
        ),
    }
    for field in fields:
        incoming = value_map.get(field, match.get(field))
        current = existing[field]
        is_unknown_result = field == "result" and current == "UNKNOWN"
        if incoming is not None and (
            current is None
            or is_unknown_result
            or (prefer_incoming and current != incoming)
        ):
            updates[field] = incoming

    source_key = _merge_source_key(existing["source_key"], source)
    if source_key != existing["source_key"]:
        updates["source_key"] = source_key
    imported = bool(existing["is_imported"] or source != "lcu")
    if int(imported) != existing["is_imported"]:
        updates["is_imported"] = int(imported)

    old_raw = _read_json_value(existing["match_json"], {})
    if not isinstance(old_raw, dict):
        old_raw = {"previousRaw": old_raw}
    incoming_raw = match.get("match") or {}
    if prefer_incoming:
        merged_raw = _merge_json_values(
            incoming_raw if isinstance(incoming_raw, dict) else {},
            old_raw,
        )
        source_snapshots = (
            dict(old_raw["importedSources"])
            if isinstance(old_raw.get("importedSources"), dict)
            else {}
        )
        if not source_snapshots:
            previous_source = next(
                (
                    existing_source
                    for existing_source in str(existing["source_key"]).split("+")
                    if existing_source and existing_source != source
                ),
                None,
            )
            if previous_source:
                source_snapshots[previous_source] = old_raw
        if isinstance(incoming_raw, dict):
            source_snapshots[source] = incoming_raw
        merged_raw["importedSources"] = source_snapshots
    elif old_raw == incoming_raw:
        merged_raw = old_raw
    else:
        merged_raw = dict(old_raw)
        sources = merged_raw.setdefault("importedSources", {})
        if sources.get(source) != incoming_raw:
            sources[source] = incoming_raw
    raw_text = _json_text(_sanitize_payload(merged_raw))
    if raw_text != existing["match_json"]:
        updates["match_json"] = raw_text

    if updates:
        assignments = ", ".join(f"{field} = ?" for field in updates)
        connection.execute(
            f"UPDATE history_matches SET {assignments} WHERE id = ?",
            list(updates.values()) + [existing["id"]],
        )
    players_changed = _merge_imported_players(
        connection,
        existing["id"],
        match["players"],
        source,
        prefer_incoming,
    )
    return bool(updates or players_changed)


def import_history_matches(
    records,
    account_key,
    account_name=None,
    source="opgg",
    captured_at=None,
    db_path=None,
):
    if not isinstance(records, list):
        raise ValueError("Les parties à importer doivent être une liste.")
    normalized_matches = [
        normalize_imported_match(
            record,
            account_key=account_key,
            account_name=account_name,
            source=source,
            captured_at=captured_at,
        )
        for record in records
    ]
    return _store_normalized_history_matches(normalized_matches, db_path)


def import_lcu_match_history(records, account, captured_at=None, db_path=None):
    if not isinstance(records, list):
        raise ValueError("Les parties du client à importer doivent être une liste.")
    normalized_matches = [
        normalize_lcu_history_match(
            record,
            account=account,
            captured_at=captured_at,
        )
        for record in records
    ]
    return _store_normalized_history_matches(normalized_matches, db_path)


def _store_normalized_history_matches(normalized_matches, db_path=None):
    initialize_history_database(db_path)
    totals = {"inserted": 0, "enriched": 0, "unchanged": 0}
    with _database(db_path) as connection:
        for match in normalized_matches:
            existing = connection.execute(
                """
                SELECT * FROM history_matches
                WHERE account_key = ? AND game_id = ?
                """,
                (match["account_key"], match["game_id"]),
            ).fetchone()
            if existing is None:
                columns = (
                    "account_key",
                    "account_name",
                    "game_id",
                    "played_at",
                    "captured_at",
                    "game_length_seconds",
                    "mode_key",
                    "mode_label",
                    "game_mode",
                    "game_type",
                    "queue_type",
                    "queue_id",
                    "is_ranked",
                    "result",
                    "local_team_id",
                    "local_champion_id",
                    "local_champion_name",
                    "local_role",
                    "local_kills",
                    "local_deaths",
                    "local_assists",
                    "local_total_damage",
                    "local_damage_per_minute",
                    "local_gold_earned",
                    "local_gold_per_minute",
                    "local_cs",
                    "lp_delta",
                    "mastery_points_gained",
                    "account_xp_gained",
                    "pre_rank_json",
                    "post_rank_json",
                    "match_json",
                    "source_key",
                    "is_imported",
                )
                values = [
                    match[column]
                    for column in columns
                    if column
                    not in (
                        "pre_rank_json",
                        "post_rank_json",
                        "match_json",
                        "source_key",
                        "is_imported",
                    )
                ]
                values.extend(
                    [
                        _json_text(match["rank_before"]) if match["rank_before"] else None,
                        _json_text(match["rank_after"]) if match["rank_after"] else None,
                        _json_text(match["match"]),
                        match["source_key"],
                        1,
                    ]
                )
                placeholders = ", ".join("?" for _ in columns)
                cursor = connection.execute(
                    f"INSERT OR IGNORE INTO history_matches ({', '.join(columns)}) "
                    f"VALUES ({placeholders})",
                    values,
                )
                if cursor.rowcount:
                    match_db_id = cursor.lastrowid
                    for player in match["players"]:
                        _insert_history_player(connection, match_db_id, player)
                    totals["inserted"] += 1
                    continue
                existing = connection.execute(
                    """
                    SELECT * FROM history_matches
                    WHERE account_key = ? AND game_id = ?
                    """,
                    (match["account_key"], match["game_id"]),
                ).fetchone()
            changed = _merge_history_match(
                connection,
                existing,
                match,
                match["source_key"],
            )
            totals["enriched" if changed else "unchanged"] += 1
    return totals


def save_end_game_stats(
    stats,
    captured_at=None,
    rank_before=None,
    rank_after=None,
    mastery_update=None,
    db_path=None,
    fallback_account_key=None,
    fallback_account_puuid=None,
    fallback_account_riot_id=None,
):
    match = normalize_end_game_stats(
        stats,
        captured_at=captured_at,
        rank_before=rank_before,
        rank_after=rank_after,
        mastery_update=mastery_update,
        fallback_account_key=fallback_account_key,
        fallback_account_puuid=fallback_account_puuid,
        fallback_account_riot_id=fallback_account_riot_id,
    )
    initialize_history_database(db_path)
    with _database(db_path) as connection:
        cursor = connection.execute(
            """
            INSERT OR IGNORE INTO history_matches (
                account_key, account_name, game_id, played_at, captured_at, game_length_seconds,
                mode_key, mode_label, game_mode, game_type, queue_type, queue_id,
                is_ranked, result, local_team_id, local_champion_id, local_champion_name, local_role,
                local_kills, local_deaths, local_assists, local_total_damage,
                local_damage_per_minute, local_gold_earned, local_gold_per_minute,
                local_cs, lp_delta,
                mastery_points_gained, account_xp_gained, pre_rank_json,
                post_rank_json, match_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                match["account_key"],
                match["account_name"],
                match["game_id"],
                match["played_at"],
                match["captured_at"],
                match["game_length_seconds"],
                match["mode_key"],
                match["mode_label"],
                match["game_mode"],
                match["game_type"],
                match["queue_type"],
                match["queue_id"],
                int(match["is_ranked"]),
                match["result"],
                match["local_team_id"],
                match["local_champion_id"],
                match["local_champion_name"],
                match["local_role"],
                match["local_kills"],
                match["local_deaths"],
                match["local_assists"],
                match["local_total_damage"],
                match["local_damage_per_minute"],
                match["local_gold_earned"],
                match["local_gold_per_minute"],
                match["local_cs"],
                match["lp_delta"],
                match["mastery_points_gained"],
                match["account_xp_gained"],
                _json_text(match["rank_before"]) if match["rank_before"] else None,
                _json_text(match["rank_after"]) if match["rank_after"] else None,
                _json_text(match["match"]),
            ),
        )
        if cursor.rowcount == 0:
            existing = connection.execute(
                """
                SELECT * FROM history_matches
                WHERE account_key = ? AND game_id = ?
                """,
                (match["account_key"], match["game_id"]),
            ).fetchone()
            if existing and existing["is_imported"]:
                _merge_history_match(
                    connection,
                    existing,
                    match,
                    "lcu",
                    prefer_incoming=True,
                )
            _save_history_mode_record(connection, match)
            return False
        match_db_id = cursor.lastrowid
        for player in match["players"]:
            _insert_history_player(connection, match_db_id, player)
        _save_history_mode_record(connection, match)
    return True


def _save_history_mode_record(connection, match):
    wins = match["mode_wins"]
    losses = match["mode_losses"]
    if wins is None or losses is None:
        return

    _store_ranked_observation(connection, match)
    existing = connection.execute(
        """
        SELECT observed_at FROM history_mode_records
        WHERE account_key = ? AND mode_key = ?
        """,
        (match["account_key"], match["mode_key"]),
    ).fetchone()
    if existing is not None and existing["observed_at"] > match["captured_at"]:
        return

    connection.execute(
        """
        INSERT INTO history_mode_records (
            account_key, mode_key, mode_label, wins, losses, observed_at, game_id
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(account_key, mode_key) DO UPDATE SET
            mode_label = excluded.mode_label,
            wins = excluded.wins,
            losses = excluded.losses,
            observed_at = excluded.observed_at,
            game_id = excluded.game_id
        """,
        (
            match["account_key"],
            match["mode_key"],
            match["mode_label"],
            wins,
            losses,
            match["captured_at"],
            match["game_id"],
        ),
    )


def _player_from_row(row):
    player = dict(row)
    for field, json_field in (
        ("items", "items_json"),
        ("spells", "spells_json"),
        ("stats", "stats_json"),
        ("rank_entries", "rank_entries_json"),
        ("raw", "player_json"),
    ):
        value = player.pop(json_field)
        player[field] = _read_json_value(value, [] if field == "rank_entries" else {})
    player["is_local"] = (
        player["raw"].get("is_local")
        if isinstance(player["raw"], dict)
        and isinstance(player["raw"].get("is_local"), bool)
        else None
    )
    return player


def _rank_score(rank):
    if not isinstance(rank, dict) or rank.get("tier") not in _RANK_TIERS:
        return None
    tier_index = _RANK_TIERS.index(rank["tier"])
    points = _integer(rank.get("leaguePoints"))
    points = max(0, min(99, points or 0)) if tier_index < 7 else max(0, min(399, points or 0))
    division = rank.get("division")
    division_points = _RANK_DIVISION_POINTS.get(division, 0) if tier_index < 7 else 0
    return tier_index * 400 + division_points + points


def _rank_from_score(score):
    bounded_score = max(0, min(len(_RANK_TIERS) * 400 - 1, int(round(score))))
    tier_index = bounded_score // 400
    remainder = bounded_score % 400
    tier = _RANK_TIERS[tier_index]
    if tier_index >= 7:
        return {
            "queueType": None,
            "queueLabel": "Rang moyen",
            "tier": tier,
            "division": None,
            "leaguePoints": remainder,
        }
    division_index = min(3, remainder // 100)
    return {
        "queueType": None,
        "queueLabel": "Rang moyen",
        "tier": tier,
        "division": ("IV", "III", "II", "I")[division_index],
        "leaguePoints": remainder % 100,
    }


def _selected_player_rank(player, mode_key):
    ranks = player.get("rank_entries")
    if not isinstance(ranks, list):
        return None
    required_queue = {
        "ranked_solo": "RANKED_SOLO_5x5",
        "ranked_flex": "RANKED_FLEX_SR",
    }.get(mode_key)
    if required_queue:
        return next(
            (rank for rank in ranks if rank.get("queueType") == required_queue
             and _rank_score(rank) is not None),
            None,
        )
    ranked = [(rank, _rank_score(rank)) for rank in ranks]
    ranked = [(rank, score) for rank, score in ranked if score is not None]
    return max(ranked, key=lambda item: item[1])[0] if ranked else None


def _average_player_rank(players, mode_key):
    ranked_players = []
    for player in players:
        rank = _selected_player_rank(player, mode_key)
        score = _rank_score(rank)
        if score is not None:
            ranked_players.append((player, score))
    if not ranked_players:
        return None
    average = _rank_from_score(
        sum(score for _, score in ranked_players) / len(ranked_players)
    )
    sources = {player.get("rank_source") for player, _ in ranked_players}
    if sources == {"current"}:
        average["source"] = "current"
    elif sources == {"match_end"}:
        average["source"] = "match_end"
    else:
        average["source"] = "mixed"
    return average


def _add_game_rank_summaries(game):
    players = game["players"]
    for player in players:
        player["display_rank"] = _selected_player_rank(player, game["mode_key"])
    team_ids = {str(player["team_id"]) for player in players}
    game["team_rank_averages"] = {
        team_id: _average_player_rank(
            [player for player in players if str(player["team_id"]) == team_id],
            game["mode_key"],
        )
        for team_id in team_ids
    }
    game["rank_average"] = _average_player_rank(players, game["mode_key"])


def _puuid_from_player_payload(payload):
    if not isinstance(payload, dict):
        return None
    puuid = _identity_value(payload.get("puuid"))
    if puuid:
        return puuid
    for key in ("identity", "player", "participant"):
        puuid = _puuid_from_player_payload(payload.get(key))
        if puuid:
            return puuid
    imported_sources = payload.get("importedSources")
    if isinstance(imported_sources, dict):
        for source_payload in imported_sources.values():
            puuid = _puuid_from_player_payload(source_payload)
            if puuid:
                return puuid
    return None


def _rank_capture_player_from_row(row):
    player = dict(row)
    raw_payload = _read_json_value(player.pop("player_json", None), {})
    if not player.get("puuid"):
        player["puuid"] = _puuid_from_player_payload(raw_payload)
    return player


def get_match_players_for_rank_capture(account_key, game_id, db_path=None):
    initialize_history_database(db_path)
    with _database(db_path) as connection:
        match = connection.execute(
            "SELECT id FROM history_matches WHERE account_key = ? AND game_id = ?",
            (str(account_key), str(game_id)),
        ).fetchone()
        if match is None:
            return []
        rows = connection.execute(
            """
            SELECT id, match_id, player_index, team_id, summoner_id, puuid,
                   summoner_name, riot_id, champion_id, kills, deaths, assists,
                   rank_entries_json, rank_source, player_json
            FROM history_players WHERE match_id = ? ORDER BY player_index
            """,
            (match["id"],),
        ).fetchall()
    return [_rank_capture_player_from_row(row) for row in rows]


def save_player_identity_snapshot(
    player_id,
    puuid=None,
    riot_id=None,
    db_path=None,
):
    puuid = _identity_value(puuid)
    riot_id = _text(riot_id)
    if riot_id and "#" not in riot_id:
        riot_id = None
    if puuid is None and riot_id is None:
        return False

    initialize_history_database(db_path)
    with _database(db_path) as connection:
        cursor = connection.execute(
            """
            UPDATE history_players
            SET puuid = COALESCE(NULLIF(puuid, ''), ?),
                riot_id = CASE
                    WHEN riot_id IS NULL OR instr(riot_id, '#') = 0
                    THEN COALESCE(?, riot_id)
                    ELSE riot_id
                END
            WHERE id = ?
            """,
            (puuid, riot_id, player_id),
        )
    return cursor.rowcount > 0


def get_players_missing_rank_snapshots(account_key=None, db_path=None):
    initialize_history_database(db_path)
    with _database(db_path) as connection:
        rows = connection.execute(
            """
            SELECT p.id, p.match_id, p.player_index, p.summoner_id, p.puuid,
                   p.summoner_name, p.riot_id, p.player_json, p.rank_entries_json,
                   p.rank_source, m.account_key, m.game_id
            FROM history_players AS p
            JOIN history_matches AS m ON m.id = p.match_id
            WHERE (p.rank_entries_json IS NULL
                   OR instr(p.rank_entries_json, '"unavailable":true') > 0
                   OR p.riot_id IS NULL
                   OR instr(p.riot_id, '#') = 0)
              AND (? IS NULL OR m.account_key = ?)
            ORDER BY p.match_id, p.player_index
            """,
            (str(account_key) if account_key else None, str(account_key) if account_key else None),
        ).fetchall()
    return [_rank_capture_player_from_row(row) for row in rows]


def get_history_games_for_enrichment(account_key=None, db_path=None):
    initialize_history_database(db_path)
    with _database(db_path) as connection:
        rows = connection.execute(
            """
            SELECT account_key, game_id FROM history_matches
            WHERE (? IS NULL OR account_key = ?)
            ORDER BY played_at DESC
            """,
            (str(account_key) if account_key else None, str(account_key) if account_key else None),
        ).fetchall()
    return [(row["account_key"], row["game_id"]) for row in rows]


def save_player_rank_snapshot(
    player_id,
    rank_entries,
    source,
    captured_at=None,
    db_path=None,
):
    if source not in ("match_end", "current"):
        raise ValueError("La provenance du rang doit être match_end ou current.")
    if not isinstance(rank_entries, list):
        raise ValueError("Les rangs d’un joueur doivent être une liste.")
    initialize_history_database(db_path)
    with _database(db_path) as connection:
        cursor = connection.execute(
            """
            UPDATE history_players
            SET rank_entries_json = ?, rank_source = ?, rank_captured_at = ?
            WHERE id = ?
              AND (
                  rank_entries_json IS NULL
                  OR (rank_source = 'current' AND ? IN ('current', 'match_end'))
                  OR (rank_entries_json = '[]' AND ? IN ('current', 'match_end'))
                  OR (instr(rank_entries_json, '"unavailable":true') > 0
                      AND (rank_source != 'match_end' OR ? = 'match_end'))
              )
            """,
            (
                _json_text(rank_entries),
                source,
                captured_at or _now_iso(),
                player_id,
                source,
                source,
                source,
            ),
        )
    return cursor.rowcount > 0


def _match_from_row(row):
    match = dict(row)
    for field, json_field in (
        ("rankBefore", "pre_rank_json"),
        ("rankAfter", "post_rank_json"),
        ("raw", "match_json"),
    ):
        value = match.pop(json_field)
        match[field] = json.loads(value) if value else None
    match["is_ranked"] = bool(match["is_ranked"])
    match["is_imported"] = bool(match["is_imported"])
    match["mode_key"], match["mode_label"] = _canonicalize_mode(
        match["mode_key"],
        match["mode_label"],
    )
    return match


def list_history_accounts(db_path=None):
    if not os.path.exists(db_path or HISTORY_DB_PATH):
        return []
    with _database(db_path) as connection:
        rows = connection.execute(
            """
            SELECT account_key, MAX(account_name) AS account_name,
                   MAX(played_at) AS latest_game, COUNT(*) AS game_count
            FROM history_matches
            GROUP BY account_key
            ORDER BY latest_game DESC
            """
        ).fetchall()
    return [dict(row) for row in rows]


def _contains_bot_flag(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if _key(key) in ("bot", "isbot") and item is True:
                return True
            if _contains_bot_flag(item):
                return True
    elif isinstance(value, list):
        return any(_contains_bot_flag(item) for item in value)
    return False


def _history_player_groups(account_key, db_path=None):
    account_key = _identity_value(account_key)
    if account_key is None:
        return []

    with _database(db_path) as connection:
        rows = connection.execute(
            """
            SELECT hp.puuid, hp.summoner_id, hp.summoner_name, hp.riot_id,
                   hp.player_json, hm.id AS match_id
            FROM history_players hp
            JOIN history_matches hm ON hm.id = hp.match_id
            WHERE hm.account_key = ?
              AND UPPER(COALESCE(hm.game_type, '')) NOT LIKE '%CUSTOM%'
              AND LOWER(COALESCE(hm.mode_key, '')) NOT IN ('practice_tool', 'practicetool')
            ORDER BY hm.played_at DESC, hm.id DESC, hp.player_index
            """,
            (account_key,),
        ).fetchall()

    groups = []
    for row in rows:
        player = {
            field: _identity_value(row[field])
            for field in ("puuid", "summoner_id", "summoner_name", "riot_id")
        }
        raw_player = _read_json_value(row["player_json"], {})
        if (
            not (player["puuid"] or player["summoner_id"] or player["riot_id"])
            or not (player["riot_id"] or player["summoner_name"])
            or (isinstance(raw_player, dict) and raw_player.get("is_local") is True)
            or _contains_bot_flag(raw_player)
            or player["summoner_id"] == account_key
        ):
            continue

        matches = [
            group for group in groups
            if _match_player_identity_matches(group, player)
        ]
        if len(matches) > 1:
            continue
        if matches:
            group = matches[0]
            for field, value in player.items():
                if not group[field] and value:
                    group[field] = value
        else:
            group = dict(player)
            group["match_ids"] = set()
            groups.append(group)
        group["match_ids"].add(row["match_id"])

    for group in groups:
        if group["puuid"]:
            group["player_key"] = f"puuid:{group['puuid']}"
        elif group["summoner_id"]:
            group["player_key"] = f"summoner_id:{group['summoner_id']}"
        elif group["riot_id"]:
            group["player_key"] = f"riot_id:{group['riot_id'].casefold()}"
        else:
            group["player_key"] = f"name:{group['summoner_name'].casefold()}"
        group["games_played"] = len(group["match_ids"])
        group["display_name"] = group["riot_id"] or group["summoner_name"]
    groups.sort(
        key=lambda group: (
            -group["games_played"],
            group["display_name"].casefold(),
        )
    )
    return groups


def list_history_players(account_key=None, db_path=None):
    initialize_history_database(db_path)
    groups = _history_player_groups(account_key, db_path=db_path)
    players = [
        {
            "playerKey": group["player_key"],
            "name": group["display_name"],
            "riotId": group["riot_id"],
            "gamesPlayed": group["games_played"],
        }
        for group in groups
    ]
    return {"players": players, "topPlayers": players[:5]}


def _ranked_segments(connection, account_key):
    if not account_key:
        return []
    rows = connection.execute(
        """
        SELECT mode_key, mode_label, wins, losses, observed_at, played_at,
               game_id, post_rank_json
        FROM history_ranked_observations
        WHERE account_key = ?
        ORDER BY mode_key, observed_at, game_id
        """,
        (str(account_key),),
    ).fetchall()
    observations_by_mode = {}
    for row in rows:
        observations_by_mode.setdefault(row["mode_key"], []).append(row)

    segments = []
    for mode_key, queue_type in _RANKED_QUEUE_TYPES.items():
        observations = observations_by_mode.get(mode_key, [])
        current = None
        previous_total = None
        segment_number = 0
        mode_segments = []
        for observation in observations:
            total = observation["wins"] + observation["losses"]
            if current is None or (
                previous_total is not None and total < previous_total
            ):
                if current is not None:
                    current["end_at"] = observation["played_at"]
                    mode_segments.append(current)
                segment_number += 1
                current = {
                    "mode_key": mode_key,
                    "mode": observation["mode_label"],
                    "segment": segment_number,
                    "id": f"{mode_key}:{observation['game_id']}",
                    "start_at": observation["played_at"],
                    "end_at": None,
                    "observations": [],
                }
            current["observations"].append(observation)
            previous_total = total
        if current is not None:
            mode_segments.append(current)

        for segment in mode_segments:
            observations = segment.pop("observations")
            last_observation = observations[-1]
            wins = last_observation["wins"]
            losses = last_observation["losses"]
            rank = None
            rank_captured_at = None
            for observation in reversed(observations):
                rank = _rank_entry(
                    _read_json_value(observation["post_rank_json"], None),
                    queue_type,
                )
                if rank is not None:
                    rank_captured_at = observation["observed_at"]
                    rank = {
                        **rank,
                        "queueType": queue_type,
                        "queueLabel": "Solo/Duo" if mode_key == "ranked_solo" else "Flex",
                    }
                    break

            match_clauses = [
                "account_key = ?",
                "mode_key = ?",
                "played_at >= ?",
            ]
            match_params = [str(account_key), mode_key, segment["start_at"]]
            if segment["end_at"] is not None:
                match_clauses.append("played_at < ?")
                match_params.append(segment["end_at"])
            recorded = connection.execute(
                f"""
                SELECT COUNT(*) AS games,
                       SUM(CASE WHEN result = 'WIN' THEN 1 ELSE 0 END) AS wins,
                       SUM(CASE WHEN result = 'LOSS' THEN 1 ELSE 0 END) AS losses
                FROM history_matches
                WHERE {' AND '.join(match_clauses)}
                """,
                match_params,
            ).fetchone()
            start_date = segment["start_at"][:10]
            if segment["end_at"] is None:
                end_date = datetime.now(timezone.utc).date().isoformat()
            else:
                end_exclusive = datetime.fromisoformat(
                    segment["end_at"].replace("Z", "+00:00")
                )
                end_date = datetime.fromtimestamp(
                    end_exclusive.timestamp() - 1,
                    timezone.utc,
                ).date().isoformat()
            counter_games = wins + losses
            segments.append({
                "id": segment["id"],
                "modeKey": mode_key,
                "mode": segment["mode"],
                "segment": segment["segment"],
                "startAt": segment["start_at"],
                "endAt": segment["end_at"],
                "startDate": start_date,
                "endDate": end_date,
                "isCurrent": segment["end_at"] is None,
                "wins": wins,
                "losses": losses,
                "games": counter_games,
                "winRate": round(wins * 100 / counter_games, 1) if counter_games else None,
                "recordedGames": recorded["games"] or 0,
                "recordedWins": recorded["wins"] or 0,
                "recordedLosses": recorded["losses"] or 0,
                "finalRank": rank,
                "finalRankAt": rank_captured_at,
            })

    segments.sort(
        key=lambda segment: (segment["startAt"], segment["modeKey"]),
        reverse=True,
    )
    return segments


def get_history_ranked_segments(account_key=None, db_path=None):
    if account_key is None or not str(account_key).strip():
        return []
    initialize_history_database(db_path)
    with _database(db_path) as connection:
        return _ranked_segments(connection, account_key)


def _history_date(value, label):
    if value is None or not str(value).strip():
        return None
    try:
        parsed = datetime.strptime(str(value), "%Y-%m-%d").date()
    except ValueError as error:
        raise ValueError(f"La date « {label} » doit être au format AAAA-MM-JJ.") from error
    if parsed.isoformat() != str(value):
        raise ValueError(f"La date « {label} » doit être au format AAAA-MM-JJ.")
    return parsed


def _history_filters(
    account_key=None,
    mode=None,
    result=None,
    days=None,
    start_date=None,
    end_date=None,
    segment_id=None,
    db_path=None,
    champion_id=None,
    mode_group=None,
):
    clauses = []
    params = []
    if account_key:
        clauses.append("account_key = ?")
        params.append(str(account_key))
    if mode_group:
        mode_group_prefixes = {
            "ranked": "ranked%",
            "normal": "normal%",
            "aram": "aram%",
            "arena": "arena%",
        }
        if mode_group == "other":
            clauses.extend((
                "mode_key NOT LIKE ?",
                "mode_key NOT LIKE ?",
                "mode_key NOT LIKE ?",
                "mode_key NOT LIKE ?",
            ))
            params.extend(("ranked%", "normal%", "aram%", "arena%"))
        elif mode_group in mode_group_prefixes:
            clauses.append("mode_key LIKE ?")
            params.append(mode_group_prefixes[mode_group])
        else:
            raise ValueError("La catégorie du mode est invalide.")
    if mode == "other":
        known_modes = [
            "ranked_solo",
            "ranked_flex",
            "normal_draft",
            "normal_blind",
            "quickplay",
            "aram",
            "aram_chaos",
            "arena",
            "practice_tool",
            "practicetool",
        ]
        placeholders = ",".join("?" for _ in known_modes)
        clauses.append(f"mode_key NOT IN ({placeholders})")
        params.extend(known_modes)
    elif mode and mode != "all":
        if mode == "practice_tool":
            clauses.append("mode_key IN (?, ?)")
            params.extend(("practice_tool", "practicetool"))
        else:
            clauses.append("mode_key = ?")
            params.append(str(mode))
    if result in ("WIN", "LOSS"):
        clauses.append("result = ?")
        params.append(result)
    if champion_id is not None and str(champion_id).strip():
        try:
            champion_id = int(champion_id)
        except (TypeError, ValueError) as error:
            raise ValueError("L’identifiant du champion est invalide.") from error
        if champion_id <= 0:
            raise ValueError("L’identifiant du champion est invalide.")
        clauses.append("local_champion_id = ?")
        params.append(champion_id)
    parsed_start = _history_date(start_date, "du début")
    parsed_end = _history_date(end_date, "de fin")
    if parsed_start and parsed_end and parsed_start > parsed_end:
        raise ValueError("La date de début doit précéder ou égaler la date de fin.")
    if segment_id:
        if not account_key:
            raise ValueError("Un compte doit être sélectionné pour filtrer par segment.")
        if parsed_start or parsed_end or (days and _integer(days) and _integer(days) > 0):
            raise ValueError("Choisissez un segment ou une autre période, pas les deux.")
        segments = get_history_ranked_segments(account_key, db_path=db_path)
        segment = next(
            (item for item in segments if item["id"] == str(segment_id)),
            None,
        )
        if segment is None:
            raise ValueError("Le segment sélectionné n’existe plus dans cet historique.")
        clauses.append("played_at >= ?")
        params.append(segment["startAt"])
        if segment["endAt"] is not None:
            clauses.append("played_at < ?")
            params.append(segment["endAt"])
    else:
        if (parsed_start or parsed_end) and days and _integer(days) and _integer(days) > 0:
            raise ValueError("Choisissez des dates ou une période en jours, pas les deux.")
        if parsed_start:
            clauses.append("played_at >= ?")
            params.append(datetime.combine(
                parsed_start,
                datetime.min.time(),
                timezone.utc,
            ).isoformat(timespec="seconds"))
        if parsed_end:
            day_after_end = parsed_end.fromordinal(parsed_end.toordinal() + 1)
            clauses.append("played_at < ?")
            params.append(datetime.combine(
                day_after_end,
                datetime.min.time(),
                timezone.utc,
            ).isoformat(timespec="seconds"))
    if days and _integer(days) and _integer(days) > 0:
        cutoff = datetime.fromtimestamp(
            datetime.now(timezone.utc).timestamp() - int(days) * 86400,
            timezone.utc,
        ).isoformat(timespec="seconds")
        clauses.append("played_at >= ?")
        params.append(cutoff)
    return clauses, params


def list_history_games(
    account_key=None,
    limit=_DEFAULT_PAGE_SIZE,
    offset=0,
    mode=None,
    result=None,
    days=None,
    db_path=None,
    start_date=None,
    end_date=None,
    segment_id=None,
    champion_id=None,
    player_keys=None,
    mode_group=None,
):
    initialize_history_database(db_path)
    try:
        parsed_limit = int(limit) if isinstance(limit, str) else _integer(limit)
    except ValueError:
        parsed_limit = None
    try:
        parsed_offset = int(offset) if isinstance(offset, str) else _integer(offset)
    except ValueError:
        parsed_offset = None
    limit = min(_MAX_PAGE_SIZE, max(1, parsed_limit or _DEFAULT_PAGE_SIZE))
    offset = max(0, parsed_offset or 0)
    clauses, params = _history_filters(
        account_key,
        mode,
        result,
        days,
        start_date,
        end_date,
        segment_id,
        db_path,
        champion_id,
        mode_group,
    )
    if isinstance(player_keys, str):
        player_keys = [player_keys]
    player_keys = list(player_keys or [])
    if len(player_keys) > 4:
        raise ValueError("Vous pouvez filtrer au maximum quatre joueurs supplémentaires.")
    player_keys = [str(key).strip() for key in player_keys]
    if any(not key for key in player_keys):
        raise ValueError("L’identifiant d’un joueur sélectionné est invalide.")
    if player_keys:
        if not account_key:
            raise ValueError("Un compte doit être sélectionné pour filtrer par joueurs.")
        groups_by_key = {
            group["player_key"]: group
            for group in _history_player_groups(account_key, db_path=db_path)
        }
        for player_key in dict.fromkeys(player_keys):
            group = groups_by_key.get(player_key)
            if group is None:
                raise ValueError("Un joueur sélectionné n’existe plus dans cet historique.")
            identity_cases = []
            identity_params = []
            for field in ("puuid", "summoner_id", "riot_id", "summoner_name"):
                value = group[field]
                comparison = f"hp.{field} = ?"
                if field in ("riot_id", "summoner_name"):
                    comparison = f"LOWER(hp.{field}) = ?"
                    value = value.casefold() if value else None
                identity_cases.append(
                    f"WHEN hp.{field} IS NOT NULL AND ? IS NOT NULL THEN {comparison}"
                )
                identity_params.extend((group[field], value))
            clauses.append(
                "EXISTS (SELECT 1 FROM history_players hp "
                "WHERE hp.match_id = history_matches.id AND CASE "
                + " ".join(identity_cases)
                + " ELSE 0 END = 1)"
            )
            params.extend(identity_params)
    where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    with _database(db_path) as connection:
        aggregate = connection.execute(
            "SELECT COUNT(*) AS games, "
            "SUM(CASE WHEN result = 'WIN' THEN 1 ELSE 0 END) AS wins, "
            "SUM(CASE WHEN result = 'LOSS' THEN 1 ELSE 0 END) AS losses "
            f"FROM history_matches{where}",
            params,
        ).fetchone()
        total = aggregate["games"]
        wins = aggregate["wins"] or 0
        losses = aggregate["losses"] or 0
        result_games = wins + losses
        record = {
            "games": total,
            "wins": wins,
            "losses": losses,
            "winRate": round(wins * 100 / result_games, 1) if result_games else None,
        }
        rows = connection.execute(
            f"SELECT * FROM history_matches{where} ORDER BY played_at DESC, id DESC LIMIT ? OFFSET ?",
            params + [limit, offset],
        ).fetchall()
        games = []
        for row in rows:
            game = _match_from_row(row)
            player_rows = connection.execute(
                "SELECT * FROM history_players WHERE match_id = ? ORDER BY player_index",
                (game["id"],),
            ).fetchall()
            game["players"] = [_player_from_row(player) for player in player_rows]
            _add_game_rank_summaries(game)
            games.append(game)
    return {
        "games": games,
        "total": total,
        "limit": limit,
        "offset": offset,
        "record": record,
    }


def repair_history_game(history_id, account_key, db_path=None):
    history_id = _integer(history_id)
    account_key = _identity_value(account_key)
    if history_id is None or history_id < 1:
        raise ValueError("L’identifiant de la partie à recalculer est invalide.")
    if account_key is None:
        raise ValueError("Le compte de l’historique doit être précisé.")

    initialize_history_database(db_path)
    with _database(db_path) as connection:
        existing = connection.execute(
            """
            SELECT * FROM history_matches
            WHERE id = ? AND account_key = ?
            """,
            (history_id, account_key),
        ).fetchone()
        if existing is None:
            raise LookupError("Cette partie n’existe pas dans l’historique du compte.")
        raw_stats = _read_json_value(existing["match_json"], None)
        if not isinstance(raw_stats, dict):
            raise ValueError("La copie locale de cette partie est invalide.")
        source_keys = set(str(existing["source_key"]).split("+"))
        source_snapshots = raw_stats.get("importedSources")
        source_snapshots = source_snapshots if isinstance(source_snapshots, dict) else {}
        history_snapshot = source_snapshots.get("lcu_history")
        if not (
            isinstance(history_snapshot, dict)
            and isinstance(history_snapshot.get("participants"), list)
            and isinstance(history_snapshot.get("participantIdentities"), list)
        ):
            history_snapshot = raw_stats

        if "lcu" in source_keys:
            repair_source = "lcu"
            end_game_snapshot = source_snapshots.get("lcu")
            if not isinstance(end_game_snapshot, dict):
                end_game_snapshot = raw_stats
            rank_before = _read_json_value(existing["pre_rank_json"], None)
            rank_after = _read_json_value(existing["post_rank_json"], None)
            match = normalize_end_game_stats(
                end_game_snapshot,
                captured_at=existing["captured_at"],
                rank_before=rank_before,
                rank_after=rank_after,
                fallback_account_key=existing["account_key"],
                fallback_account_riot_id=existing["account_name"],
            )
        elif (
            "lcu_history" in source_keys
            and isinstance(history_snapshot.get("participants"), list)
            and isinstance(history_snapshot.get("participantIdentities"), list)
        ):
            repair_source = "lcu_history"
            match = normalize_lcu_history_match(
                history_snapshot,
                {
                    "summonerId": existing["account_key"],
                    "displayName": existing["account_name"],
                },
                captured_at=existing["captured_at"],
            )
        else:
            raise ValueError(
                "Aucune copie locale du client exploitable n’est disponible pour cette partie."
            )
        if match["game_id"] != existing["game_id"]:
            raise ValueError("La copie locale ne correspond pas à cette partie.")

        player_rows = connection.execute(
            """
            SELECT * FROM history_players
            WHERE match_id = ?
            ORDER BY player_index
            """,
            (history_id,),
        ).fetchall()
        available_rows = list(player_rows)
        matched_players = []
        for player in match["players"]:
            candidates = [
                existing_player
                for existing_player in available_rows
                if _match_player_identity_matches(existing_player, player)
            ]
            if len(candidates) == 1:
                existing_player = candidates[0]
                matched_players.append((existing_player, player))
                available_rows.remove(existing_player)

        if match["lp_delta"] is None:
            match["lp_delta"] = existing["lp_delta"]
        if match["mastery_points_gained"] is None:
            match["mastery_points_gained"] = existing["mastery_points_gained"]
        if match["account_xp_gained"] is None:
            local_player_rows = [
                existing_player
                for existing_player, player in matched_players
                if player.get("is_local")
            ]
            if not local_player_rows:
                for existing_player in player_rows:
                    player_raw = _read_json_value(existing_player["player_json"], {})
                    if isinstance(player_raw, dict) and player_raw.get("is_local") is True:
                        local_player_rows.append(existing_player)
            for existing_player in local_player_rows:
                player_raw = _read_json_value(existing_player["player_json"], {})
                if not isinstance(player_raw, dict):
                    continue
                imported_sources = player_raw.get("importedSources")
                end_game_player = (
                    imported_sources.get("lcu")
                    if isinstance(imported_sources, dict)
                    else None
                )
                if isinstance(end_game_player, dict):
                    observed_xp = _integer(end_game_player.get("experienceEarned"))
                    if observed_xp is not None:
                        match["account_xp_gained"] = observed_xp
                if match["account_xp_gained"] is not None:
                    break
            if match["account_xp_gained"] is None:
                match["account_xp_gained"] = existing["account_xp_gained"]

        connection.execute(
            """
            UPDATE history_matches SET
                account_name = ?, played_at = ?, game_length_seconds = ?,
                mode_key = ?, mode_label = ?, game_mode = ?, game_type = ?,
                queue_type = ?, queue_id = ?, is_ranked = ?, result = ?,
                local_team_id = ?, local_champion_id = ?, local_champion_name = ?,
                local_role = ?, local_kills = ?, local_deaths = ?, local_assists = ?,
                local_total_damage = ?, local_damage_per_minute = ?,
                local_gold_earned = ?, local_gold_per_minute = ?, local_cs = ?,
                lp_delta = ?, mastery_points_gained = ?, account_xp_gained = ?
            WHERE id = ? AND account_key = ?
            """,
            (
                match["account_name"],
                match["played_at"],
                match["game_length_seconds"],
                match["mode_key"],
                match["mode_label"],
                match["game_mode"],
                match["game_type"],
                match["queue_type"],
                match["queue_id"],
                int(match["is_ranked"]),
                match["result"],
                match["local_team_id"],
                match["local_champion_id"],
                match["local_champion_name"],
                match["local_role"],
                match["local_kills"],
                match["local_deaths"],
                match["local_assists"],
                match["local_total_damage"],
                match["local_damage_per_minute"],
                match["local_gold_earned"],
                match["local_gold_per_minute"],
                match["local_cs"],
                match["lp_delta"],
                match["mastery_points_gained"],
                match["account_xp_gained"],
                history_id,
                account_key,
            ),
        )

        _merge_imported_players(
            connection,
            history_id,
            match["players"],
            repair_source,
            prefer_incoming=True,
        )
    return {
        "repaired": True,
        "game_id": match["game_id"],
        "mastery_points_available": match["mastery_points_gained"] is not None,
        "account_xp_available": match["account_xp_gained"] is not None,
    }


def get_history_stats(
    account_key=None,
    days=None,
    mode=None,
    db_path=None,
    start_date=None,
    end_date=None,
    segment_id=None,
):
    initialize_history_database(db_path)
    clauses, params = _history_filters(
        account_key,
        mode,
        days=days,
        start_date=start_date,
        end_date=end_date,
        segment_id=segment_id,
        db_path=db_path,
    )
    where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    with _database(db_path) as connection:
        matches = connection.execute(
            f"""
            SELECT result, mode_key, mode_label, local_champion_id, local_champion_name,
                   game_length_seconds, local_kills, local_deaths, local_assists,
                   local_total_damage, local_damage_per_minute, local_gold_earned,
                   local_gold_per_minute, local_cs, lp_delta, mastery_points_gained
            FROM history_matches{where}
            """,
            params,
        ).fetchall()

    games_count = len(matches)
    wins = sum(row["result"] == "WIN" for row in matches)
    losses = sum(row["result"] == "LOSS" for row in matches)
    champion_counts = {}
    mode_counts = {}
    known_damages = []
    known_dpm = []
    known_gold_per_minute = []
    known_cs_per_minute = []
    known_kda = []
    total_cs = 0
    total_duration = 0
    total_lp = 0
    lp_games = 0
    total_mastery_points = 0
    mastery_games = 0
    for row in matches:
        champion_id = row["local_champion_id"]
        champion_name = _text(row["local_champion_name"])
        if champion_id is not None or champion_name:
            champion_key = (
                ("id", champion_id)
                if champion_id is not None
                else ("name", champion_name.casefold())
            )
            champion = champion_counts.setdefault(
                champion_key,
                {
                    "championId": champion_id,
                    "championName": champion_name,
                    "games": 0,
                    "wins": 0,
                    "losses": 0,
                },
            )
            champion["games"] += 1
            champion["wins"] += row["result"] == "WIN"
            champion["losses"] += row["result"] == "LOSS"
        mode_key, mode_label = _canonicalize_mode(
            row["mode_key"],
            row["mode_label"] or row["mode_key"],
        )
        mode_counts[mode_key] = {
            "mode": mode_label,
            "games": mode_counts.get(mode_key, {}).get("games", 0) + 1,
        }
        duration = row["game_length_seconds"]
        if row["local_cs"] is not None:
            total_cs += row["local_cs"]
        if duration and duration > 0:
            total_duration += duration
            if row["local_cs"] is not None:
                known_cs_per_minute.append(row["local_cs"] * 60 / duration)
        if row["local_total_damage"] is not None:
            known_damages.append(row["local_total_damage"])
        if row["local_damage_per_minute"] is not None:
            known_dpm.append(row["local_damage_per_minute"])
        if row["local_gold_per_minute"] is not None:
            known_gold_per_minute.append(row["local_gold_per_minute"])
        if row["lp_delta"] is not None:
            total_lp += row["lp_delta"]
            lp_games += 1
        if row["mastery_points_gained"] is not None:
            total_mastery_points += row["mastery_points_gained"]
            mastery_games += 1
        if all(row[field] is not None for field in ("local_kills", "local_deaths", "local_assists")):
            known_kda.append(
                (row["local_kills"] + row["local_assists"])
                / max(1, row["local_deaths"])
            )

    top_champions = []
    for champion in champion_counts.values():
        champion["winRate"] = (
            round(champion["wins"] * 100 / champion["games"], 1)
            if champion["games"]
            else None
        )
        top_champions.append(champion)
    return {
        "games": games_count,
        "wins": wins,
        "losses": losses,
        "winRate": round(wins * 100 / games_count, 1) if games_count else None,
        "topChampions": sorted(
            top_champions,
            key=lambda item: (
                -item["games"],
                item["championId"] or 0,
                (item["championName"] or "").casefold(),
            ),
        )[:5],
        "modes": sorted(mode_counts.values(), key=lambda item: (-item["games"], item["mode"])),
        "totalHours": round(total_duration / 3600, 1),
        "totalCs": total_cs,
        "averageDamage": round(sum(known_damages) / len(known_damages)) if known_damages else None,
        "averageDpm": round(sum(known_dpm) / len(known_dpm)) if known_dpm else None,
        "averageGoldPerMinute": round(sum(known_gold_per_minute) / len(known_gold_per_minute)) if known_gold_per_minute else None,
        "averageCsPerMinute": round(sum(known_cs_per_minute) / len(known_cs_per_minute), 1) if known_cs_per_minute else None,
        "averageKda": round(
            sum(known_kda) / len(known_kda),
            2,
        ) if known_kda else None,
        "lpNet": total_lp,
        "lpGames": lp_games,
        "masteryPoints": total_mastery_points,
        "masteryGames": mastery_games,
        "rankedSegments": get_history_ranked_segments(account_key, db_path=db_path),
    }


def get_history_champion_stats(
    account_key=None,
    mode=None,
    days=None,
    db_path=None,
    start_date=None,
    end_date=None,
    segment_id=None,
):
    initialize_history_database(db_path)
    clauses, params = _history_filters(
        account_key,
        mode=mode,
        days=days,
        start_date=start_date,
        end_date=end_date,
        segment_id=segment_id,
        db_path=db_path,
    )
    where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    with _database(db_path) as connection:
        rows = connection.execute(
            f"""
            SELECT result, local_champion_id, local_champion_name
            FROM history_matches{where}
            """,
            params,
        ).fetchall()

    champions = {}
    for row in rows:
        champion_id = row["local_champion_id"]
        champion_name = _text(row["local_champion_name"])
        if champion_id is None and champion_name is None:
            continue
        key = ("id", champion_id) if champion_id is not None else ("name", champion_name.casefold())
        champion = champions.setdefault(
            key,
            {
                "championId": champion_id,
                "championName": champion_name,
                "games": 0,
                "wins": 0,
                "losses": 0,
            },
        )
        champion["games"] += 1
        champion["wins"] += row["result"] == "WIN"
        champion["losses"] += row["result"] == "LOSS"

    results = []
    for champion in champions.values():
        champion["winRate"] = (
            round(champion["wins"] * 100 / champion["games"], 1)
            if champion["games"]
            else None
        )
        results.append(champion)
    results.sort(
        key=lambda item: (
            -item["games"],
            item["championId"] or 0,
            (item["championName"] or "").casefold(),
        )
    )
    return {"games": len(rows), "champions": results}


def get_history_augment_stats(
    account_key=None,
    days=None,
    db_path=None,
    start_date=None,
    end_date=None,
    segment_id=None,
):
    initialize_history_database(db_path)
    clauses, params = _history_filters(
        account_key,
        mode="aram_chaos",
        days=days,
        start_date=start_date,
        end_date=end_date,
        segment_id=segment_id,
        db_path=db_path,
    )
    where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    with _database(db_path) as connection:
        match_count = connection.execute(
            f"SELECT COUNT(*) AS games FROM history_matches{where}",
            params,
        ).fetchone()["games"]
        player_rows = connection.execute(
            f"""
            SELECT m.id AS match_id, m.result, m.local_champion_id,
                   m.local_champion_name, p.champion_id, p.champion_name,
                   p.stats_json, p.player_json
            FROM history_matches AS m
            JOIN history_players AS p ON p.match_id = m.id
            {where}
            ORDER BY m.id, p.player_index
            """,
            params,
        ).fetchall()

    augments = {}
    augment_keys = {f"playeraugment{index}" for index in range(1, 7)}
    for row in player_rows:
        player = _read_json_value(row["player_json"], {})
        if not isinstance(player, dict) or player.get("is_local") is not True:
            continue
        stats = _read_json_value(row["stats_json"], {})
        if not isinstance(stats, dict):
            continue
        augment_ids = set()
        for key, value in stats.items():
            if not isinstance(key, str) or key.casefold() not in augment_keys:
                continue
            augment_id = _integer(value)
            if augment_id is not None and augment_id > 0:
                augment_ids.add(augment_id)
        result = row["result"]
        champion_id = row["local_champion_id"]
        champion_name = _text(row["local_champion_name"])
        if champion_id is None and champion_name is None:
            champion_id = row["champion_id"]
            champion_name = _text(row["champion_name"])
        for augment_id in augment_ids:
            augment = augments.setdefault(
                augment_id,
                {
                    "augmentId": augment_id,
                    "games": 0,
                    "wins": 0,
                    "losses": 0,
                    "champions": {},
                },
            )
            augment["games"] += 1
            augment["wins"] += result == "WIN"
            augment["losses"] += result == "LOSS"
            if champion_id is None and champion_name is None:
                continue
            champion_key = (
                ("id", champion_id)
                if champion_id is not None
                else ("name", champion_name.casefold())
            )
            champion = augment["champions"].setdefault(
                champion_key,
                {
                    "championId": champion_id,
                    "championName": champion_name,
                    "games": 0,
                    "wins": 0,
                    "losses": 0,
                },
            )
            champion["games"] += 1
            champion["wins"] += result == "WIN"
            champion["losses"] += result == "LOSS"

    results = []
    for augment in augments.values():
        augment["winRate"] = (
            round(augment["wins"] * 100 / augment["games"], 1)
            if augment["games"]
            else None
        )
        champions = list(augment["champions"].values())
        for champion in champions:
            champion["winRate"] = (
                round(champion["wins"] * 100 / champion["games"], 1)
                if champion["games"]
                else None
            )
        champions.sort(
            key=lambda item: (
                -item["games"],
                item["championId"] or 0,
                (item["championName"] or "").casefold(),
            )
        )
        augment["champions"] = champions
        results.append(augment)
    results.sort(key=lambda item: (-item["games"], item["augmentId"]))
    return {"games": match_count, "augments": results}


def get_history_account_record(account_key=None, db_path=None):
    empty_record = {
        "available": False,
        "games": 0,
        "wins": 0,
        "losses": 0,
        "winRate": None,
        "modes": [],
        "rankedSegments": [],
    }
    if account_key is None or not str(account_key).strip():
        return empty_record

    initialize_history_database(db_path)
    with _database(db_path) as connection:
        rows = connection.execute(
            """
            SELECT mode_key, mode_label, wins, losses
            FROM history_mode_records
            WHERE account_key = ?
            """,
            (str(account_key),),
        ).fetchall()

    modes_by_key = {}
    for row in rows:
        mode_key, mode_label = _canonicalize_mode(
            row["mode_key"],
            row["mode_label"] or row["mode_key"],
        )
        mode = modes_by_key.setdefault(
            mode_key,
            {"mode": mode_label, "wins": 0, "losses": 0},
        )
        mode["wins"] += row["wins"]
        mode["losses"] += row["losses"]

    modes = []
    for mode in modes_by_key.values():
        games = mode["wins"] + mode["losses"]
        modes.append({
            **mode,
            "games": games,
            "winRate": round(mode["wins"] * 100 / games, 1) if games else None,
        })
    modes.sort(key=lambda mode: (-mode["games"], mode["mode"]))

    wins = sum(mode["wins"] for mode in modes)
    losses = sum(mode["losses"] for mode in modes)
    games = wins + losses
    return {
        "available": bool(modes),
        "games": games,
        "wins": wins,
        "losses": losses,
        "winRate": round(wins * 100 / games, 1) if games else None,
        "modes": modes,
        "rankedSegments": get_history_ranked_segments(account_key, db_path=db_path),
    }


def _set_collector_status(state, message, error=None, saved_at=None):
    with _COLLECTOR_LOCK:
        _COLLECTOR_STATUS.update({
            "state": state,
            "message": message,
            "lastError": error,
        })
        if saved_at is not None:
            _COLLECTOR_STATUS["lastSavedAt"] = saved_at


def get_collector_status():
    with _COLLECTOR_LOCK:
        return dict(_COLLECTOR_STATUS)


def _ranked_snapshot():
    from mastery_service import get_ranked_stats

    payload, status = get_ranked_stats()
    if status != 200 or not isinstance(payload, dict) or payload.get("available") is not True:
        return None
    return payload.get("ranked")


def _end_game_snapshot():
    from mastery_service import get_end_game_stats

    payload, status = get_end_game_stats()
    if status != 200 or not isinstance(payload, dict) or payload.get("available") is not True:
        return None
    return payload.get("stats")


def _end_game_local_player(stats):
    rows = _team_player_rows(stats.get("teams"))
    _, _, local_player = _find_local_player(stats, rows)
    if local_player is None and isinstance(stats.get("localPlayer"), dict):
        local_player = stats["localPlayer"]
    return local_player


def _end_game_player_has_riot_id(player):
    riot_id = _text(player.get("riotId") or player.get("riotID"))
    if riot_id and "#" in riot_id:
        return True
    game_name = _text(player.get("gameName"))
    tag_line = _text(player.get("tagLine"))
    if game_name and tag_line:
        return True
    summoner_name = _text(player.get("summonerName"))
    return bool(summoner_name and "#" in summoner_name)


def _connected_account_identity(required=False):
    from mastery_service import get_lcu_current_summoner

    payload, status = get_lcu_current_summoner()
    if status != 200 or not isinstance(payload, dict):
        if required:
            raise ValueError("Impossible de récupérer le compte connecté depuis la LCU.")
        return None
    account = payload.get("account")
    account_key = (
        _identity_value(account.get("summonerId"))
        if isinstance(account, dict)
        else None
    )
    if account_key is None:
        if required:
            raise ValueError("Le compte connecté LCU ne fournit pas d’identifiant stable.")
        return None
    riot_id = _text(account.get("riotId") or account.get("riotID"))
    game_name = _text(account.get("gameName"))
    tag_line = _text(account.get("tagLine"))
    if riot_id is None and game_name and tag_line:
        riot_id = f"{game_name}#{tag_line}"
    return {
        "account_key": account_key,
        "puuid": _identity_value(account.get("puuid")),
        "riot_id": riot_id if riot_id and "#" in riot_id else None,
    }


def _mastery_update():
    from mastery_service import get_post_game_mastery_update

    payload, status = get_post_game_mastery_update()
    return payload if status == 200 and isinstance(payload, dict) else None


def _schedule_match_rank_capture(stats, fallback_account_key=None):
    account_key = _end_game_account_key(stats) or _identity_value(fallback_account_key)
    game_id = _identity_value(stats.get("gameId"))
    if account_key is None or game_id is None:
        return
    try:
        from riot_rank_service import RiotRankError, start_match_rank_capture

        start_match_rank_capture(account_key, game_id)
    except RiotRankError as error:
        _set_collector_status(
            "saved",
            f"Partie enregistrée; récupération du rang impossible : {error}",
            error=str(error),
        )


def _collector_loop():
    from mastery_service import get_gameflow_phase

    was_in_game = False
    rank_before = None
    pending_since = None
    pending_attempts = 0
    pending_stats = None
    pending_captured_at = None
    _set_collector_status("waiting", "En attente d’une partie LoL.")

    while not _COLLECTOR_STOP.is_set():
        phase_payload, status = get_gameflow_phase()
        if status != 200 or not isinstance(phase_payload, dict):
            error = phase_payload.get("error", "État de partie indisponible.") if isinstance(phase_payload, dict) else "État de partie indisponible."
            _set_collector_status("unavailable", error, error=error)
            _COLLECTOR_STOP.wait(_COLLECTOR_INTERVAL)
            continue

        phase = phase_payload.get("phase")
        if phase == "InProgress":
            if not was_in_game:
                rank_before = _ranked_snapshot()
                pending_stats = None
                pending_attempts = 0
                pending_since = None
                pending_captured_at = None
                _set_collector_status("in_game", "Partie détectée; l’historique sera enregistré à la fin.")
            was_in_game = True
        elif was_in_game:
            was_in_game = False
            pending_since = time.monotonic()
            pending_attempts = 0
            pending_stats = None
            pending_captured_at = _now_iso()
            _set_collector_status("reading", "Partie terminée; lecture des statistiques de fin…")

        if pending_since is not None:
            pending_attempts += 1
            if pending_stats is None:
                pending_stats = _end_game_snapshot()
            if isinstance(pending_stats, dict):
                queue_type = _text(pending_stats.get("queueType"))
                ranked = bool(pending_stats.get("ranked") is True or (queue_type or "").upper().startswith("RANKED"))
                rank_after = _ranked_snapshot() if ranked else None
                before_entry = _rank_entry(rank_before, queue_type)
                after_entry = _rank_entry(rank_after, queue_type)
                rank_changed = (
                    before_entry != after_entry
                    if ranked and before_entry is not None and after_entry is not None
                    else False
                )
                timed_out = time.monotonic() - pending_since >= _END_GAME_MAX_ATTEMPTS * _COLLECTOR_INTERVAL
                if not ranked or before_entry is None or rank_changed or timed_out:
                    mastery_update = _mastery_update()
                    try:
                        needs_account_key = _end_game_account_key(pending_stats) is None
                        local_player = _end_game_local_player(pending_stats)
                        needs_account_identity = (
                            isinstance(local_player, dict)
                            and not _end_game_player_has_riot_id(local_player)
                        )
                        connected_account = (
                            _connected_account_identity(required=needs_account_key)
                            if needs_account_key or needs_account_identity
                            else None
                        )
                        fallback_account_key = (
                            connected_account["account_key"]
                            if connected_account is not None
                            else None
                        )
                        fallback_account_puuid = (
                            connected_account["puuid"]
                            if connected_account is not None
                            else None
                        )
                        fallback_account_riot_id = (
                            connected_account["riot_id"]
                            if connected_account is not None
                            else None
                        )
                        saved = save_end_game_stats(
                            pending_stats,
                            captured_at=pending_captured_at,
                            rank_before=rank_before,
                            rank_after=rank_after,
                            mastery_update=mastery_update,
                            fallback_account_key=fallback_account_key,
                            fallback_account_puuid=fallback_account_puuid,
                            fallback_account_riot_id=fallback_account_riot_id,
                        )
                    except (OSError, sqlite3.Error, ValueError, TypeError) as error:
                        message = f"Impossible d’enregistrer la partie : {error}"
                        _set_collector_status("error", message, error=message)
                    else:
                        saved_at = _now_iso()
                        if saved:
                            _set_collector_status("saved", "Partie ajoutée à l’historique.", saved_at=saved_at)
                        else:
                            _set_collector_status(
                                "saved",
                                "Cette partie est déjà présente dans l’historique.",
                                saved_at=saved_at,
                            )
                        _schedule_match_rank_capture(
                            pending_stats,
                            fallback_account_key=fallback_account_key,
                        )
                    pending_since = None
                    pending_stats = None
                    rank_before = None
                    pending_captured_at = None
            elif pending_attempts >= _END_GAME_MAX_ATTEMPTS:
                _set_collector_status(
                    "error",
                    "Le client n’a pas rendu disponibles les statistiques de fin de partie; aucune entrée n’a été créée.",
                    error="Statistiques de fin de partie indisponibles.",
                )
                pending_since = None
                rank_before = None
                pending_captured_at = None

        _COLLECTOR_STOP.wait(_COLLECTOR_INTERVAL)


def start_history_collector():
    global _COLLECTOR_THREAD
    with _COLLECTOR_LOCK:
        if _COLLECTOR_THREAD and _COLLECTOR_THREAD.is_alive():
            return
        _COLLECTOR_STOP.clear()
        initialize_history_database()
        _COLLECTOR_THREAD = threading.Thread(
            target=_collector_loop,
            name="LoLMonitorMatchHistory",
            daemon=True,
        )
        _COLLECTOR_THREAD.start()
