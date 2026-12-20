import json
import os
import tempfile

from app_data import get_preference_file


CHAMPSELECT_PULL_PREFS_FILE = get_preference_file("champselect_pull_prefs.json")
CHAMPSELECT_ROLES = ("TOP", "MID", "JGL", "ADC", "SUPP")
ARAM_ROLE = "ARAM"
ALL_ROLE = "ALL"
PREFS_VERSION = 2


def load_pull_preferences():
    if not os.path.exists(CHAMPSELECT_PULL_PREFS_FILE):
        return {"version": PREFS_VERSION, "champions": {}}

    with open(CHAMPSELECT_PULL_PREFS_FILE, "r", encoding="utf-8") as prefs_file:
        data = json.load(prefs_file)
    if not isinstance(data, dict) or not isinstance(data.get("champions"), dict):
        raise ValueError("Le fichier ChampSelectPull doit contenir un objet champions.")
    version = data.get("version", 1)
    if not isinstance(version, int) or isinstance(version, bool) or version not in (1, PREFS_VERSION):
        raise ValueError("La version du fichier ChampSelectPull n’est pas prise en charge.")

    champions = {}
    for champion_id, roles in data["champions"].items():
        if not isinstance(champion_id, str) or not champion_id.isdigit() or int(champion_id) <= 0:
            raise ValueError("Un identifiant de champion est invalide dans ChampSelectPull.")
        normalized_roles = normalize_roles(roles)
        if version == 1 and ARAM_ROLE not in normalized_roles:
            normalized_roles.append(ARAM_ROLE)
        champions[champion_id] = normalized_roles
    return {"version": PREFS_VERSION, "champions": champions}


def save_pull_preferences(preferences):
    directory = os.path.dirname(os.path.abspath(CHAMPSELECT_PULL_PREFS_FILE))
    file_descriptor, temporary_path = tempfile.mkstemp(
        prefix=".champselect-pull-",
        suffix=".tmp",
        dir=directory,
    )
    try:
        with os.fdopen(file_descriptor, "w", encoding="utf-8") as prefs_file:
            saved_preferences = {
                "version": PREFS_VERSION,
                "champions": preferences["champions"],
            }
            json.dump(saved_preferences, prefs_file, indent=2, ensure_ascii=False)
        os.replace(temporary_path, CHAMPSELECT_PULL_PREFS_FILE)
    finally:
        if os.path.exists(temporary_path):
            os.remove(temporary_path)


def normalize_roles(roles):
    if not isinstance(roles, list) or not roles:
        raise ValueError("Sélectionne au moins un poste.")
    if any(not isinstance(role, str) for role in roles):
        raise ValueError("La liste des postes contient une valeur invalide.")
    unique_roles = list(dict.fromkeys(roles))
    allowed_roles = set(CHAMPSELECT_ROLES) | {ALL_ROLE, ARAM_ROLE}
    if any(role not in allowed_roles for role in unique_roles):
        raise ValueError("Les postes autorisés sont TOP, MID, JGL, ADC, SUPP, ARAM et ALL.")
    lane_roles = set(CHAMPSELECT_ROLES) & set(unique_roles)
    if ALL_ROLE in unique_roles and lane_roles:
        raise ValueError("ALL ne peut pas être associé à un poste de voie.")
    return unique_roles


def get_pull_favorite_ids():
    return {
        int(champion_id)
        for champion_id, roles in load_pull_preferences()["champions"].items()
        if ARAM_ROLE in roles
    }


def add_pull_favorite_flags(payload):
    try:
        favorite_ids = get_pull_favorite_ids()
    except (OSError, ValueError) as error:
        payload["pullFavoritesError"] = f"Favoris ChampSelectPull indisponibles : {error}"
        favorite_ids = set()

    for champion in payload.get("champions", []):
        champion["isPullFavorite"] = champion.get("championId") in favorite_ids
    return payload
