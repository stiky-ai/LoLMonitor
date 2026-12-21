import json
import os
import tempfile
import unittest
from unittest.mock import patch

import challenge_service


def _challenge(challenge_id=101301, list_type="CHAMPION", completed_ids=None):
    return {
        "id": challenge_id,
        "name": "S-ARAM",
        "description": "Obtenez une note S- avec différents champions en ARAM.",
        "category": "IMAGINATION",
        "idListType": list_type,
        "gameModes": ["ARAM", "ARAM"],
        "currentLevel": "GOLD",
        "currentValue": 2.0,
        "pointsAwarded": 40,
        "currentThreshold": 2.0,
        "nextThreshold": 7.0,
        "isReverseDirection": False,
        "completedIds": [1, 2] if completed_ids is None else completed_ids,
        "availableIds": [],
    }


class ChallengeDataTests(unittest.TestCase):
    def test_normalizes_challenge_categories_and_champion_completions(self):
        challenge = _challenge(completed_ids=[1, 2, 1])

        with patch.object(
            challenge_service,
            "get_lcu_challenges",
            return_value=({"101301": challenge}, 200),
        ):
            payload, status = challenge_service.get_challenge_data()

        self.assertEqual(status, 200)
        self.assertEqual(payload["challenges"][0]["categoryName"], "Imagination")
        self.assertEqual(payload["challenges"][0]["completedIds"], [1, 2])
        self.assertEqual(payload["challenges"][0]["gameModes"], ["ARAM"])
        self.assertEqual(payload["challenges"][0]["pointsAwarded"], 40)

    def test_game_catalog_adds_subcategory_icons_rank_completion_and_progress(self):
        challenge = _challenge()
        challenge["currentValue"] = 6
        normalized = challenge_service.normalize_challenges({"101301": challenge})
        catalog = {
            "1": {
                "name": "Imagination",
                "tags": {"isCategory": "true"},
            },
            "101000": {
                "name": "Expertise d’ARAM",
                "tags": {"isCapstone": "Y", "parent": "1"},
                "levelToIconPath": {
                    "IRON": "/lol-game-data/assets/ASSETS/Challenges/Config/101000/Tokens/IRON.png",
                },
                "thresholds": {"IRON": {"value": 0}, "GOLD": {"value": 2}},
            },
            "101301": {
                "name": "S-ARAM",
                "tags": {"parent": "101000"},
                "levelToIconPath": {
                    "GOLD": "/lol-game-data/assets/ASSETS/Challenges/Config/101301/Tokens/GOLD.png",
                },
                "thresholds": {"IRON": {"value": 0}, "GOLD": {"value": 2}},
            },
        }

        challenge_service.add_challenge_catalog_metadata(normalized, catalog)

        result = normalized[0]
        self.assertEqual(result["subcategoryId"], 101000)
        self.assertEqual(result["subcategoryName"], "Expertise d’ARAM")
        self.assertIn("/categories/innovation.png", result["categoryIcon"])
        self.assertIn("/101000/tokens/iron.png", result["subcategoryIcon"])
        self.assertIn("/101301/tokens/gold.png", result["icon"])
        self.assertTrue(result["isCompleted"])
        self.assertEqual(result["progressPercent"], 80.0)

    def test_challenge_data_can_include_game_catalog_metadata_without_network(self):
        challenge = _challenge()
        catalog = {
            "0": {
                "name": "CRISTAL",
                "thresholds": {
                    "IRON": {"value": 0},
                    "BRONZE": {"value": 100},
                    "CHALLENGER": {"value": 1000},
                },
            },
            "1": {
                "name": "IMAGINATION",
                "tags": {"isCategory": "true"},
                "thresholds": {
                    "IRON": {"value": 0},
                    "BRONZE": {"value": 30},
                    "MASTER": {"value": 700},
                },
            },
            "101301": {
                "name": "S-ARAM",
                "tags": {},
                "levelToIconPath": {},
                "thresholds": {"IRON": {"value": 0}, "GOLD": {"value": 7}},
            },
        }
        with patch.object(
            challenge_service,
            "get_lcu_challenges",
            return_value=({"101301": challenge}, 200),
        ), patch.object(
            challenge_service,
            "load_game_challenge_catalog",
            return_value=catalog,
        ):
            payload, status = challenge_service.get_challenge_data(include_metadata=True)

        self.assertEqual(status, 200)
        self.assertIn("progressPercent", payload["challenges"][0])
        self.assertEqual(payload["progression"]["total"]["pointsAwarded"], 40)
        self.assertEqual(payload["progression"]["categories"][0]["currentLevel"], "BRONZE")

    def test_builds_category_and_crystal_progress_from_awarded_points(self):
        challenge = _challenge()
        challenge["pointsAwarded"] = 60
        normalized = challenge_service.normalize_challenges({
            "101301": challenge,
            "201001": {
                **_challenge(201001, "NONE", []),
                "category": "LEGACY",
                "categoryName": "Héritage",
                "name": "Premier pas",
                "pointsAwarded": 25,
            },
        })
        challenge_service.add_challenge_catalog_metadata(normalized, {
            "101301": {
                "name": "S-ARAM",
                "tags": {},
                "levelToIconPath": {},
                "thresholds": {"IRON": {"value": 0}, "GOLD": {"value": 7}},
            },
            "201001": {
                "name": "Premier pas",
                "tags": {},
                "levelToIconPath": {},
                "thresholds": {"IRON": {"value": 1}, "GOLD": {"value": 15}},
            },
        })
        catalog = {
            "0": {
                "name": "CRISTAL",
                "thresholds": {
                    "IRON": {"value": 0},
                    "BRONZE": {"value": 50},
                    "SILVER": {"value": 100},
                },
            },
            "1": {
                "name": "IMAGINATION",
                "tags": {"isCategory": "true"},
                "thresholds": {
                    "IRON": {"value": 0},
                    "BRONZE": {"value": 30},
                    "SILVER": {"value": 80},
                },
            },
        }

        progression = challenge_service.build_challenge_progression(normalized, catalog)

        self.assertEqual(progression["total"]["pointsAwarded"], 60)
        self.assertEqual(progression["total"]["currentLevel"], "BRONZE")
        self.assertEqual(progression["total"]["progressPercent"], 20.0)
        category_progress = {
            entry["category"]: entry
            for entry in progression["categories"]
        }
        self.assertEqual(category_progress["IMAGINATION"]["pointsAwarded"], 60)
        self.assertEqual(category_progress["IMAGINATION"]["currentLevel"], "BRONZE")
        self.assertEqual(category_progress["IMAGINATION"]["progressPercent"], 60.0)
        self.assertEqual(category_progress["LEGACY"]["pointsAwarded"], 25)
        self.assertFalse(category_progress["LEGACY"]["isRanked"])
        self.assertIsNone(category_progress["LEGACY"]["progressPercent"])

    def test_points_awarded_must_be_finite_and_non_negative(self):
        for invalid_value in (float("nan"), -1):
            with self.subTest(points_awarded=invalid_value):
                challenge = _challenge()
                challenge["pointsAwarded"] = invalid_value
                with self.assertRaises(ValueError):
                    challenge_service.normalize_challenges({"101301": challenge})

    def test_metadata_fetch_errors_are_reported(self):
        challenge = _challenge()
        with patch.object(
            challenge_service,
            "get_lcu_challenges",
            return_value=({"101301": challenge}, 200),
        ), patch.object(
            challenge_service,
            "load_game_challenge_catalog",
            side_effect=challenge_service.requests.ConnectionError("offline"),
        ):
            payload, status = challenge_service.get_challenge_data(include_metadata=True)

        self.assertEqual(status, 502)
        self.assertIn("Catalogue des icônes de défis indisponible", payload["error"])

    def test_missing_game_icon_is_not_replaced_with_a_placeholder(self):
        normalized = challenge_service.normalize_challenges({
            "101301": _challenge(),
        })

        challenge_service.add_challenge_catalog_metadata(normalized, {
            "101301": {
                "name": "S-ARAM",
                "tags": {},
                "levelToIconPath": {"GOLD": "not-a-game-asset"},
                "thresholds": {"IRON": {"value": 0}, "GOLD": {"value": 7}},
            },
        })

        self.assertIsNone(normalized[0]["icon"])
        self.assertIsNone(normalized[0]["subcategoryIcon"])

    def test_reverse_direction_progress_is_measured_toward_the_lower_threshold(self):
        challenge = _challenge()
        challenge.update({
            "currentLevel": "SILVER",
            "currentValue": 6,
            "currentThreshold": 10,
            "nextThreshold": 5,
            "isReverseDirection": True,
        })
        normalized = challenge_service.normalize_challenges({"101301": challenge})

        challenge_service.add_challenge_catalog_metadata(normalized, {
            "101301": {
                "name": "S-ARAM",
                "tags": {},
                "levelToIconPath": {},
                "thresholds": {"IRON": {"value": 10}, "GOLD": {"value": 5}},
            },
        })

        self.assertEqual(normalized[0]["progressPercent"], 80.0)
        self.assertFalse(normalized[0]["isCompleted"])

    def test_rejects_malformed_champion_ids_instead_of_returning_partial_data(self):
        challenge = _challenge(completed_ids=[1, True])

        with patch.object(
            challenge_service,
            "get_lcu_challenges",
            return_value=({"101301": challenge}, 200),
        ):
            payload, status = challenge_service.get_challenge_data()

        self.assertEqual(status, 502)
        self.assertIn("Données des défis invalides", payload["error"])

    def test_tracked_challenge_ids_are_saved_and_removed_atomically(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            prefs_path = os.path.join(temp_dir, "challenge_prefs.json")
            with patch.object(challenge_service, "CHALLENGE_PREFS_FILE", prefs_path):
                self.assertEqual(challenge_service.load_tracked_challenge_ids(), [])
                self.assertEqual(
                    challenge_service.set_challenge_tracked(101301, True),
                    [101301],
                )
                with open(prefs_path, "r", encoding="utf-8") as prefs_file:
                    saved = json.load(prefs_file)
                self.assertEqual(saved["trackedChallengeIds"], [101301])
                self.assertEqual(
                    challenge_service.set_challenge_tracked(101301, False),
                    [],
                )

    def test_invalid_tracking_preferences_are_not_reset(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            prefs_path = os.path.join(temp_dir, "challenge_prefs.json")
            with open(prefs_path, "w", encoding="utf-8") as prefs_file:
                json.dump({"version": True, "trackedChallengeIds": []}, prefs_file)
            with patch.object(challenge_service, "CHALLENGE_PREFS_FILE", prefs_path):
                with self.assertRaises(ValueError):
                    challenge_service.load_tracked_challenge_ids()
            with open(prefs_path, "r", encoding="utf-8") as prefs_file:
                self.assertEqual(json.load(prefs_file)["version"], True)

    def test_mastery_markers_use_only_champion_list_challenges(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            prefs_path = os.path.join(temp_dir, "challenge_prefs.json")
            with patch.object(challenge_service, "CHALLENGE_PREFS_FILE", prefs_path):
                challenge_service.save_tracked_challenge_ids([101301])
                with patch.object(
                    challenge_service,
                    "get_challenge_data",
                    return_value=({
                        "challenges": [
                            _challenge(completed_ids=[1, 2]),
                            _challenge(210003, "NONE", []),
                        ]
                    }, 200),
                ):
                    tracked, error = challenge_service.get_tracked_challenges_for_mastery()

        self.assertIsNone(error)
        self.assertEqual(tracked, [{
            "id": 101301,
            "name": "S-ARAM",
            "completedChampionIds": [1, 2],
        }])


if __name__ == "__main__":
    unittest.main()
