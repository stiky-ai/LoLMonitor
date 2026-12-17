import io
import importlib
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import requests

import riot_rank_service

class FakeDataDragonResponse:
    def __init__(self, payload):
        self.payload = payload

    def json(self):
        return self.payload

    def raise_for_status(self):
        return None


def fake_data_dragon_get(url, *args, **kwargs):
    if "versions.json" in url:
        return FakeDataDragonResponse(["test-version"])
    return FakeDataDragonResponse({
        "data": {
            "Caitlyn": {
                "key": "67",
                "name": "Caitlyn",
                "image": {"full": "Caitlyn.png"},
            }
        }
    })


with redirect_stdout(io.StringIO()), patch("requests.get", side_effect=fake_data_dragon_get):
    hud_monitor = importlib.import_module("hud_monitor")

import match_history_service
from test_match_history_service import game_payload


class MatchHistoryRouteTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = match_history_service.HISTORY_DB_PATH
        self.original_augment_catalog = hud_monitor._HISTORY_AUGMENT_CATALOG
        hud_monitor._HISTORY_AUGMENT_CATALOG = None
        match_history_service.HISTORY_DB_PATH = os.path.join(
            self.temp_dir.name,
            "history.sqlite3",
        )
        self.client = hud_monitor.app.test_client()
        match_history_service.save_end_game_stats(game_payload())

    def tearDown(self):
        match_history_service.HISTORY_DB_PATH = self.original_db_path
        hud_monitor._HISTORY_AUGMENT_CATALOG = self.original_augment_catalog
        self.temp_dir.cleanup()

    def _monitoring_players(self, team_roles):
        players = []
        for team, roles in team_roles.items():
            for index, role in enumerate(roles):
                players.append({
                    "summonerName": f"{team}-{role}-{index}",
                    "team": team,
                    "position": role,
                    "championName": "Caitlyn" if index == 0 else "UnknownChampion",
                    "items": [],
                    "summonerSpells": {},
                })
        return players

    def _get_monitoring_data(self, players):
        payload = {
            "activePlayer": {
                "summonerName": "ORDER-UTILITY-0",
                "currentGold": 400,
            },
            "allPlayers": players,
        }
        response = FakeDataDragonResponse(payload)
        with patch.object(hud_monitor, "MASTERY_CHAMP_IMAGES", {67: "Caitlyn.png"}):
            with patch.object(hud_monitor, "MASTERY_CHAMP_NAMES", {67: "Caitlyn"}):
                with patch.object(hud_monitor, "MASTERY_DD_VERSION", "test-version"):
                    with patch.object(hud_monitor.requests, "get", return_value=response):
                        return hud_monitor.get_game_data()

    def test_monitoring_orders_complete_teams_and_resolves_champion_icons(self):
        roles = ["UTILITY", "TOP", "BOTTOM", "MIDDLE", "JUNGLE"]
        players = self._monitoring_players({
            "ORDER": roles,
            "CHAOS": roles,
        })

        payload = self._get_monitoring_data(players)

        expected = ["top", "jungle", "mid", "adc", "support"]
        self.assertEqual([player["role"] for player in payload["blue"]], expected)
        self.assertEqual([player["role"] for player in payload["red"]], expected)
        self.assertEqual(
            next(player for player in payload["blue"] if player["name"] == "ORDER-UTILITY-0")["champion_icon"],
            "https://ddragon.leagueoflegends.com/cdn/test-version/img/champion/Caitlyn.png",
        )
        self.assertIsNone(payload["blue"][0]["champion_icon"])

    def test_monitoring_preserves_both_team_orders_when_a_role_is_missing(self):
        blue_roles = ["UTILITY", "TOP", "TOP", "MIDDLE", "JUNGLE"]
        red_roles = ["UTILITY", "TOP", "BOTTOM", "MIDDLE", "JUNGLE"]
        players = self._monitoring_players({
            "ORDER": blue_roles,
            "CHAOS": red_roles,
        })

        payload = self._get_monitoring_data(players)

        self.assertEqual(
            [player["name"] for player in payload["blue"]],
            [f"ORDER-{role}-{index}" for index, role in enumerate(blue_roles)],
        )
        self.assertEqual(
            [player["name"] for player in payload["red"]],
            [f"CHAOS-{role}-{index}" for index, role in enumerate(red_roles)],
        )

    def test_history_api_returns_games_players_and_aggregates(self):
        games_response = self.client.get("/history/api/games?account=101")
        stats_response = self.client.get("/history/api/stats?account=101")

        self.assertEqual(games_response.status_code, 200)
        game_data = games_response.get_json()
        self.assertEqual(game_data["total"], 1)
        self.assertEqual(len(game_data["games"][0]["players"]), 2)
        self.assertEqual(game_data["games"][0]["championName"], "Caitlyn")
        self.assertEqual(game_data["games"][0]["players"][0]["championName"], "Caitlyn")
        self.assertEqual(stats_response.status_code, 200)
        self.assertEqual(stats_response.get_json()["games"], 1)

    def test_invalid_saved_champion_name_falls_back_to_champion_catalog(self):
        game = {
            "local_champion_id": 67,
            "local_champion_name": "Invalid",
            "players": [
                {"champion_id": 67, "champion_name": "Invalid"},
            ],
        }

        hud_monitor._add_history_champion_names([game])

        self.assertEqual(game["championName"], "Caitlyn")
        self.assertEqual(game["players"][0]["championName"], "Caitlyn")

    def test_invalid_champion_name_in_stats_falls_back_to_champion_catalog(self):
        with patch.object(
            hud_monitor,
            "get_history_stats",
            return_value={
                "topChampions": [
                    {"championId": 67, "championName": "Invalid"},
                ],
            },
        ):
            response = self.client.get("/history/api/stats")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["topChampions"][0]["name"], "Caitlyn")

    def test_history_panel_is_renderable_and_post_game_route_is_present(self):
        panel_response = self.client.get("/history-panel")
        with patch.object(
            hud_monitor,
            "get_post_game_mastery_update",
            return_value=({"available": False}, 200),
        ):
            mastery_response = self.client.get("/post-game-mastery-update")

        self.assertEqual(panel_response.status_code, 200)
        self.assertIn("match-history-root", panel_response.get_data(as_text=True))
        self.assertIn('id="mh-import-lcu"', panel_response.get_data(as_text=True))
        self.assertNotIn("__DD_VERSION__", panel_response.get_data(as_text=True))
        self.assertEqual(mastery_response.status_code, 200)
        self.assertEqual(mastery_response.get_json(), {"available": False})

    def test_lcu_history_import_paginates_all_available_matches(self):
        account = {"summonerId": 202, "puuid": "local-puuid", "gameName": "Local", "tagLine": "EUW"}
        first_page = [{"gameId": game_id} for game_id in range(20)]
        last_page = [{"gameId": 20}]
        page_requests = []

        def get_page(puuid, start, end):
            page_requests.append((puuid, start, end))
            if start == 0:
                return {"games": first_page, "gameCount": 21}, 200
            return {"games": last_page, "gameCount": 21}, 200

        with patch.object(
            hud_monitor,
            "get_lcu_current_summoner",
            return_value=({"account": account}, 200),
        ):
            with patch.object(hud_monitor, "get_lcu_match_history_page", side_effect=get_page):
                with patch.object(
                    hud_monitor,
                    "import_lcu_match_history",
                    return_value={"inserted": 21, "enriched": 0, "unchanged": 0},
                ) as importer:
                    response = self.client.post("/history/api/import-lcu")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {
                "account_key": "202",
                "fetched": 21,
                "inserted": 21,
                "enriched": 0,
                "unchanged": 0,
            },
        )
        self.assertEqual(page_requests, [
            ("local-puuid", 0, 20),
            ("local-puuid", 20, 40),
        ])
        importer.assert_called_once_with(first_page + last_page, account)

    def test_lcu_history_import_returns_client_errors_without_importing(self):
        with patch.object(
            hud_monitor,
            "get_lcu_current_summoner",
            return_value=({"error": "Client LoL indisponible."}, 503),
        ):
            with patch.object(hud_monitor, "import_lcu_match_history") as importer:
                response = self.client.post("/history/api/import-lcu")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json(), {"error": "Client LoL indisponible."})
        importer.assert_not_called()

    def test_augment_catalog_returns_named_icons_and_skips_invalid_assets(self):
        catalog_response = FakeDataDragonResponse([
            {
                "id": 1001,
                "nameTRA": "Apex Inventor",
                "augmentSmallIconPath": "/lol-game-data/assets/ASSETS/UX/Cherry/Augments/Icons/ApexInventor_small.png",
            },
            {
                "id": 1002,
                "nameTRA": "Invalid Asset",
                "augmentSmallIconPath": "https://example.com/image.png",
            },
        ])
        with patch.object(hud_monitor.requests, "get", return_value=catalog_response) as get:
            response = self.client.get("/history/api/augments")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json()["augments"]["1001"],
            {
                "name": "Apex Inventor",
                "image": (
                    "https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/"
                    "global/default/assets/ux/cherry/augments/icons/apexinventor_small.png"
                ),
            },
        )
        self.assertNotIn("1002", response.get_json()["augments"])
        get.assert_called_once_with(
            hud_monitor._HISTORY_AUGMENT_CATALOG_URL,
            timeout=10,
        )

    def test_rank_settings_api_never_returns_the_saved_key(self):
        config_path = os.path.join(self.temp_dir.name, "riot_api_key.json")
        secret = "RGAPI-private-test-value"
        with patch.object(riot_rank_service, "_config_path", return_value=config_path):
            with patch.object(riot_rank_service, "test_api_key", return_value=True):
                save_response = self.client.post(
                    "/history/api/rank-settings",
                    json={"api_key": secret, "region": "euw1"},
                )
                get_response = self.client.get("/history/api/rank-settings")

        self.assertEqual(save_response.status_code, 200)
        self.assertEqual(save_response.get_json(), {"configured": True, "region": "euw1"})
        self.assertEqual(
            get_response.get_json(),
            {"configured": True, "region": "euw1"},
        )
        self.assertNotIn(secret, get_response.get_data(as_text=True))

    def test_games_api_includes_selected_player_ranks_and_average_ranks(self):
        players = match_history_service.get_match_players_for_rank_capture(
            "101",
            "987654",
        )
        for player, tier in zip(players, ("GOLD", "SILVER")):
            match_history_service.save_player_rank_snapshot(
                player["id"],
                [{
                    "queueType": "RANKED_SOLO_5x5",
                    "queueLabel": "Solo/Duo",
                    "tier": tier,
                    "division": "IV",
                    "leaguePoints": 35,
                }],
                "match_end",
            )

        response = self.client.get("/history/api/games?account=101")
        self.assertEqual(response.status_code, 200)
        game = response.get_json()["games"][0]
        self.assertEqual(game["players"][0]["display_rank"]["tier"], "GOLD")
        self.assertIn("100", game["team_rank_averages"])
        self.assertIsNotNone(game["rank_average"])


if __name__ == "__main__":
    unittest.main()
