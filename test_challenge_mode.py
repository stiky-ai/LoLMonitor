import unittest
import sys
import types
from unittest.mock import Mock, patch

import defis
import main
import mastery_service


def _challenge(challenge_id=101301, list_type="CHAMPION", completed_ids=None):
    return {
        "id": challenge_id,
        "name": "S-ARAM",
        "description": "Obtenez une note S- avec différents champions en ARAM.",
        "category": "IMAGINATION",
        "categoryName": "Imagination",
        "idListType": list_type,
        "gameModes": ["ARAM"],
        "currentLevel": "GOLD",
        "currentValue": 2.0,
        "pointsAwarded": 40,
        "currentThreshold": 2.0,
        "nextThreshold": 7.0,
        "isReverseDirection": False,
        "completedIds": [1, 2] if completed_ids is None else completed_ids,
        "availableIds": [],
        "completedEntries": [],
    }


class ChallengeModeTests(unittest.TestCase):
    def setUp(self):
        self.client = defis.app.test_client()

    def test_challenge_page_has_search_category_filter_and_tracking_interface(self):
        response = self.client.get("/")
        html = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn('id="challenge-search"', html)
        self.assertIn('id="challenge-category"', html)
        self.assertIn('data-challenge-api-url="/api/challenges"', html)
        self.assertIn('id="tracked-challenge-list"', html)
        self.assertIn('id="near-challenge-list"', html)
        self.assertIn('id="total-progression"', html)
        self.assertIn("ne comptent pas dans le total", html)
        self.assertIn('id="total-progression-rank"', html)
        self.assertLess(html.index('id="total-progression"'), html.index('id="tracked-challenge-list"'))
        self.assertGreater(html.index('id="legacy-challenge-list"'), html.index('id="challenge-list"'))
        self.assertIn('categories.delete("LEGACY")', html)
        self.assertIn('<details id="near-completion-section" class="progress-section" aria-labelledby="near-challenges-heading" open>', html)
        self.assertIn("renderTotalProgression(challengeProgression)", html)
        self.assertIn("progression.categories", html)
        self.assertIn("progression.pointsAwarded", html)
        self.assertIn("challenge-rank-points", html)
        self.assertIn("challenge-category[open]", html)
        self.assertIn("filter:grayscale(1)", html)
        self.assertIn("completedIds.has(champion.id)", html)
        self.assertIn("expandedCategories.has(categoryId)", html)
        self.assertIn("expandedSubcategories.has(subcategory.id)", html)
        self.assertIn("challenge.progressPercent >= 80", html)
        self.assertIn("tracked.map(renderChallenge)", html)
        self.assertIn("near.map(renderChallenge)", html)
        self.assertIn("Min : ${formatNumber(Math.min(lowerBound, upperBound))}", html)
        self.assertIn("Max : ${formatNumber(Math.max(lowerBound, upperBound))}", html)
        self.assertIn("${challengeApiUrl}/${challenge.id}/tracking", html)
        self.assertIn("completedEntries", html)

    def test_api_enriches_champion_completion_ids_with_game_icons(self):
        challenge = _challenge()
        with patch.object(
            defis,
            "get_challenge_data",
            return_value=({"challenges": [challenge]}, 200),
        ) as get_challenge_data, patch.object(
            defis,
            "load_tracked_challenge_ids",
            return_value=[101301],
        ), patch.object(
            defis,
            "_get_champion_catalog",
            return_value=(
                {1: "Aatrox", 2: "Ahri", 3: "Annie"},
                {1: "Aatrox.png", 2: "Ahri.png", 3: "Annie.png"},
                "16.1.1",
            ),
        ):
            response = self.client.get("/api/challenges")

        self.assertEqual(response.status_code, 200)
        get_challenge_data.assert_called_once_with(include_metadata=True)
        self.assertEqual(response.json["trackedChallengeIds"], [101301])
        self.assertEqual(
            [entry["name"] for entry in response.json["challenges"][0]["completedEntries"]],
            ["Aatrox", "Ahri"],
        )
        self.assertIn("/img/champion/Aatrox.png", response.json["challenges"][0]["completedEntries"][0]["image"])
        self.assertEqual(response.json["challenges"][0]["pointsAwarded"], 40)
        self.assertEqual(
            [champion["name"] for champion in response.json["champions"]],
            ["Aatrox", "Ahri", "Annie"],
        )
        self.assertEqual(
            [champion["id"] for champion in response.json["champions"]],
            [1, 2, 3],
        )

    def test_api_exposes_item_and_skin_completion_lists(self):
        item = _challenge(402101, "ITEM", [3072])
        item["availableIds"] = [3072, 3073]
        skin = _challenge(402102, "CHAMPION_SKIN", [64006])
        skin["availableIds"] = [64006, 64007]
        with patch.object(
            defis,
            "get_challenge_data",
            return_value=({"challenges": [item, skin]}, 200),
        ), patch.object(
            defis,
            "load_tracked_challenge_ids",
            return_value=[],
        ), patch.object(
            defis,
            "_get_champion_catalog",
            return_value=({}, {}, "16.1.1"),
        ):
            response = self.client.get("/api/challenges")

        self.assertEqual(response.status_code, 200)
        entries = {
            challenge["id"]: challenge["completedEntries"]
            for challenge in response.json["challenges"]
        }
        self.assertIn("/img/item/3072.png", entries[402101][0]["image"])
        self.assertEqual(entries[402102][0]["name"], "Skin 64006")
        self.assertIsNone(entries[402102][0]["image"])

    def test_api_reports_missing_champion_catalog_instead_of_an_empty_roster(self):
        with patch.object(
            defis,
            "get_challenge_data",
            return_value=({"challenges": [_challenge()]}, 200),
        ), patch.object(
            defis,
            "load_tracked_challenge_ids",
            return_value=[],
        ), patch.object(
            defis,
            "_get_champion_catalog",
            return_value=({}, {}, "test"),
        ):
            response = self.client.get("/api/challenges")

        self.assertEqual(response.status_code, 502)
        self.assertIn("Catalogue des champions indisponible", response.json["error"])

    def test_non_champion_challenge_cannot_be_tracked_for_mastery_stars(self):
        with patch.object(
            defis,
            "get_challenge_data",
            return_value=({"challenges": [_challenge(210003, "NONE", [])]}, 200),
        ):
            response = self.client.post(
                "/api/challenges/210003/tracking",
                json={"tracked": True},
            )

        self.assertEqual(response.status_code, 400)
        self.assertIn("ne fournit pas de liste de champions", response.json["error"])

    def test_tracking_endpoint_persists_a_champion_challenge(self):
        with patch.object(
            defis,
            "get_challenge_data",
            return_value=({"challenges": [_challenge()]}, 200),
        ), patch.object(
            defis,
            "set_challenge_tracked",
            return_value=[101301],
        ) as set_tracked:
            response = self.client.post(
                "/api/challenges/101301/tracking",
                json={"tracked": True},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["trackedChallengeIds"], [101301])
        set_tracked.assert_called_once_with(101301, True)

    def test_main_defis_mode_launches_the_standalone_app(self):
        hud = types.ModuleType("hud_monitor")
        skin = types.ModuleType("skin_randomizer")
        tft = types.ModuleType("tft_randomizer")
        standalone = types.ModuleType("defis")
        standalone.run_defis_app = Mock()

        with patch.dict(sys.modules, {
            "hud_monitor": hud,
            "skin_randomizer": skin,
            "tft_randomizer": tft,
            "defis": standalone,
        }), patch.object(main.sys, "argv", ["main.py", "defis"]):
            main.main(open_browser=False)

        standalone.run_defis_app.assert_called_once_with()


class HudChallengeIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        class FakeDataDragonResponse:
            def __init__(self, payload):
                self.payload = payload

            def json(self):
                return self.payload

        def fake_get(url, *args, **kwargs):
            if url.endswith("/api/versions.json"):
                return FakeDataDragonResponse(["test-version"])
            return FakeDataDragonResponse({"data": {}})

        with patch.object(mastery_service, "load_champion_catalog", return_value=({}, {}, "test")), patch(
            "requests.get",
            side_effect=fake_get,
        ):
            import hud_monitor
        cls.hud_monitor = hud_monitor

    def test_hud_opens_defis_in_an_embedded_tab_with_prefixed_api_urls(self):
        client = self.hud_monitor.app.test_client()
        response = client.get("/")
        html = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn('id="defis-nav"', html)
        self.assertIn("showSection('defis-settings', this)", html)
        self.assertIn('src="/defis/"', html)

        mastery_response = client.get("/mastery-panel")
        mastery_html = mastery_response.get_data(as_text=True)
        self.assertEqual(mastery_response.status_code, 200)
        self.assertIn("challenge-flag", mastery_html)
        self.assertIn("heading.append(challengeFlag)", mastery_html)

        embedded_response = client.get("/defis/")
        embedded_html = embedded_response.get_data(as_text=True)
        self.assertEqual(embedded_response.status_code, 200)
        self.assertIn('data-challenge-api-url="/defis/api/challenges"', embedded_html)

        with patch.object(
            defis,
            "get_challenge_data",
            return_value=({"challenges": [_challenge()]}, 200),
        ), patch.object(
            defis,
            "load_tracked_challenge_ids",
            return_value=[],
        ), patch.object(
            defis,
            "_get_champion_catalog",
            return_value=({1: "Aatrox"}, {1: "Aatrox.png"}, "test"),
        ):
            api_response = client.get("/defis/api/challenges")
        self.assertEqual(api_response.status_code, 200)

    def test_hud_mastery_api_includes_tracked_challenges_without_breaking_mastery_data(self):
        client = self.hud_monitor.app.test_client()
        tracked = [{"id": 101301, "name": "S-ARAM", "completedChampionIds": [1]}]
        with patch.object(
            self.hud_monitor,
            "get_mastery_data",
            return_value=({"champions": [{"championId": 1}]}, 200),
        ), patch.object(
            self.hud_monitor,
            "add_pull_favorite_flags",
            side_effect=lambda payload: payload,
        ), patch.object(
            self.hud_monitor,
            "get_tracked_challenges_for_mastery",
            return_value=(tracked, None),
        ):
            response = client.get("/mastery")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["champions"], [{"championId": 1}])
        self.assertEqual(response.json["trackedChallenges"], tracked)

        with patch.object(
            self.hud_monitor,
            "get_mastery_data",
            return_value=({"champions": [{"championId": 1}]}, 200),
        ), patch.object(
            self.hud_monitor,
            "add_pull_favorite_flags",
            side_effect=lambda payload: payload,
        ), patch.object(
            self.hud_monitor,
            "get_tracked_challenges_for_mastery",
            return_value=([], "client indisponible"),
        ):
            error_response = client.get("/mastery")

        self.assertEqual(error_response.status_code, 200)
        self.assertEqual(error_response.json["champions"], [{"championId": 1}])
        self.assertEqual(error_response.json["trackedChallenges"], [])
        self.assertEqual(error_response.json["trackedChallengesError"], "client indisponible")


class MasteryChallengeMarkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(mastery_service, "load_champion_catalog", return_value=({}, {}, "test")):
            import lol_mastery
        cls.mastery_module = lol_mastery

    def test_mastery_api_returns_tracked_challenges_and_keeps_masteries_available_on_error(self):
        tracked = [{"id": 101301, "name": "S-ARAM", "completedChampionIds": [1]}]
        with patch.object(
            self.mastery_module,
            "get_mastery_data",
            return_value=({"champions": [{"championId": 1}]}, 200),
        ), patch.object(
            self.mastery_module,
            "add_pull_favorite_flags",
            side_effect=lambda payload: payload,
        ), patch.object(
            self.mastery_module,
            "get_tracked_challenges_for_mastery",
            return_value=(tracked, None),
        ):
            response = self.mastery_module.app.test_client().get("/mastery")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["trackedChallenges"], tracked)

    def test_mastery_api_returns_refreshed_challenge_completions_on_next_load(self):
        challenge_states = [
            [{"id": 101301, "name": "S-ARAM", "completedChampionIds": [1]}],
            [{"id": 101301, "name": "S-ARAM", "completedChampionIds": [1, 2]}],
        ]
        with patch.object(
            self.mastery_module,
            "get_mastery_data",
            return_value=({"champions": [{"championId": 1}, {"championId": 2}]}, 200),
        ), patch.object(
            self.mastery_module,
            "add_pull_favorite_flags",
            side_effect=lambda payload: payload,
        ), patch.object(
            self.mastery_module,
            "get_tracked_challenges_for_mastery",
            side_effect=[(state, None) for state in challenge_states],
        ):
            client = self.mastery_module.app.test_client()
            first_response = client.get("/mastery")
            refreshed_response = client.get("/mastery")

        self.assertEqual(first_response.json["trackedChallenges"][0]["completedChampionIds"], [1])
        self.assertEqual(refreshed_response.json["trackedChallenges"][0]["completedChampionIds"], [1, 2])

    def test_mastery_page_shows_aggregated_challenge_flags_without_expanding_cards(self):
        response = self.mastery_module.app.test_client().get("/")
        html = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn('id="show-tracked-challenge-marks" type="checkbox" checked', html)
        self.assertIn('id="tracked-challenge-legend"', html)
        self.assertIn("mastery-show-challenge-marks", html)
        self.assertIn("Afficher drapeaux des défis", html)
        self.assertIn("challenge-flag", html)
        self.assertIn("incompleteTrackedChallenges", html)
        self.assertIn("!challenge.completedChampionIds.includes(champion.championId)", html)
        self.assertIn(".map(challenge => challenge.name)", html)
        self.assertIn('icon.setAttribute("title", titleText)', html)
        self.assertIn("title.textContent = titleText", html)
        self.assertIn("createChallengeFlagIcon(tooltip)", html)
        self.assertIn("heading.append(challengeFlag)", html)
        self.assertLess(html.index("heading.append(challengeFlag)"), html.index('const details = document.createElement("div")'))
        self.assertIn("const refreshed = await loadMasteries(true);", html)

    def test_mastery_flag_colors_use_equal_percentage_steps_and_red_for_all(self):
        response = self.mastery_module.app.test_client().get("/")
        html = response.get_data(as_text=True)

        self.assertIn("function challengeFlagColorClass(incompleteCount, totalCount)", html)
        self.assertIn("if (incompleteCount >= totalCount) return \"is-red\";", html)
        self.assertIn("if (ratio <= 1 / 3) return \"is-green\";", html)
        self.assertIn("if (ratio <= 2 / 3) return \"is-yellow\";", html)
        self.assertIn('return "is-orange";', html)
        self.assertIn("challengeFlagColorClass(incompleteTrackedChallenges.length, trackedChallenges.length)", html)
        self.assertIn('["is-green", "≤ 33 %"]', html)
        self.assertIn('["is-yellow", "34–66 %"]', html)
        self.assertIn('["is-orange", "67–99 %"]', html)
        self.assertIn('["is-red", "100 %"]', html)
        for color in ("green", "yellow", "orange", "red"):
            self.assertIn(f".challenge-flag.is-{color}", html)


if __name__ == "__main__":
    unittest.main()
