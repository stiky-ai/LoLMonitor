import io
import importlib
import json
import os
import sqlite3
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
        self.original_augment_descriptions = hud_monitor._HISTORY_AUGMENT_DESCRIPTIONS
        self.original_augment_description_error = hud_monitor._HISTORY_AUGMENT_DESCRIPTION_ERROR
        hud_monitor._HISTORY_AUGMENT_CATALOG = None
        hud_monitor._HISTORY_AUGMENT_DESCRIPTIONS = None
        hud_monitor._HISTORY_AUGMENT_DESCRIPTION_ERROR = None
        match_history_service.HISTORY_DB_PATH = os.path.join(
            self.temp_dir.name,
            "history.sqlite3",
        )
        self.client = hud_monitor.app.test_client()
        match_history_service.save_end_game_stats(game_payload())

    def tearDown(self):
        match_history_service.HISTORY_DB_PATH = self.original_db_path
        hud_monitor._HISTORY_AUGMENT_CATALOG = self.original_augment_catalog
        hud_monitor._HISTORY_AUGMENT_DESCRIPTIONS = self.original_augment_descriptions
        hud_monitor._HISTORY_AUGMENT_DESCRIPTION_ERROR = self.original_augment_description_error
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

    def _get_monitoring_data(self, players, active_name="ORDER-UTILITY-0", current_gold=400):
        payload = {
            "activePlayer": {
                "summonerName": active_name,
                "currentGold": current_gold,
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

    def test_monitoring_gold_difference_is_relative_to_the_active_players_team(self):
        roles = ["UTILITY", "TOP", "BOTTOM", "MIDDLE", "JUNGLE"]
        for riot_team, hud_team in (("ORDER", "blue"), ("CHAOS", "red")):
            with self.subTest(team=riot_team):
                players = self._monitoring_players({
                    "ORDER": roles,
                    "CHAOS": roles,
                })
                active_name = f"{riot_team}-UTILITY-0"
                next(player for player in players if player["summonerName"] == active_name)["items"] = [
                    {"price": 400, "count": 1},
                ]

                payload = self._get_monitoring_data(
                    players,
                    active_name=active_name,
                    current_gold=5000,
                )

                self.assertEqual(payload["active_team"], hud_team)
                self.assertEqual(payload["diff"], 400)

    def test_monitoring_active_player_gold_counts_items_but_not_unspent_gold(self):
        roles = ["UTILITY", "TOP", "BOTTOM", "MIDDLE", "JUNGLE"]
        players = self._monitoring_players({
            "ORDER": roles,
            "CHAOS": roles,
        })
        active_player = next(
            player for player in players
            if player["summonerName"] == "ORDER-UTILITY-0"
        )
        active_player["items"] = [{"price": 2500, "count": 1}]

        payload = self._get_monitoring_data(
            players,
            current_gold=9000,
        )

        active_gold = next(
            player["gold"] for player in payload["blue"]
            if player["name"] == "ORDER-UTILITY-0"
        )
        self.assertEqual(active_gold, 2500)
        self.assertEqual(payload["blue_total"], 2500)

    def test_monitoring_pairs_mirrored_roles_and_calculates_each_gap_for_active_team(self):
        roles = ["UTILITY", "TOP", "BOTTOM", "MIDDLE", "JUNGLE"]
        players = self._monitoring_players({
            "ORDER": roles,
            "CHAOS": roles,
        })
        next(player for player in players if player["summonerName"] == "ORDER-TOP-1")["items"] = [
            {"price": 2500, "count": 1},
        ]
        next(player for player in players if player["summonerName"] == "CHAOS-TOP-1")["items"] = [
            {"price": 1000, "count": 1},
        ]

        payload = self._get_monitoring_data(players, active_name="CHAOS-UTILITY-0")

        self.assertTrue(payload["roles_mirrored"])
        self.assertEqual(payload["diff"], -1500)
        self.assertEqual(payload["role_diffs"][0], {"role": "top", "diff": -1500})

    def test_monitoring_spell_payload_includes_data_dragon_icon_urls(self):
        roles = ["UTILITY", "TOP", "BOTTOM", "MIDDLE", "JUNGLE"]
        players = self._monitoring_players({
            "ORDER": roles,
            "CHAOS": roles,
        })
        players[1]["summonerSpells"] = {
            "summonerSpellOne": {"displayName": "Flash", "id": 4},
            "summonerSpellTwo": {"displayName": "Ignite", "id": 14},
        }

        payload = self._get_monitoring_data(players)

        self.assertEqual(payload["blue"][0]["spells"], [
            {
                "name": "Flash",
                "id": 4,
                "icon": "https://ddragon.leagueoflegends.com/cdn/test-version/img/spell/SummonerFlash.png",
            },
            {
                "name": "Ignite",
                "id": 14,
                "icon": "https://ddragon.leagueoflegends.com/cdn/test-version/img/spell/SummonerDot.png",
            },
        ])

    def test_monitoring_spell_icons_cover_localized_and_raw_spell_names(self):
        spell_names = {
            "Purification": "SummonerBoost.png",
            "Fatigue": "SummonerExhaust.png",
            "Saut éclair": "SummonerFlash.png",
            "Fantôme": "SummonerHaste.png",
            "Soins": "SummonerHeal.png",
            "SummonerSmite": "SummonerSmite.png",
            "Téléportation": "SummonerTeleport.png",
            "Clarté": "SummonerMana.png",
            "Embrasement": "SummonerDot.png",
            "Barrière": "SummonerBarrier.png",
            "Marque": "SummonerSnowball.png",
        }

        with patch.object(hud_monitor, "MASTERY_DD_VERSION", "test-version"):
            for spell_name, image in spell_names.items():
                with self.subTest(spell=spell_name):
                    icon = hud_monitor._monitoring_spell_icon({
                        "displayName": spell_name,
                        "rawDisplayName": spell_name,
                    })

                    self.assertEqual(
                        icon,
                        f"https://ddragon.leagueoflegends.com/cdn/test-version/img/spell/{image}",
                    )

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
        ranked_games_response = self.client.get(
            "/history/api/games?account=101&mode_group=ranked"
        )
        normal_games_response = self.client.get(
            "/history/api/games?account=101&mode_group=normal"
        )
        invalid_mode_group_response = self.client.get(
            "/history/api/games?account=101&mode_group=unknown"
        )
        stats_response = self.client.get("/history/api/stats?account=101")
        record_response = self.client.get(
            "/history/api/account-record?account=101&days=7&mode=aram"
        )

        self.assertEqual(games_response.status_code, 200)
        self.assertEqual(ranked_games_response.status_code, 200)
        self.assertEqual(ranked_games_response.get_json()["total"], 1)
        self.assertEqual(normal_games_response.get_json()["total"], 0)
        self.assertEqual(invalid_mode_group_response.status_code, 400)
        game_data = games_response.get_json()
        self.assertEqual(game_data["total"], 1)
        self.assertEqual(
            game_data["record"],
            {"games": 1, "wins": 1, "losses": 0, "winRate": 100.0},
        )
        self.assertEqual(len(game_data["games"][0]["players"]), 2)
        self.assertEqual(game_data["games"][0]["championName"], "Caitlyn")
        self.assertEqual(game_data["games"][0]["players"][0]["championName"], "Caitlyn")
        self.assertEqual(stats_response.status_code, 200)
        self.assertEqual(stats_response.get_json()["games"], 1)
        self.assertEqual(record_response.status_code, 200)
        self.assertEqual(
            (record_response.get_json()["games"],
             record_response.get_json()["wins"],
             record_response.get_json()["losses"]),
            (1176, 615, 561),
        )
        ranked_segments = record_response.get_json()["rankedSegments"]
        self.assertEqual(len(ranked_segments), 1)
        self.assertEqual(ranked_segments[0]["modeKey"], "ranked_solo")

    def test_history_champion_and_augment_statistics_routes(self):
        payload = game_payload()
        payload["gameId"] = 987655
        payload["queueId"] = 2400
        payload["gameMode"] = "KIWI"
        payload["teams"][0]["players"][0]["stats"]["playerAugment1"] = 1001
        match_history_service.save_end_game_stats(payload)

        with patch.object(hud_monitor, "MASTERY_CHAMP_NAMES", {67: "Caitlyn"}):
            with patch.object(hud_monitor, "MASTERY_CHAMP_IMAGES", {67: "Caitlyn.png"}):
                champion_response = self.client.get(
                    "/history/api/stats/champions?account=101&mode=aram_chaos"
                )
                augment_response = self.client.get(
                    "/history/api/stats/augments?account=101"
                )

        self.assertEqual(champion_response.status_code, 200)
        champion = champion_response.get_json()["champions"][0]
        self.assertEqual((champion["championId"], champion["name"]), (67, "Caitlyn"))
        self.assertTrue(champion["image"].endswith("/Caitlyn.png"))
        self.assertEqual(augment_response.status_code, 200)
        augment = augment_response.get_json()["augments"][0]
        self.assertEqual((augment["augmentId"], augment["games"]), (1001, 1))
        self.assertEqual(augment["champions"][0]["name"], "Caitlyn")

    def test_history_api_filters_by_local_champion_and_exposes_catalog(self):
        payload = game_payload()
        payload["gameId"] = 987655
        payload["teams"][0]["players"][0]["championId"] = 22
        match_history_service.save_end_game_stats(payload)

        with patch.object(hud_monitor, "MASTERY_CHAMP_NAMES", {67: "Caitlyn", 22: "Ashe"}):
            with patch.object(
                hud_monitor,
                "MASTERY_CHAMP_IMAGES",
                {67: "Caitlyn.png", 22: "Ashe.png"},
            ):
                catalog_response = self.client.get("/history/api/champions")

        games_response = self.client.get(
            "/history/api/games?account=101&champion_id=22"
        )
        invalid_response = self.client.get(
            "/history/api/games?account=101&champion_id=invalid"
        )

        self.assertEqual(catalog_response.status_code, 200)
        self.assertEqual(
            [champion["name"] for champion in catalog_response.get_json()["champions"]],
            ["Ashe", "Caitlyn"],
        )
        self.assertEqual(
            catalog_response.get_json()["champions"][0]["image"].rsplit("/", 1)[-1],
            "Ashe.png",
        )
        self.assertEqual(games_response.status_code, 200)
        self.assertEqual(games_response.get_json()["total"], 1)
        self.assertEqual(games_response.get_json()["games"][0]["local_champion_id"], 22)
        self.assertEqual(invalid_response.status_code, 400)

    def test_history_player_catalog_and_filter_require_all_selected_players(self):
        solo_friend = game_payload()
        solo_friend["gameId"] = 987655
        solo_friend["teams"][0]["players"][1].update({
            "summonerId": 103,
            "summonerName": "SoloFriend",
            "gameName": "SoloFriend",
            "tagLine": "EUW",
        })
        match_history_service.save_end_game_stats(solo_friend)

        both_friends = game_payload()
        both_friends["gameId"] = 987656
        both_friends["teams"][0]["players"].append({
            "summonerId": 103,
            "summonerName": "SoloFriend",
            "gameName": "SoloFriend",
            "tagLine": "EUW",
            "championId": 22,
            "items": [],
            "stats": {},
        })
        match_history_service.save_end_game_stats(both_friends)

        another_both = game_payload()
        another_both["gameId"] = 987657
        another_both["teams"][0]["players"].append({
            "summonerId": 103,
            "summonerName": "SoloFriend",
            "gameName": "SoloFriend",
            "tagLine": "EUW",
            "championId": 22,
            "items": [],
            "stats": {},
        })
        match_history_service.save_end_game_stats(another_both)

        name_collision = game_payload()
        name_collision["gameId"] = 987658
        name_collision["teams"][0]["players"].append({
            "summonerId": 104,
            "summonerName": "SoloFriend",
            "gameName": "DifferentFriend",
            "tagLine": "EUW",
            "championId": 22,
            "items": [],
            "stats": {},
        })
        match_history_service.save_end_game_stats(name_collision)

        custom_game = game_payload()
        custom_game["gameId"] = 987659
        custom_game["gameType"] = "CUSTOM_GAME"
        custom_game["teams"][0]["players"][1].update({
            "summonerId": 105,
            "summonerName": "CustomFriend",
            "gameName": "CustomFriend",
            "tagLine": "EUW",
        })
        match_history_service.save_end_game_stats(custom_game)

        practice_game = game_payload()
        practice_game["gameId"] = 987660
        practice_game["gameMode"] = "PRACTICETOOL"
        practice_game["queueType"] = None
        practice_game["queueId"] = 0
        practice_game["teams"][0]["players"][1].update({
            "summonerId": 106,
            "summonerName": "PracticeFriend",
            "gameName": "PracticeFriend",
            "tagLine": "EUW",
        })
        match_history_service.save_end_game_stats(practice_game)

        bot_game = game_payload()
        bot_game["gameId"] = 987661
        bot_game["teams"][0]["players"][1].update({
            "summonerId": 107,
            "summonerName": "BotFriend",
            "gameName": "BotFriend",
            "tagLine": "EUW",
            "isBot": True,
        })
        match_history_service.save_end_game_stats(bot_game)

        nickname_only_game = game_payload()
        nickname_only_game["gameId"] = 987662
        nickname_only = nickname_only_game["teams"][0]["players"][1]
        nickname_only.pop("summonerId")
        nickname_only["summonerName"] = "NicknameOnly"
        nickname_only.pop("gameName", None)
        nickname_only.pop("tagLine", None)
        match_history_service.save_end_game_stats(nickname_only_game)

        identity_only_game = game_payload()
        identity_only_game["gameId"] = 987663
        identity_only = identity_only_game["teams"][0]["players"][1]
        identity_only.pop("summonerId")
        identity_only.pop("summonerName")
        identity_only.pop("gameName", None)
        identity_only.pop("tagLine", None)
        identity_only["puuid"] = "identity-without-nickname"
        match_history_service.save_end_game_stats(identity_only_game)

        catalog_response = self.client.get("/history/api/players?account=101")
        catalog = catalog_response.get_json()
        enemy = next(player for player in catalog["players"] if player["name"] == "EnemyCarry#EUW")
        friend = next(player for player in catalog["players"] if player["name"] == "SoloFriend#EUW")
        games_response = self.client.get(
            "/history/api/games",
            query_string={
                "account": "101",
                "player": [enemy["playerKey"], friend["playerKey"]],
                "limit": "1",
                "offset": "1",
            },
        )
        too_many_response = self.client.get(
            "/history/api/games",
            query_string={
                "account": "101",
                "player": [enemy["playerKey"]] * 5,
            },
        )

        self.assertEqual(catalog_response.status_code, 200)
        self.assertEqual(len(catalog["topPlayers"]), 3)
        self.assertEqual(enemy["gamesPlayed"], 4)
        self.assertEqual(friend["gamesPlayed"], 3)
        self.assertNotIn("LocalSummoner", [player["name"] for player in catalog["players"]])
        suggested_names = [player["name"] for player in catalog["players"]]
        self.assertNotIn("CustomFriend#EUW", suggested_names)
        self.assertNotIn("PracticeFriend#EUW", suggested_names)
        self.assertNotIn("BotFriend#EUW", suggested_names)
        self.assertNotIn("NicknameOnly", suggested_names)
        self.assertNotIn("identity-without-nickname", suggested_names)
        self.assertEqual(games_response.status_code, 200)
        games = games_response.get_json()
        self.assertEqual(games["total"], 2)
        self.assertEqual(len(games["games"]), 1)
        self.assertEqual(games["games"][0]["game_id"], "987656")
        self.assertEqual(too_many_response.status_code, 400)

    def test_history_api_accepts_inclusive_custom_date_filters(self):
        played_date = match_history_service.list_history_games(
            account_key="101",
        )["games"][0]["played_at"][:10]
        ranked_segment = match_history_service.get_history_ranked_segments(
            "101",
        )[0]
        games_response = self.client.get(
            f"/history/api/games?account=101&start_date={played_date}&end_date={played_date}"
        )
        stats_response = self.client.get(
            f"/history/api/stats?account=101&start_date={played_date}&end_date={played_date}"
        )
        invalid_response = self.client.get(
            "/history/api/games?account=101&start_date=not-a-date"
        )
        segment_response = self.client.get(
            f"/history/api/games?account=101&segment_id={ranked_segment['id']}"
        )

        self.assertEqual(games_response.status_code, 200)
        self.assertEqual(games_response.get_json()["total"], 1)
        self.assertEqual(stats_response.status_code, 200)
        self.assertEqual(stats_response.get_json()["games"], 1)
        self.assertEqual(invalid_response.status_code, 400)
        self.assertEqual(segment_response.status_code, 200)
        self.assertEqual(segment_response.get_json()["total"], 1)

    def test_history_api_recalculates_only_the_selected_local_match(self):
        payload = game_payload()
        payload.update({
            "gameId": 987655,
            "gameMode": "KIWI",
            "queueId": None,
            "queueType": None,
            "ranked": False,
            "experienceEarned": 0,
            "localPlayer": {
                "summonerId": 101,
                "championId": 498,
                "teamId": 100,
            },
        })
        local_team_players = payload["teams"][0]["players"]
        local_team_players[0].pop("summonerId")
        local_team_players[0]["championId"] = 55
        local_team_players[1].pop("summonerId")
        local_team_players[1]["summonerName"] = "StikyTheGolden"
        local_team_players[1]["championId"] = 498
        local_team_players[1]["experienceEarned"] = 30
        match_history_service.save_end_game_stats(payload)

        connection = sqlite3.connect(match_history_service.HISTORY_DB_PATH)
        target_id = connection.execute(
            "SELECT id FROM history_matches WHERE game_id = ?",
            ("987655",),
        ).fetchone()[0]
        other_id = connection.execute(
            "SELECT id FROM history_matches WHERE game_id = ?",
            ("987654",),
        ).fetchone()[0]
        connection.execute(
            """
            UPDATE history_matches
            SET mode_key = 'kiwi', mode_label = 'Kiwi', local_champion_id = 55,
                mastery_points_gained = 467
            WHERE id = ?
            """,
            (target_id,),
        )
        connection.execute(
            """
            UPDATE history_matches
            SET mode_key = 'kiwi', mode_label = 'Kiwi', local_champion_id = 22
            WHERE id = ?
            """,
            (other_id,),
        )
        connection.execute(
            "UPDATE history_players SET champion_id = 55 WHERE match_id = ? AND player_index = 1",
            (target_id,),
        )
        connection.commit()
        connection.close()

        with patch.object(hud_monitor, "start_match_rank_capture") as start_capture:
            repair_response = self.client.post(
                f"/history/api/games/{target_id}/repair?account=101"
            )
        history_response = self.client.get("/history/api/games?account=101")

        self.assertEqual(repair_response.status_code, 200)
        self.assertTrue(repair_response.get_json()["repaired"])
        self.assertTrue(repair_response.get_json()["rank_enrichment_queued"])
        self.assertTrue(repair_response.get_json()["mastery_points_available"])
        self.assertTrue(repair_response.get_json()["account_xp_available"])
        start_capture.assert_called_once_with(
            "101",
            "987655",
            rank_source="current",
        )
        games = {
            str(game["id"]): game
            for game in history_response.get_json()["games"]
        }
        repaired = games[str(target_id)]
        untouched = games[str(other_id)]
        self.assertEqual(repaired["mode_key"], "aram_chaos")
        self.assertEqual(repaired["local_champion_id"], 498)
        self.assertEqual(repaired["account_xp_gained"], 30)
        self.assertEqual(repaired["mastery_points_gained"], 467)
        self.assertTrue(repaired["players"][1]["is_local"])
        self.assertEqual(untouched["mode_key"], "kiwi")
        self.assertEqual(untouched["local_champion_id"], 22)

    def test_imported_client_match_can_be_recalculated_from_its_saved_snapshot(self):
        account = {
            "summonerId": 101,
            "puuid": "local-puuid",
            "gameName": "StikyTheGolden",
            "tagLine": "EUW",
        }
        imported_record = {
            "gameId": 987655,
            "gameCreation": 1797385385535,
            "gameDuration": 1200,
            "gameMode": "KIWI",
            "gameType": "MATCHED_GAME",
            "queueId": 2400,
            "teams": [
                {"teamId": 100, "win": "Fail"},
                {"teamId": 200, "win": "Win"},
            ],
            "participantIdentities": [
                {
                    "participantId": 1,
                    "player": {
                        "summonerId": 101,
                        "puuid": "local-puuid",
                        "summonerName": "StikyTheGolden",
                    },
                },
                {
                    "participantId": 2,
                    "player": {
                        "summonerId": 102,
                        "puuid": "other-puuid",
                        "summonerName": "LonnyLort",
                    },
                },
            ],
            "participants": [
                {
                    "participantId": 1,
                    "teamId": 100,
                    "championId": 498,
                    "stats": {
                        "kills": 5,
                        "deaths": 16,
                        "assists": 20,
                        "goldEarned": 17500,
                    },
                },
                {
                    "participantId": 2,
                    "teamId": 200,
                    "championId": 22,
                    "stats": {
                        "kills": 6,
                        "deaths": 16,
                        "assists": 23,
                        "goldEarned": 16900,
                    },
                },
            ],
        }
        imported_record["participantIdentities"] = imported_record["participantIdentities"][:1]
        imported_record["participants"] = imported_record["participants"][:1]
        match_history_service.import_lcu_match_history(
            [imported_record],
            account,
        )
        end_game_stats = {
            "gameId": 987655,
            "summonerId": 101,
            "summonerName": "StikyTheGolden",
            "gameLength": 1200,
            "gameMode": "KIWI",
            "gameType": "MATCHED_GAME",
            "myTeamStatus": "LOSS",
            "teams": [
                {
                    "teamId": 100,
                    "isPlayerTeam": True,
                    "isWinningTeam": False,
                    "players": [
                        {
                            "summonerId": 101,
                            "puuid": "local-puuid",
                            "summonerName": "StikyTheGolden",
                            "championId": 498,
                            "experienceEarned": 30,
                            "stats": {
                                "CHAMPIONS_KILLED": 5,
                                "NUM_DEATHS": 16,
                                "ASSISTS": 20,
                                "GOLD_EARNED": 17500,
                            },
                        }
                    ],
                },
                {
                    "teamId": 200,
                    "isPlayerTeam": False,
                    "isWinningTeam": True,
                    "players": [
                        {
                            "summonerId": 102,
                            "puuid": "other-puuid",
                            "summonerName": "LonnyLort",
                            "championId": 22,
                            "experienceEarned": 20,
                            "stats": {
                                "CHAMPIONS_KILLED": 6,
                                "NUM_DEATHS": 16,
                                "ASSISTS": 23,
                                "GOLD_EARNED": 16900,
                            },
                        }
                    ],
                },
            ],
        }
        match_history_service.save_end_game_stats(end_game_stats)

        connection = sqlite3.connect(match_history_service.HISTORY_DB_PATH)
        game_id = connection.execute(
            "SELECT id FROM history_matches WHERE game_id = ?",
            ("987655",),
        ).fetchone()[0]
        raw_match = json.loads(connection.execute(
            "SELECT match_json FROM history_matches WHERE id = ?",
            (game_id,),
        ).fetchone()[0])
        raw_match.pop("importedSources", None)
        connection.execute(
            "UPDATE history_matches SET match_json = ? WHERE id = ?",
            (json.dumps(raw_match), game_id),
        )
        connection.execute(
            """
            UPDATE history_matches
            SET mode_key = 'kiwi', mode_label = 'Kiwi', local_champion_id = 22,
                account_xp_gained = 0
            WHERE id = ?
            """,
            (game_id,),
        )
        connection.execute(
            "UPDATE history_players SET champion_id = 22 WHERE match_id = ? AND player_index = 0",
            (game_id,),
        )
        connection.commit()
        connection.close()

        with patch.object(hud_monitor, "start_match_rank_capture") as start_capture:
            response = self.client.post(
                f"/history/api/games/{game_id}/repair?account=101"
            )
        games_response = self.client.get("/history/api/games?account=101")
        repaired = games_response.get_json()["games"][0]

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["repaired"])
        self.assertTrue(response.get_json()["rank_enrichment_queued"])
        start_capture.assert_called_once_with(
            "101",
            "987655",
            rank_source="current",
        )
        self.assertEqual(repaired["mode_key"], "aram_chaos")
        self.assertEqual(repaired["local_champion_id"], 498)
        self.assertEqual(repaired["account_xp_gained"], 30)
        self.assertTrue(repaired["is_imported"])
        self.assertTrue(repaired["players"][0]["is_local"])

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
        panel_html = panel_response.get_data(as_text=True)
        self.assertIn("match-history-root", panel_html)
        self.assertIn('id="mh-import-lcu"', panel_html)
        self.assertIn('id="mh-segment"', panel_html)
        self.assertIn('id="mh-start-date"', panel_html)
        self.assertIn('<label for="mh-start-date">Début</label>', panel_html)
        self.assertIn('<label for="mh-end-date">Fin</label>', panel_html)
        self.assertIn('<details class="mh-filter-panel">', panel_html)
        self.assertIn('<details id="mh-player-filter" class="mh-player-filter">', panel_html)
        self.assertIn('fetch(`/history/api/players?', panel_html)
        self.assertLess(panel_html.index('<div class="mh-champion-filter">'), panel_html.index('<div class="mh-mode-legend"'))
        self.assertIn('data-mode-group="ranked"', panel_html)
        self.assertIn('aria-pressed="false"', panel_html)
        self.assertIn('params.set("mode_group", selectedModeGroup)', panel_html)
        self.assertIn('allSegmentsOption.value = "";', panel_html)
        self.assertIn("Recalculer cette partie", panel_html)
        self.assertIn('source === "lcu_history"', panel_html)
        self.assertIn("mh-gold-column strong", panel_html)
        self.assertNotIn("__DD_VERSION__", panel_html)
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
                ) as importer, patch.object(
                    hud_monitor, "start_current_rank_enrichment"
                ) as enrich:
                    response = self.client.post("/history/api/import-lcu")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {
                "account_key": "202",
                "fetched": 21,
                "enrichment_error": None,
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
        enrich.assert_called_once_with(account_key="202", game_ids=list(range(1, 21)))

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
                "descriptionTRA": "<mainText>Gagnez des composants</mainText>",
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
                "description": "Gagnez des composants",
                "image": (
                    "https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/"
                    "global/default/assets/ux/cherry/augments/icons/apexinventor_small.png"
                ),
            },
        )
        self.assertNotIn("1002", response.get_json()["augments"])
        get.assert_called_once_with(hud_monitor._HISTORY_AUGMENT_CATALOG_URL, timeout=10)

    def test_augment_description_api_reads_user_cache_offline(self):
        bundle_path = os.path.join(self.temp_dir.name, "augment_effects_fr.json")
        with open(bundle_path, "w", encoding="utf-8") as file:
            json.dump({"effects": {"1001": "Effet local de test."}}, file)
        with patch.object(hud_monitor, "_HISTORY_AUGMENT_DESCRIPTIONS_PATH", bundle_path):
            with patch.object(hud_monitor.requests, "get") as get:
                response = self.client.get("/history/api/augment-descriptions")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["descriptions"], {"1001": "Effet local de test."})
        self.assertIsNone(payload["descriptionError"])
        self.assertEqual(response.headers["Cache-Control"], "public, max-age=86400")
        get.assert_not_called()

    def test_augment_description_api_imports_and_caches_missing_data(self):
        bundle_path = os.path.join(self.temp_dir.name, "augment_effects_fr.json")
        with patch.object(hud_monitor, "_HISTORY_AUGMENT_DESCRIPTIONS_PATH", bundle_path):
            with patch.object(
                hud_monitor,
                "download_augment_descriptions",
                return_value={"1001": "Effet importé."},
            ) as importer:
                response = self.client.get("/history/api/augment-descriptions")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["descriptions"], {"1001": "Effet importé."})
        self.assertTrue(os.path.isfile(bundle_path))
        with open(bundle_path, "r", encoding="utf-8") as file:
            self.assertEqual(json.load(file)["effects"], {"1001": "Effet importé."})
        importer.assert_called_once_with()

    def test_augment_description_api_reports_missing_cache_when_import_fails(self):
        bundle_path = os.path.join(self.temp_dir.name, "missing_augment_effects.json")
        with patch.object(hud_monitor, "_HISTORY_AUGMENT_DESCRIPTIONS_PATH", bundle_path):
            with patch.object(
                hud_monitor,
                "download_augment_descriptions",
                side_effect=requests.Timeout("metadata timeout"),
            ):
                response = self.client.get("/history/api/augment-descriptions")

        payload = response.get_json()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload["descriptions"], {})
        self.assertIn("Impossible d’importer les effets", payload["descriptionError"])
        self.assertEqual(response.headers["Cache-Control"], "no-store")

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
