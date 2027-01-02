import json
import os
import tempfile
import unittest
from unittest.mock import Mock, patch

import champselect_pull_service
import mastery_service


def fake_data_dragon_response(url, **kwargs):
    response = Mock()
    response.raise_for_status.return_value = None
    if "versions.json" in url:
        response.json.return_value = ["test-version"]
    else:
        response.json.return_value = {
            "data": {
                "Aatrox": {
                    "key": "266",
                    "name": "Aatrox",
                    "image": {"full": "Aatrox.png"},
                },
                "Ahri": {
                    "key": "103",
                    "name": "Ahri",
                    "image": {"full": "Ahri.png"},
                },
            }
        }
    return response


with patch("requests.get", side_effect=fake_data_dragon_response):
    import champselect_pull
    import hud_monitor
    import lol_mastery


class FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self.payload = payload

    def json(self):
        return self.payload


class LanServerBindingTests(unittest.TestCase):
    def test_hud_listens_on_all_interfaces(self):
        with patch.object(hud_monitor, "start_history_collector"), patch.object(
            hud_monitor.app,
            "run",
        ) as run:
            hud_monitor.run_hud(open_browser=False)

        run.assert_called_once_with(
            host="0.0.0.0",
            port=5000,
            debug=False,
            use_reloader=False,
        )

    def test_mastery_listens_on_all_interfaces(self):
        with patch.object(lol_mastery.app, "run") as run:
            lol_mastery.run_mastery_app(open_browser=False)

        run.assert_called_once_with(
            host="0.0.0.0",
            port=5001,
            debug=False,
            use_reloader=False,
        )


class ChampSelectPullSettingsTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.prefs_path = os.path.join(self.temp_dir.name, "champselect_pull_prefs.json")
        self.prefs_patcher = patch.object(
            champselect_pull_service,
            "CHAMPSELECT_PULL_PREFS_FILE",
            self.prefs_path,
        )
        self.prefs_patcher.start()
        self.addCleanup(self.prefs_patcher.stop)
        self.catalog_patcher = patch.dict(
            champselect_pull.CHAMP_NAMES,
            {266: "Aatrox"},
            clear=True,
        )
        self.catalog_patcher.start()
        self.addCleanup(self.catalog_patcher.stop)
        self.images_patcher = patch.dict(
            champselect_pull.CHAMP_IMAGES,
            {266: "Aatrox.png"},
            clear=True,
        )
        self.images_patcher.start()
        self.addCleanup(self.images_patcher.stop)
        self.client = champselect_pull.app.test_client()

    def test_pool_add_defaults_to_all_and_persists_role_changes(self):
        response = self.client.post("/api/pool", json={"championId": 266})

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["champions"][0]["roles"], ["ALL", "ARAM"])
        with open(self.prefs_path, encoding="utf-8") as prefs_file:
            saved = json.load(prefs_file)
        self.assertEqual(saved["version"], 2)
        self.assertEqual(saved["champions"], {"266": ["ALL", "ARAM"]})

        response = self.client.patch("/api/pool/266", json={"roles": ["TOP", "MID", "ARAM"]})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["champions"][0]["roles"], ["TOP", "MID", "ARAM"])
        self.assertEqual(champselect_pull_service.get_pull_favorite_ids(), {266})

    def test_role_validation_and_removal(self):
        self.client.post("/api/pool", json={"championId": 266})

        invalid = self.client.patch("/api/pool/266", json={"roles": ["ALL", "TOP"]})
        self.assertEqual(invalid.status_code, 400)
        self.assertIn("ALL", invalid.json["error"])

        valid = self.client.patch("/api/pool/266", json={"roles": ["ALL", "ARAM"]})
        self.assertEqual(valid.status_code, 200)
        self.assertEqual(valid.json["champions"][0]["roles"], ["ALL", "ARAM"])

        removed = self.client.delete("/api/pool/266")
        self.assertEqual(removed.status_code, 200)
        self.assertEqual(removed.json["champions"], [])

    def test_existing_preferences_gain_aram_in_memory_without_rewriting_file(self):
        legacy = {"version": 1, "champions": {"266": ["ALL"], "103": ["TOP", "MID"]}}
        with open(self.prefs_path, "w", encoding="utf-8") as prefs_file:
            json.dump(legacy, prefs_file)

        response = self.client.get("/api/pool")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            {champion["championId"]: champion["roles"] for champion in response.json["champions"]},
            {266: ["ALL", "ARAM"], 103: ["TOP", "MID", "ARAM"]},
        )
        with open(self.prefs_path, encoding="utf-8") as prefs_file:
            self.assertEqual(json.load(prefs_file), legacy)
        self.assertEqual(champselect_pull_service.get_pull_favorite_ids(), {266, 103})

    def test_only_aram_role_counts_as_a_mastery_favorite(self):
        self.client.post("/api/pool", json={"championId": 266})
        self.client.patch("/api/pool/266", json={"roles": ["ALL"]})

        self.assertEqual(champselect_pull_service.get_pull_favorite_ids(), set())

    def test_rejects_unknown_champion_ids(self):
        response = self.client.post("/api/pool", json={"championId": 999999})

        self.assertEqual(response.status_code, 400)

    def test_corrupt_preferences_are_reported_instead_of_reset(self):
        with open(self.prefs_path, "w", encoding="utf-8") as prefs_file:
            prefs_file.write("{")

        response = self.client.get("/api/pool")

        self.assertEqual(response.status_code, 500)
        self.assertIn("configuration ChampSelectPull", response.json["error"])

    def test_panel_renders_role_filters_and_mastery_sort(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('data-role="ALL"', html)
        self.assertIn("resetAllFilters()", html)
        self.assertIn('data-role="ARAM"', html)
        self.assertIn("POOL_ROLE_NAMES.forEach(role => roleSettings.append(createRoleButton(champion, role)))", html)
        self.assertIn('"TOP": "/role-icons/jungle.png"', html)
        self.assertIn('"JGL": "/role-icons/top.png"', html)
        self.assertIn('button.addEventListener("auxclick"', html)
        self.assertIn("setExclusiveRoleFilter(role)", html)
        self.assertIn('toggle.className = "role-settings-toggle"', html)
        self.assertIn("toggleRoleSettings(champion.championId)", html)
        self.assertIn("roleSettings.hidden = !isExpanded", html)
        self.assertIn('id="champselect-pull-sort-order"', html)
        self.assertIn("Maîtrise personnelle", response.get_data(as_text=True))
        self.assertIn("contextmenu", html)
        self.assertIn('root.querySelector("#champselect-pull-sort-order")', html)
        self.assertNotIn('id="add-champion"', html)

    def test_pool_favorites_are_returned_with_mastery_data(self):
        self.client.post("/api/pool", json={"championId": 266})
        payload = {"champions": [{"championId": 266}, {"championId": 103}]}
        with patch.object(champselect_pull, "get_mastery_data", return_value=(payload, 200)):
            response = self.client.get("/api/masteries")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json["champions"][0]["isPullFavorite"])
        self.assertFalse(response.json["champions"][1]["isPullFavorite"])

    def test_hud_includes_the_shared_panel_and_prefixed_api_routes(self):
        client = hud_monitor.app.test_client()
        home = client.get("/")
        panel = client.get("/champselect-pull/")
        icon = client.get("/champselect-pull/role-icons/aram.png")
        standalone_icon = self.client.get("/role-icons/top.png")

        self.assertEqual(home.status_code, 200)
        self.assertIn(b"ChampSelectPull", home.data)
        self.assertEqual(panel.status_code, 200)
        self.assertIn(b"/champselect-pull/api/catalog", panel.data)
        self.assertEqual(icon.status_code, 200)
        self.assertEqual(standalone_icon.status_code, 200)
        icon.close()
        standalone_icon.close()


class ChampionSelectAvailabilityTests(unittest.TestCase):
    def test_collects_bans_and_completed_picks_from_both_teams(self):
        session = {
            "bans": {"myTeamBans": [266], "theirTeamBans": [103]},
            "myTeam": [{"championId": 22}],
            "theirTeam": [{"championId": 45}],
            "actions": [
                [
                    {"type": "ban", "championId": 67, "completed": True},
                    {"type": "pick", "championId": 81, "completed": True},
                    {"type": "pick", "championId": 64, "completed": False},
                ]
            ],
        }
        with patch.object(
            mastery_service,
            "_get_lcu_response",
            return_value=(FakeResponse(200, session), None),
        ):
            status, code = mastery_service.get_champion_select_status()

        self.assertEqual(code, 200)
        self.assertEqual(status["bannedChampionIds"], [67, 103, 266])
        self.assertEqual(status["lockedChampionIds"], [22, 45, 81])

    def test_absent_champion_select_session_is_not_an_error(self):
        with patch.object(
            mastery_service,
            "_get_lcu_response",
            return_value=(FakeResponse(404, {}), None),
        ):
            status, code = mastery_service.get_champion_select_status()

        self.assertEqual(code, 200)
        self.assertEqual(status, {
            "available": False,
            "bannedChampionIds": [],
            "lockedChampionIds": [],
        })


class ChampionSelectPoolModeTests(unittest.TestCase):
    def get_pool(self, session):
        with patch.object(
            mastery_service,
            "_get_lcu_response",
            return_value=(FakeResponse(200, session), None),
        ):
            return mastery_service.get_champion_select_pool()

    def test_aram_queue_exposes_team_and_bench_pool(self):
        session = {
            "gameTypeConfig": {"gameMode": "CLASSIC", "queueId": 450},
            "myTeam": [{"championId": 22}, {"championId": 0}],
            "benchChampions": [{"championId": 103}, {"championId": 22}],
        }

        pool, status = self.get_pool(session)

        self.assertEqual(status, 200)
        self.assertTrue(pool["isAram"])
        self.assertEqual(pool["selectedChampionIds"], [22])
        self.assertEqual(pool["benchChampionIds"], [103])

    def test_aram_chaos_queue_is_recognized(self):
        pool, status = self.get_pool({
            "gameTypeConfig": {"gameMode": "CLASSIC", "queueId": 2400},
            "myTeam": [],
        })

        self.assertEqual(status, 200)
        self.assertTrue(pool["isAram"])

    def test_aram_game_mode_prefix_is_recognized(self):
        pool, status = self.get_pool({
            "gameTypeConfig": {"gameMode": "ARAM_MAYHEM", "queueId": 0},
            "myTeam": [],
        })

        self.assertEqual(status, 200)
        self.assertTrue(pool["isAram"])

    def test_normal_ranked_and_clash_draft_queues_are_marked_for_champselectpull(self):
        for queue_id in (400, 420, 440, 700):
            with self.subTest(queue_id=queue_id):
                pool, status = self.get_pool({
                    "gameTypeConfig": {"gameMode": "CLASSIC", "queueId": queue_id},
                    "myTeam": [],
                })

                self.assertEqual(status, 200)
                self.assertFalse(pool["isAram"])
                self.assertTrue(pool["isDraftQueue"])

    def test_aram_lobby_is_not_marked_as_a_draft_queue(self):
        pool, status = self.get_pool({
            "gameTypeConfig": {"gameMode": "ARAM", "queueId": 700},
            "myTeam": [],
        })

        self.assertEqual(status, 200)
        self.assertTrue(pool["isAram"])
        self.assertFalse(pool["isDraftQueue"])

    def test_non_aram_session_without_bench_is_not_marked_aram(self):
        session = {
            "gameTypeConfig": {"gameMode": "CLASSIC", "queueId": 420},
            "myTeam": [{"championId": 22}],
        }

        pool, status = self.get_pool(session)

        self.assertEqual(status, 200)
        self.assertFalse(pool["isAram"])

    def test_bench_champion_marks_custom_lobby_as_aram_without_aram_metadata(self):
        session = {
            "gameTypeConfig": {"gameMode": "CLASSIC", "queueId": 0},
            "myTeam": [{"championId": 22}],
            "benchChampions": [{"championId": 103}],
        }

        pool, status = self.get_pool(session)

        self.assertEqual(status, 200)
        self.assertTrue(pool["isAram"])
        self.assertEqual(pool["benchChampionIds"], [103])

    def test_aram_game_mode_without_queue_id_is_recognized(self):
        pool, status = self.get_pool({
            "gameTypeConfig": {"gameMode": "aram"},
            "myTeam": [],
        })

        self.assertEqual(status, 200)
        self.assertTrue(pool["isAram"])

    def test_absent_session_is_not_marked_aram(self):
        with patch.object(
            mastery_service,
            "_get_lcu_response",
            return_value=(FakeResponse(404, {}), None),
        ):
            pool, status = mastery_service.get_champion_select_pool()

        self.assertEqual(status, 200)
        self.assertFalse(pool["isAram"])


class ChampionSelectNavigationStateTests(unittest.TestCase):
    def get_navigation_state(self, lobby):
        with patch.object(
            mastery_service,
            "_get_lcu_response",
            side_effect=[
                (FakeResponse(404, {}), None),
                (FakeResponse(200, lobby), None),
            ],
        ):
            return mastery_service.get_champion_select_navigation_state()

    def test_aram_matchmaking_lobby_is_classified_before_champion_select(self):
        state, status = self.get_navigation_state({
            "gameConfig": {"gameMode": "CLASSIC", "queueId": 450, "mapId": 12},
        })

        self.assertEqual(status, 200)
        self.assertEqual(state, {
            "available": True,
            "isAram": True,
            "isDraftQueue": False,
        })

    def test_custom_aram_lobby_is_recognized_from_howling_abyss_map(self):
        state, status = self.get_navigation_state({
            "gameConfig": {"gameMode": "CLASSIC", "queueId": 0, "mapId": 12},
        })

        self.assertEqual(status, 200)
        self.assertTrue(state["isAram"])

    def test_draft_lobby_is_classified_before_champion_select(self):
        state, status = self.get_navigation_state({
            "gameConfig": {"gameMode": "CLASSIC", "queueId": 420, "mapId": 11},
        })

        self.assertEqual(status, 200)
        self.assertTrue(state["isDraftQueue"])

    def test_navigation_state_prefers_an_active_champion_select_session(self):
        with patch.object(
            mastery_service,
            "_get_lcu_response",
            return_value=(FakeResponse(200, {
                "gameTypeConfig": {"gameMode": "ARAM", "queueId": 450},
                "myTeam": [],
            }), None),
        ) as get_lcu_response:
            state, status = mastery_service.get_champion_select_navigation_state()

        self.assertEqual(status, 200)
        self.assertTrue(state["isAram"])
        get_lcu_response.assert_called_once_with("/lol-champ-select/v1/session")


class MasteryAramViewTests(unittest.TestCase):
    def test_page_filters_only_the_confirmed_aram_pool_and_resets_on_state_change(self):
        response = lol_mastery.app.test_client().get("/")
        html = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn("const poolChampions = isAramChampionSelect", html)
        self.assertIn("selectedChampionIds.has(champion.championId)", html)
        self.assertIn("benchChampionIds.has(champion.championId)", html)
        self.assertIn("isAramChampionSelect !== nextIsAram", html)
        self.assertIn("isAramChampionSelect = false;", html)

    def test_aram_favorites_and_select_favorites_close_to_level_get_distinct_glows(self):
        response = lol_mastery.app.test_client().get("/")
        html = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn('availability.textContent = isSelectedByAlly', html)
        self.assertIn("if (!isAramChampionSelect)", html)
        self.assertIn("if (championSelectActive && isPullFavorite && isClose)", html)
        self.assertIn('card.classList.add("golden-favorite")', html)
        self.assertIn("else if (isAramChampionSelect && isInAramPool && isPullFavorite)", html)
        self.assertIn('card.classList.add("aram-favorite")', html)
        self.assertIn('if (isClose) card.classList.add("close");', html)
        self.assertIn("#mastery-root .card.aram-favorite { border-color:#fb7185; background:linear-gradient", html)
        self.assertIn("#mastery-root .card.golden-favorite { background:linear-gradient", html)
        self.assertIn("#mastery-root .card.close { border:2px solid #facc15", html)
        self.assertIn("championSelectActive = false;", html)
        self.assertIn("@media (prefers-reduced-motion:reduce)", html)


class HudChampionSelectNavigationTests(unittest.TestCase):
    def test_hud_routes_to_the_matching_page_once_on_target_lobby_entry(self):
        response = hud_monitor.app.test_client().get("/")
        html = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn('id="mastery-nav"', html)
        self.assertIn('id="champselect-pull-nav"', html)
        self.assertIn("const nextNavigationTarget = selection.isAram", html)
        self.assertIn("nextNavigationTarget !== championSelectNavigationTarget", html)
        self.assertIn('fetch("/champion-select-navigation"', html)
        self.assertIn('showSection("mastery-settings", document.getElementById("mastery-nav"))', html)
        self.assertIn('showSection("champselect-pull-settings", document.getElementById("champselect-pull-nav"))', html)
        self.assertIn("setInterval(pollChampionSelectNavigation, 2000)", html)

    def test_navigation_endpoint_returns_lobby_classification(self):
        state = {"available": True, "isAram": True, "isDraftQueue": False}
        with patch.object(
            hud_monitor,
            "get_champion_select_navigation_state",
            return_value=(state, 200),
        ):
            response = hud_monitor.app.test_client().get("/champion-select-navigation")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, state)


if __name__ == "__main__":
    unittest.main()
