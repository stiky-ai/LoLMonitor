import json
import math
import os
import re
import tempfile
from functools import lru_cache

import requests
from app_data import get_preference_file
from mastery_service import get_lcu_challenges


CHALLENGE_PREFS_FILE = get_preference_file("challenge_prefs.json")
CHALLENGE_PREFS_VERSION = 1
CHALLENGE_CATEGORY_NAMES = {
    "COLLECTION": "Collection",
    "EXPERTISE": "Expertise",
    "IMAGINATION": "Imagination",
    "LEGACY": "Héritage",
    "TEAMWORK": "Travail d’équipe",
    "VETERANCY": "Vétéran",
}
CHALLENGE_CATEGORY_ICON_NAMES = {
    "COLLECTION": "collection",
    "EXPERTISE": "expertise",
    "IMAGINATION": "innovation",
    "LEGACY": "legacy",
    "TEAMWORK": "teamwork",
    "VETERANCY": "veterancy",
}
CHALLENGE_CATALOG_URL = (
    "https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/"
    "global/fr_fr/v1/challenges.json"
)
CHALLENGE_ASSET_BASE_URL = (
    "https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/"
    "global/default/assets/challenges/config"
)
CHALLENGE_CATEGORY_ASSET_BASE_URL = (
    "https://raw.communitydragon.org/latest/plugins/rcp-fe-lol-static-assets/"
    "global/default/images/challenges-shared/categories"
)
CHALLENGE_LEVEL_ORDER = (
    "NONE",
    "IRON",
    "BRONZE",
    "SILVER",
    "GOLD",
    "PLATINUM",
    "DIAMOND",
    "MASTER",
    "GRANDMASTER",
    "CHALLENGER",
)
CHALLENGE_TOTAL_CONFIG_ID = 0
CHALLENGE_CATEGORY_CONFIG_NAMES = {
    "COLLECTION": "COLLECTION",
    "EXPERTISE": "EXPERTISE",
    "IMAGINATION": "IMAGINATION",
    "TEAMWORK": "TRAVAIL D'ÉQUIPE",
    "VETERANCY": "VÉTÉRANCE",
}


@lru_cache(maxsize=1)
def load_game_challenge_catalog():
    response = requests.get(CHALLENGE_CATALOG_URL, timeout=15)
    response.raise_for_status()
    payload = response.json()
    catalog = payload.get("challenges") if isinstance(payload, dict) else None
    if not isinstance(catalog, dict):
        raise ValueError("Le catalogue des défis ne contient pas de liste valide.")
    return catalog


def _catalog_entry(catalog, challenge_id):
    entry = catalog.get(str(challenge_id))
    if entry is None:
        entry = catalog.get(challenge_id)
    return entry if isinstance(entry, dict) else None


def _is_truthy_flag(value):
    return value is True or (
        isinstance(value, str) and value.casefold() in {"y", "true", "1"}
    )


def _parent_challenge_id(tags):
    parent = tags.get("parent") if isinstance(tags, dict) else None
    try:
        parent_id = int(parent)
    except (TypeError, ValueError):
        return None
    return parent_id if parent_id > 0 else None


def _subcategory_for_challenge(challenge_id, catalog):
    config = _catalog_entry(catalog, challenge_id)
    tags = config.get("tags") if config else None
    parent_id = _parent_challenge_id(tags)
    visited = set()
    while parent_id is not None and parent_id not in visited:
        visited.add(parent_id)
        parent = _catalog_entry(catalog, parent_id)
        if parent is None:
            return None
        parent_tags = parent.get("tags")
        if _is_truthy_flag(parent_tags.get("isCategory") if isinstance(parent_tags, dict) else None):
            return None
        if _is_truthy_flag(parent_tags.get("isCapstone") if isinstance(parent_tags, dict) else None):
            return parent_id, parent
        parent_id = _parent_challenge_id(parent_tags)
    return None


def _challenge_icon_url(config, level):
    icon_paths = config.get("levelToIconPath") if isinstance(config, dict) else None
    if not isinstance(icon_paths, dict):
        return None
    levels = [level]
    levels.extend(
        candidate
        for candidate in CHALLENGE_LEVEL_ORDER[1:]
        if candidate != level
    )
    for candidate in levels:
        icon_path = icon_paths.get(candidate)
        if not isinstance(icon_path, str):
            continue
        match = re.fullmatch(
            r"/lol-game-data/assets/ASSETS/Challenges/Config/([0-9]+)/Tokens/([A-Z]+)\.png",
            icon_path,
            flags=re.IGNORECASE,
        )
        if match:
            challenge_id, token_level = match.groups()
            return (
                f"{CHALLENGE_ASSET_BASE_URL}/{challenge_id}/tokens/"
                f"{token_level.lower()}.png"
            )
    return None


def _maximum_challenge_level(config):
    thresholds = config.get("thresholds") if isinstance(config, dict) else None
    if not isinstance(thresholds, dict):
        return None
    available_levels = set(thresholds)
    return next(
        (level for level in reversed(CHALLENGE_LEVEL_ORDER) if level in available_levels),
        None,
    )


def _progress_percent(challenge):
    next_threshold = challenge["nextThreshold"]
    if next_threshold is None:
        return None

    start = challenge["currentThreshold"]
    if challenge["isReverseDirection"]:
        if start is None or start <= next_threshold:
            return None
        ratio = (start - challenge["currentValue"]) / (start - next_threshold)
    else:
        if start is None:
            start = 0
        if next_threshold <= start:
            return None
        ratio = (challenge["currentValue"] - start) / (next_threshold - start)
    return round(min(100.0, max(0.0, ratio * 100)), 1)


def _category_threshold_config(category, catalog):
    expected_name = CHALLENGE_CATEGORY_CONFIG_NAMES.get(category)
    if expected_name is None:
        return None
    expected_name = expected_name.casefold()
    for identifier, config in catalog.items():
        if not isinstance(config, dict):
            continue
        tags = config.get("tags")
        if (
            _is_truthy_flag(tags.get("isCategory") if isinstance(tags, dict) else None)
            and str(identifier) != str(CHALLENGE_TOTAL_CONFIG_ID)
            and isinstance(config.get("name"), str)
            and config["name"].casefold() == expected_name
        ):
            return config
    raise ValueError(f"Seuils de rang introuvables pour la catégorie {category}.")


def _progression_at_points(points, config):
    thresholds = config.get("thresholds") if isinstance(config, dict) else None
    if not isinstance(thresholds, dict):
        raise ValueError("Les seuils du rang sont absents du catalogue.")

    levels = []
    for level in CHALLENGE_LEVEL_ORDER[1:]:
        threshold = thresholds.get(level)
        if threshold is None:
            continue
        if not isinstance(threshold, dict):
            raise ValueError(f"Le seuil du rang {level} est invalide.")
        value = _finite_number(
            threshold.get("value"),
            f"seuil du rang {level}",
            config.get("id", "catalogue"),
        )
        levels.append((level, value))
    if not levels:
        raise ValueError("Aucun seuil de rang exploitable dans le catalogue.")
    if any(current[1] > following[1] for current, following in zip(levels, levels[1:])):
        raise ValueError("Les seuils de rang ne sont pas dans l’ordre croissant.")

    current_index = max(
        (index for index, (_, value) in enumerate(levels) if points >= value),
        default=-1,
    )
    if current_index < 0:
        current_level = "NONE"
        current_threshold = None
        next_threshold = levels[0][1]
        progress = _progress_percent({
            "currentValue": points,
            "currentThreshold": current_threshold,
            "nextThreshold": next_threshold,
            "isReverseDirection": False,
        })
    elif current_index == len(levels) - 1:
        current_level, current_threshold = levels[current_index]
        next_threshold = current_threshold
        progress = 100.0
    else:
        current_level, current_threshold = levels[current_index]
        next_threshold = levels[current_index + 1][1]
        progress = _progress_percent({
            "currentValue": points,
            "currentThreshold": current_threshold,
            "nextThreshold": next_threshold,
            "isReverseDirection": False,
        })

    return {
        "currentLevel": current_level,
        "currentThreshold": current_threshold,
        "nextThreshold": next_threshold,
        "progressPercent": progress,
        "maxLevel": levels[-1][0],
        "isRanked": True,
    }


def build_challenge_progression(challenges, catalog):
    total_points = sum(
        challenge["pointsAwarded"]
        for challenge in challenges
        if challenge["category"] != "LEGACY"
    )
    total_config = _catalog_entry(catalog, CHALLENGE_TOTAL_CONFIG_ID)
    if total_config is None:
        raise ValueError("Les seuils du rang total sont absents du catalogue.")
    total = {
        "name": "Total",
        "pointsAwarded": total_points,
        **_progression_at_points(total_points, total_config),
    }

    category_totals = {}
    for challenge in challenges:
        category = challenge["category"]
        if category not in category_totals:
            category_totals[category] = {
                "category": category,
                "categoryName": challenge["categoryName"],
                "categoryIcon": challenge.get("categoryIcon"),
                "pointsAwarded": 0,
            }
        category_totals[category]["pointsAwarded"] += challenge["pointsAwarded"]

    categories = []
    for category in category_totals.values():
        config = _category_threshold_config(category["category"], catalog)
        if config is None:
            category.update({
                "currentLevel": None,
                "currentThreshold": None,
                "nextThreshold": None,
                "progressPercent": None,
                "maxLevel": None,
                "isRanked": False,
            })
        else:
            category.update(
                _progression_at_points(category["pointsAwarded"], config)
            )
        categories.append(category)
    return {"total": total, "categories": categories}


def add_challenge_catalog_metadata(challenges, catalog):
    current_levels = {
        challenge["id"]: challenge["currentLevel"]
        for challenge in challenges
    }
    for challenge in challenges:
        category_icon = CHALLENGE_CATEGORY_ICON_NAMES.get(challenge["category"])
        challenge["categoryIcon"] = (
            f"{CHALLENGE_CATEGORY_ASSET_BASE_URL}/{category_icon}.png"
            if category_icon
            else None
        )

        config = _catalog_entry(catalog, challenge["id"])
        challenge["icon"] = _challenge_icon_url(
            config,
            challenge["currentLevel"],
        ) if config else None
        maximum_level = _maximum_challenge_level(config) if config else None
        challenge["maxLevel"] = maximum_level
        challenge["isCompleted"] = bool(
            maximum_level and challenge["currentLevel"] == maximum_level
        )
        challenge["progressPercent"] = _progress_percent(challenge)

        subcategory = _subcategory_for_challenge(challenge["id"], catalog)
        if subcategory is None:
            challenge["subcategoryId"] = None
            challenge["subcategoryName"] = None
            challenge["subcategoryIcon"] = None
            continue
        subcategory_id, subcategory_config = subcategory
        subcategory_name = subcategory_config.get("name")
        if not isinstance(subcategory_name, str) or not subcategory_name:
            challenge["subcategoryId"] = None
            challenge["subcategoryName"] = None
            challenge["subcategoryIcon"] = None
            continue
        challenge["subcategoryId"] = subcategory_id
        challenge["subcategoryName"] = subcategory_name
        subcategory_level = current_levels.get(subcategory_id, "IRON")
        challenge["subcategoryIcon"] = _challenge_icon_url(
            subcategory_config,
            subcategory_level,
        )


def _positive_id(value, description):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"Identifiant invalide pour {description}.")
    return value


def _integer_id_list(value, field, challenge_id):
    if not isinstance(value, list):
        raise ValueError(f"La liste {field} du défi {challenge_id} est invalide.")
    normalized = []
    for identifier in value:
        normalized.append(_positive_id(identifier, f"{field} du défi {challenge_id}"))
    return list(dict.fromkeys(normalized))


def _finite_number(value, field, challenge_id, allow_none=False):
    if allow_none and value is None:
        return None
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
    ):
        raise ValueError(f"La valeur {field} du défi {challenge_id} est invalide.")
    return value


def normalize_challenges(payload):
    if not isinstance(payload, dict):
        raise ValueError("Le client n’a pas renvoyé un objet de défis.")

    challenges = []
    for challenge_key, challenge in payload.items():
        if not isinstance(challenge, dict):
            raise ValueError(f"Le défi {challenge_key} est invalide.")
        try:
            challenge_id = int(challenge_key)
        except (TypeError, ValueError):
            raise ValueError("Un identifiant de défi est invalide.") from None
        _positive_id(challenge_id, "défi")
        if challenge.get("id") != challenge_id:
            raise ValueError(f"L’identifiant du défi {challenge_id} ne correspond pas.")

        name = challenge.get("name")
        description = challenge.get("description")
        category = challenge.get("category")
        list_type = challenge.get("idListType")
        current_level = challenge.get("currentLevel")
        game_modes = challenge.get("gameModes")
        if not isinstance(name, str) or not isinstance(description, str):
            raise ValueError(f"Le nom ou la description du défi {challenge_id} est invalide.")
        if not isinstance(category, str) or not isinstance(list_type, str):
            raise ValueError(f"La catégorie ou le type de liste du défi {challenge_id} est invalide.")
        if not isinstance(current_level, str) or not isinstance(game_modes, list):
            raise ValueError(f"La progression du défi {challenge_id} est invalide.")
        if any(not isinstance(game_mode, str) for game_mode in game_modes):
            raise ValueError(f"Les modes de jeu du défi {challenge_id} sont invalides.")

        current_value = _finite_number(
            challenge.get("currentValue"),
            "progression",
            challenge_id,
        )
        points_awarded = _finite_number(
            challenge.get("pointsAwarded"),
            "points attribués",
            challenge_id,
        )
        if points_awarded < 0:
            raise ValueError(f"Les points attribués au défi {challenge_id} sont négatifs.")
        current_threshold = _finite_number(
            challenge.get("currentThreshold"),
            "seuil actuel",
            challenge_id,
            allow_none=True,
        )
        next_threshold = _finite_number(
            challenge.get("nextThreshold"),
            "prochain seuil",
            challenge_id,
            allow_none=True,
        )
        reverse_direction = challenge.get("isReverseDirection")
        if not isinstance(reverse_direction, bool):
            raise ValueError(f"Le sens de progression du défi {challenge_id} est invalide.")

        completed_ids = _integer_id_list(
            challenge.get("completedIds"),
            "completedIds",
            challenge_id,
        )
        available_ids = _integer_id_list(
            challenge.get("availableIds"),
            "availableIds",
            challenge_id,
        )
        challenges.append({
            "id": challenge_id,
            "name": name,
            "description": description,
            "category": category,
            "categoryName": CHALLENGE_CATEGORY_NAMES.get(
                category,
                category.replace("_", " ").title(),
            ),
            "idListType": list_type,
            "gameModes": list(dict.fromkeys(game_modes)),
            "currentLevel": current_level,
            "currentValue": current_value,
            "pointsAwarded": points_awarded,
            "currentThreshold": current_threshold,
            "nextThreshold": next_threshold,
            "isReverseDirection": reverse_direction,
            "completedIds": completed_ids,
            "availableIds": available_ids,
        })

    return challenges


def get_challenge_data(include_metadata=False):
    payload, status = get_lcu_challenges()
    if status != 200:
        return payload, status
    try:
        challenges = normalize_challenges(payload)
    except ValueError as error:
        return {"error": f"Données des défis invalides : {error}"}, 502
    if include_metadata:
        try:
            catalog = load_game_challenge_catalog()
        except (requests.RequestException, ValueError) as error:
            return {
                "error": f"Catalogue des icônes de défis indisponible : {error}"
            }, 502
        try:
            add_challenge_catalog_metadata(challenges, catalog)
            progression = build_challenge_progression(challenges, catalog)
        except ValueError as error:
            return {"error": f"Progression des défis indisponible : {error}"}, 502
        return {
            "challenges": challenges,
            "progression": progression,
        }, 200
    return {"challenges": challenges}, 200


def load_tracked_challenge_ids():
    if not os.path.exists(CHALLENGE_PREFS_FILE):
        return []

    try:
        with open(CHALLENGE_PREFS_FILE, "r", encoding="utf-8") as prefs_file:
            data = json.load(prefs_file)
    except json.JSONDecodeError as error:
        raise ValueError("Le fichier des défis suivis contient un JSON invalide.") from error

    version = data.get("version") if isinstance(data, dict) else None
    if (
        not isinstance(data, dict)
        or isinstance(version, bool)
        or not isinstance(version, int)
        or version != CHALLENGE_PREFS_VERSION
        or not isinstance(data.get("trackedChallengeIds"), list)
    ):
        raise ValueError("Le fichier des défis suivis a un format invalide.")
    tracked_ids = [
        _positive_id(identifier, "défi suivi")
        for identifier in data["trackedChallengeIds"]
    ]
    return sorted(set(tracked_ids))


def save_tracked_challenge_ids(tracked_ids):
    normalized_ids = sorted({
        _positive_id(identifier, "défi suivi")
        for identifier in tracked_ids
    })
    directory = os.path.dirname(os.path.abspath(CHALLENGE_PREFS_FILE))
    os.makedirs(directory, exist_ok=True)
    file_descriptor, temporary_path = tempfile.mkstemp(
        prefix=".challenge-prefs-",
        suffix=".tmp",
        dir=directory,
    )
    try:
        with os.fdopen(file_descriptor, "w", encoding="utf-8") as prefs_file:
            json.dump(
                {
                    "version": CHALLENGE_PREFS_VERSION,
                    "trackedChallengeIds": normalized_ids,
                },
                prefs_file,
                indent=2,
            )
        os.replace(temporary_path, CHALLENGE_PREFS_FILE)
    finally:
        if os.path.exists(temporary_path):
            os.remove(temporary_path)


def set_challenge_tracked(challenge_id, tracked):
    challenge_id = _positive_id(challenge_id, "défi")
    if not isinstance(tracked, bool):
        raise ValueError("L’état de suivi du défi est invalide.")

    tracked_ids = set(load_tracked_challenge_ids())
    if tracked:
        tracked_ids.add(challenge_id)
    else:
        tracked_ids.discard(challenge_id)
    save_tracked_challenge_ids(tracked_ids)
    return sorted(tracked_ids)


def get_tracked_challenges_for_mastery():
    try:
        tracked_ids = load_tracked_challenge_ids()
    except (OSError, ValueError) as error:
        return [], str(error)
    if not tracked_ids:
        return [], None

    payload, status = get_challenge_data()
    if status != 200:
        return [], payload.get("error", "Défis suivis indisponibles dans le client.")

    challenges_by_id = {
        challenge["id"]: challenge
        for challenge in payload["challenges"]
    }
    tracked_challenges = []
    for challenge_id in tracked_ids:
        challenge = challenges_by_id.get(challenge_id)
        if challenge is None:
            return [], f"Le défi suivi {challenge_id} n’est plus disponible dans le client."
        if challenge["idListType"] != "CHAMPION":
            return [], f"Le défi suivi {challenge['name']} ne fournit plus de liste de champions."
        tracked_challenges.append({
            "id": challenge_id,
            "name": challenge["name"],
            "completedChampionIds": challenge["completedIds"],
        })
    return tracked_challenges, None
