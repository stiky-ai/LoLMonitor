import argparse
import json
import re
import sys
from html import unescape
from pathlib import Path

import requests


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app_data import get_app_data_directory


OUTPUT_PATH = get_app_data_directory() / "augment_effects_fr.json"
METADATA_URL = "https://raw.communitydragon.org/latest/game/maps/modespecificdata/kiwi.bin.json"
STRINGTABLE_URL = (
    "https://raw.communitydragon.org/latest/game/fr_fr/data/menu/en_us/"
    "lol.stringtable.json"
)


def _read_json(path, url):
    if path:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    response = requests.get(
        url,
        headers={"User-Agent": "LoLMonitor augment descriptions importer"},
        timeout=(10, 180),
    )
    response.raise_for_status()
    return response.json()


def _clean_description(value):
    if not isinstance(value, str):
        return ""
    value = re.sub(r"<br\s*/?>", "\n", value, flags=re.IGNORECASE)
    value = re.sub(
        r"</(?:p|section|mainText)>",
        "\n",
        value,
        flags=re.IGNORECASE,
    )
    value = unescape(re.sub(r"<[^>]*>", "", value))
    value = re.sub(r"@[^@\r\n]+@", "[valeur]", value)
    value = re.sub(r"\{\{[^{}]+\}\}", "[nom]", value)
    lines = [" ".join(line.split()) for line in value.splitlines()]
    return "\n".join(line for line in lines if line)


def extract_augment_descriptions(metadata, stringtable):
    if not isinstance(metadata, dict):
        raise ValueError("Les métadonnées des augmentations sont invalides.")
    entries = stringtable.get("entries") if isinstance(stringtable, dict) else None
    if not isinstance(entries, dict):
        raise ValueError("La table française des effets est invalide.")

    entries_by_key = {
        key.casefold(): value
        for key, value in entries.items()
        if isinstance(key, str)
    }
    descriptions = {}
    for augment in metadata.values():
        if not isinstance(augment, dict) or augment.get("__type") != "AugmentData":
            continue
        augment_id = augment.get("AugmentPlatformId")
        description_key = augment.get("DescriptionTra") or augment.get("AugmentTooltipTra")
        if (
            isinstance(augment_id, bool)
            or not str(augment_id).isdigit()
            or not isinstance(description_key, str)
        ):
            continue
        description = _clean_description(entries_by_key.get(description_key.casefold()))
        if description:
            descriptions[str(int(augment_id))] = description
    return dict(sorted(descriptions.items(), key=lambda item: int(item[0])))


def download_augment_descriptions():
    metadata = _read_json(None, METADATA_URL)
    stringtable = _read_json(None, STRINGTABLE_URL)
    return extract_augment_descriptions(metadata, stringtable)


def write_augment_description_cache(descriptions, path=OUTPUT_PATH):
    if not isinstance(descriptions, dict) or not descriptions:
        raise ValueError("Aucune description d’augmentation à mettre en cache.")
    bundle = {
        "locale": "fr_FR",
        "source": {
            "metadata": METADATA_URL,
            "stringtable": STRINGTABLE_URL,
        },
        "effects": descriptions,
    }
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(bundle, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def main():
    parser = argparse.ArgumentParser(
        description="Génère le catalogue français local des effets d’augmentations."
    )
    parser.add_argument("--metadata-file", help="Fichier kiwi.bin.json déjà téléchargé.")
    parser.add_argument("--stringtable-file", help="Fichier lol.stringtable.json déjà téléchargé.")
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args()
    if bool(args.metadata_file) != bool(args.stringtable_file):
        parser.error("--metadata-file et --stringtable-file doivent être fournis ensemble.")

    if args.metadata_file:
        metadata = _read_json(args.metadata_file, METADATA_URL)
        stringtable = _read_json(args.stringtable_file, STRINGTABLE_URL)
        descriptions = extract_augment_descriptions(metadata, stringtable)
    else:
        descriptions = download_augment_descriptions()
    write_augment_description_cache(descriptions, args.output)
    print(f"{len(descriptions)} descriptions mises en cache dans {args.output}")


if __name__ == "__main__":
    main()
