import os
import sqlite3
import tempfile
import unittest
from datetime import datetime
from unittest.mock import patch

import match_history_service
import mastery_service


def game_payload():
    return {
        "gameId": 987654,
        "summonerId": 101,
        "accountId": 202,
        "summonerName": "LocalSummoner",
        "gameCreation": 1797385385535,
        "gameLength": 1200,
        "gameMode": "CLASSIC",
        "gameType": "MATCHED_GAME",
        "queueType": "RANKED_SOLO_5x5",
        "queueId": 420,
        "ranked": True,
        "myTeamStatus": "WIN",
        "roomPassword": "must-not-be-persisted",
        "teams": [
            {
                "teamId": 100,
                "isPlayerTeam": True,
                "isWinningTeam": True,
                "players": [
                    {
                        "summonerId": 101,
                        "summonerName": "LocalSummoner",
                        "wins": 615,
                        "losses": 561,
                        "championId": 67,
                        "detectedTeamPosition": "BOTTOM",
                        "profileIconId": 123,
                        "level": 18,
                        "items": [3031, 3036, 3006],
                        "spell1Id": 4,
                        "spell2Id": 7,
                        "stats": {
                            "CHAMPIONS_KILLED": 8,
                            "NUM_DEATHS": 3,
                            "ASSISTS": 11,
                            "TOTAL_DAMAGE_DEALT_TO_CHAMPIONS": 12300,
                            "GOLD_EARNED": 15000,
                            "MINIONS_KILLED": 100,
                            "NEUTRAL_MINIONS_KILLED": 20,
                            "playerAugment1": "example-augment",
                        },
                    },
                    {
                        "summonerId": 102,
                        "summonerName": "EnemyCarry#EUW",
                        "gameName": "EnemyCarry",
                        "tagLine": "EUW",
                        "championId": 22,
                        "detectedTeamPosition": "BOTTOM",
                        "items": [3031],
                        "stats": {
                            "CHAMPIONS_KILLED": 4,
                            "NUM_DEATHS": 6,
                            "ASSISTS": 3,
                            "TOTAL_DAMAGE_DEALT_TO_CHAMPIONS": 16000,
                            "GOLD_EARNED": 13000,
                            "MINIONS_KILLED": 140,
                            "NEUTRAL_MINIONS_KILLED": 4,
                        },
                    },
                ],
            },
            {
                "teamId": 200,
                "isPlayerTeam": False,
                "isWinningTeam": False,
                "players": [],
            },
        ],
    }


class MatchHistoryNormalizationTests(unittest.TestCase):
    def test_extracts_player_stats_mode_rank_mastery_and_retains_advanced_fields(self):
        rank_before = {
            "queueMap": {
                "RANKED_SOLO_5X5": {
                    "tier": "SILVER",
                    "division": "III",
                    "leaguePoints": 45,
                }
            }
        }
        rank_after = {
            "queueMap": {
                "RANKED_SOLO_5X5": {
                    "tier": "SILVER",
                    "division": "III",
                    "leaguePoints": 62,
                }
            }
        }
        mastery_update = {
            "available": True,
            "gameId": 987654,
            "championId": 67,
            "championPointsGained": 230,
        }

        match = match_history_service.normalize_end_game_stats(
            game_payload(),
            captured_at="2026-12-16T00:00:00+00:00",
            rank_before=rank_before,
            rank_after=rank_after,
            mastery_update=mastery_update,
        )

        self.assertEqual(match["account_key"], "101")
        self.assertEqual(match["account_name"], "LocalSummoner")
        self.assertEqual(match["mode_key"], "ranked_solo")
        self.assertEqual(match["mode_wins"], 615)
        self.assertEqual(match["mode_losses"], 561)
        self.assertEqual(match["result"], "WIN")
        self.assertEqual(match["local_role"], "BOTTOM")
        self.assertEqual(match["local_kills"], 8)
        self.assertEqual(match["lp_delta"], 17)
        self.assertEqual(match["mastery_points_gained"], 230)
        self.assertEqual(match["players"][0]["total_damage"], 12300)
        self.assertEqual(match["players"][0]["damage_per_minute"], 615)
        self.assertEqual(match["players"][0]["gold_per_minute"], 750)
        self.assertEqual(match["players"][0]["cs"], 120)
        self.assertEqual(match["players"][0]["stats"]["playerAugment1"], "example-augment")
        self.assertEqual(match["players"][1]["riot_id"], "EnemyCarry#EUW")
        self.assertNotIn("roomPassword", match["match"])

    def test_does_not_infer_lp_across_rank_division_changes_or_estimated_mastery(self):
        payload = game_payload()
        rank_before = {
            "queueMap": {
                "RANKED_SOLO_5X5": {
                    "tier": "SILVER",
                    "division": "I",
                    "leaguePoints": 92,
                }
            }
        }
        rank_after = {
            "queueMap": {
                "RANKED_SOLO_5X5": {
                    "tier": "GOLD",
                    "division": "IV",
                    "leaguePoints": 10,
                }
            }
        }

        match = match_history_service.normalize_end_game_stats(
            payload,
            rank_before=rank_before,
            rank_after=rank_after,
            mastery_update={
                "available": True,
                "isEstimated": True,
                "gameId": 987654,
                "championId": 67,
                "championPointsGained": 230,
            },
        )

        self.assertIsNone(match["lp_delta"])
        self.assertIsNone(match["mastery_points_gained"])

    def test_missing_optional_stats_are_kept_as_unavailable(self):
        payload = {
            "gameId": 7,
            "summonerId": 1,
            "gameMode": "ARAM",
            "teams": [
                {
                    "teamId": 100,
                    "isPlayerTeam": True,
                    "isWinningTeam": False,
                    "players": [
                        {
                            "summonerId": 1,
                            "championId": 22,
                            "detectedTeamPosition": "BOTTOM",
                            "stats": {},
                        }
                    ],
                }
            ],
        }

        match = match_history_service.normalize_end_game_stats(payload)

        self.assertEqual(match["mode_key"], "aram")
        self.assertEqual(match["result"], "LOSS")
        self.assertIsNone(match["game_length_seconds"])
        self.assertIsNone(match["players"][0]["total_damage"])
        self.assertIsNone(match["players"][0]["damage_per_minute"])
        self.assertIsNone(match["players"][0]["cs"])

    def test_common_league_queue_ids_are_tagged_by_mode(self):
        expected_modes = {
            400: "normal_draft",
            420: "ranked_solo",
            430: "normal_blind",
            440: "ranked_flex",
            450: "aram",
            490: "quickplay",
            1700: "arena",
            2400: "aram_chaos",
            3140: "practice_tool",
        }
        for queue_id, expected_mode in expected_modes.items():
            with self.subTest(queue_id=queue_id):
                mode_key, _, _, _ = match_history_service._classify_mode({
                    "queueId": queue_id,
                    "gameMode": "CLASSIC",
                })
                self.assertEqual(mode_key, expected_mode)

    def test_kiwi_game_mode_uses_the_aram_chaos_label_when_queue_metadata_is_missing(self):
        mode_key, mode_label, _, _ = match_history_service._classify_mode({
            "gameMode": "KIWI",
        })

        self.assertEqual(mode_key, "aram_chaos")
        self.assertEqual(mode_label, "ARAM du chaos")

    def test_local_player_champion_and_rewards_come_from_the_local_player_payload(self):
        payload = game_payload()
        payload["experienceEarned"] = 0
        payload["localPlayer"] = {
            "summonerId": 101,
            "championId": 498,
            "teamId": 100,
        }
        team_players = payload["teams"][0]["players"]
        team_players[0].pop("summonerId")
        team_players[0]["championId"] = 55
        team_players[1]["summonerName"] = "StikyTheGolden"
        team_players[1]["championId"] = 498
        team_players[1]["stats"]["CHAMPIONS_KILLED"] = 5
        team_players[1]["experienceEarned"] = 30

        match = match_history_service.normalize_end_game_stats(
            payload,
            mastery_update={
                "available": True,
                "gameId": 987654,
                "championId": 498,
                "championPointsGained": 467,
            },
        )

        self.assertEqual(match["local_champion_id"], 498)
        self.assertEqual(match["local_kills"], 5)
        self.assertEqual(match["account_xp_gained"], 30)
        self.assertEqual(match["mastery_points_gained"], 467)
        self.assertFalse(match["players"][0]["is_local"])
        self.assertTrue(match["players"][1]["is_local"])

    def test_practice_tool_game_mode_uses_the_canonical_queue_label_and_filter_key(self):
        for game_mode in ("PRACTICETOOL", "PRACTICE_TOOL", "Practice Tool"):
            with self.subTest(game_mode=game_mode):
                mode_key, mode_label, _, _ = match_history_service._classify_mode({
                    "gameMode": game_mode,
                })
                self.assertEqual(mode_key, "practice_tool")
                self.assertEqual(mode_label, "Outil d’entraînement")

    def test_game_id_and_account_are_required(self):
        with self.assertRaises(ValueError):
            match_history_service.normalize_end_game_stats({"summonerId": 123})
        with self.assertRaises(ValueError):
            match_history_service.normalize_end_game_stats({"gameId": 123})

    def test_connected_account_fallback_is_used_only_when_end_game_identity_is_missing(self):
        payload = game_payload()
        payload.pop("summonerId")
        payload.pop("accountId")

        match = match_history_service.normalize_end_game_stats(
            payload,
            fallback_account_key=303,
        )
        self.assertEqual(match["account_key"], "303")

        payload["summonerId"] = 101
        match = match_history_service.normalize_end_game_stats(
            payload,
            fallback_account_key=303,
        )
        self.assertEqual(match["account_key"], "101")

    def test_connected_account_fallback_must_be_a_stable_identity(self):
        with self.assertRaisesRegex(ValueError, "identifier le compte"):
            match_history_service.normalize_end_game_stats(
                {"gameId": 123},
                fallback_account_key=None,
            )

    def test_connected_account_puuid_is_added_only_to_local_player_when_missing(self):
        payload = game_payload()
        match = match_history_service.normalize_end_game_stats(
            payload,
            fallback_account_puuid="connected-account-puuid",
            fallback_account_riot_id="Connected#EUW",
        )

        self.assertEqual(match["players"][0]["puuid"], "connected-account-puuid")
        self.assertEqual(match["players"][0]["riot_id"], "Connected#EUW")
        self.assertIsNone(match["players"][1]["puuid"])
        self.assertEqual(match["players"][1]["riot_id"], "EnemyCarry#EUW")

        payload["teams"][0]["players"][0]["puuid"] = "player-puuid"
        payload["teams"][0]["players"][0]["riotId"] = "Existing#EUW"
        match = match_history_service.normalize_end_game_stats(
            payload,
            fallback_account_puuid="connected-account-puuid",
            fallback_account_riot_id="Connected#EUW",
        )
        self.assertEqual(match["players"][0]["puuid"], "player-puuid")
        self.assertEqual(match["players"][0]["riot_id"], "Existing#EUW")

    def test_invalid_champion_name_is_treated_as_missing(self):
        payload = game_payload()
        payload["teams"][0]["players"][0]["championName"] = "Invalid"

        match = match_history_service.normalize_end_game_stats(payload)

        self.assertIsNone(match["local_champion_name"])
        self.assertIsNone(match["players"][0]["champion_name"])

    def test_invalid_role_is_treated_as_missing(self):
        payload = game_payload()
        payload["teams"][0]["players"][0]["detectedTeamPosition"] = "Invalid"

        match = match_history_service.normalize_end_game_stats(payload)

        self.assertIsNone(match["local_role"])
        self.assertIsNone(match["players"][0]["role"])

    def test_normalizes_lcu_match_history_for_exact_connected_account(self):
        account = {
            "summonerId": 101,
            "puuid": "local-puuid",
            "gameName": "LocalSummoner",
            "tagLine": "EUW",
        }
        record = {
            "gameId": 987654,
            "gameCreation": 1797385385535,
            "gameDuration": 1200,
            "gameMode": "CLASSIC",
            "gameType": "MATCHED_GAME",
            "queueId": 420,
            "teams": [
                {"teamId": 100, "win": "Win"},
                {"teamId": 200, "win": "Fail"},
            ],
            "participantIdentities": [
                {
                    "participantId": 1,
                    "player": {
                        "summonerId": 101,
                        "puuid": "local-puuid",
                        "summonerName": "LocalSummoner",
                        "gameName": "LocalSummoner",
                        "tagLine": "EUW",
                    },
                },
                {
                    "participantId": 2,
                    "player": {
                        "summonerId": 102,
                        "puuid": "opponent-puuid",
                        "summonerName": "Opponent",
                        "gameName": "Opponent",
                        "tagLine": "EUW",
                    },
                },
            ],
            "participants": [
                {
                    "participantId": 1,
                    "teamId": 100,
                    "championId": 67,
                    "spell1Id": 4,
                    "spell2Id": 7,
                    "timeline": {"lane": "BOTTOM"},
                    "stats": {
                        "champLevel": 18,
                        "kills": 8,
                        "deaths": 3,
                        "assists": 11,
                        "totalDamageDealtToChampions": 12300,
                        "goldEarned": 15000,
                        "totalMinionsKilled": 100,
                        "neutralMinionsKilled": 20,
                        "item0": 3031,
                        "item1": 3036,
                        "item2": 0,
                        "playerAugment1": "example-augment",
                    },
                },
                {
                    "participantId": 2,
                    "teamId": 200,
                    "championId": 22,
                    "stats": {"kills": 4, "deaths": 6, "assists": 3},
                },
            ],
        }

        match = match_history_service.normalize_lcu_history_match(record, account)

        self.assertEqual(match["account_key"], "101")
        self.assertEqual(match["source_key"], "lcu_history")
        self.assertTrue(match["is_imported"])
        self.assertEqual(match["result"], "WIN")
        self.assertEqual(match["mode_key"], "ranked_solo")
        self.assertEqual(match["local_champion_id"], 67)
        self.assertEqual(match["local_role"], "BOTTOM")
        self.assertEqual(match["local_total_damage"], 12300)
        self.assertEqual(match["local_gold_earned"], 15000)
        self.assertEqual(match["local_cs"], 120)
        self.assertEqual(match["players"][0]["items"], [3031, 3036])
        self.assertEqual(match["players"][0]["riot_id"], "LocalSummoner#EUW")
        self.assertEqual(match["players"][1]["puuid"], "opponent-puuid")
        self.assertEqual(match["players"][1]["riot_id"], "Opponent#EUW")
        self.assertTrue(match["players"][0]["raw"]["is_local"])
        self.assertIn("playerAugment1", match["players"][0]["stats"])

    def test_lcu_match_history_requires_exact_account_match(self):
        record = {
            "gameId": 5,
            "gameCreation": 1797385385535,
            "participants": [{"participantId": 1, "teamId": 100}],
            "participantIdentities": [
                {"participantId": 1, "player": {"summonerId": 999}}
            ],
        }
        with self.assertRaisesRegex(ValueError, "ne contient pas le compte"):
            match_history_service.normalize_lcu_history_match(
                record,
                {"summonerId": 101},
            )


class MatchHistoryStorageTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "history.sqlite3")

    def tearDown(self):
        self.temp_dir.cleanup()

    def _save_ranked_match(
        self,
        game_id,
        mode_key,
        wins,
        losses,
        played_at,
        rank=None,
        result="WIN",
    ):
        payload = game_payload()
        queue_type, queue_id = {
            "ranked_solo": ("RANKED_SOLO_5X5", 420),
            "ranked_flex": ("RANKED_FLEX_SR", 440),
        }[mode_key]
        payload.update({
            "gameId": game_id,
            "gameCreation": int(datetime.fromisoformat(played_at).timestamp() * 1000),
            "queueType": queue_type,
            "queueId": queue_id,
            "ranked": True,
            "myTeamStatus": result,
        })
        local_player = payload["teams"][0]["players"][0]
        local_player["wins"] = wins
        local_player["losses"] = losses
        payload["teams"][0]["isWinningTeam"] = result == "WIN"
        payload["teams"][1]["isWinningTeam"] = result != "WIN"
        rank_after = None
        if rank:
            rank_after = {
                "queueMap": {
                    queue_type: {
                        "tier": rank,
                        "division": "II",
                        "leaguePoints": 45,
                    }
                }
            }
        return match_history_service.save_end_game_stats(
            payload,
            captured_at=played_at,
            rank_after=rank_after,
            db_path=self.db_path,
        )

    def _save_aram_match(self, game_id, played_at):
        payload = game_payload()
        payload.update({
            "gameId": game_id,
            "gameCreation": int(datetime.fromisoformat(played_at).timestamp() * 1000),
            "queueType": "ARAM",
            "queueId": 450,
            "gameMode": "ARAM",
            "ranked": False,
        })
        return match_history_service.save_end_game_stats(
            payload,
            captured_at=played_at,
            db_path=self.db_path,
        )

    def test_ranked_segments_detect_missed_games_and_retain_last_known_ranks(self):
        self._save_ranked_match(
            1001, "ranked_solo", 20, 10, "2025-01-02T12:00:00+00:00", "SILVER"
        )
        self._save_ranked_match(
            1002, "ranked_solo", 21, 10, "2025-01-05T12:00:00+00:00"
        )
        self._save_ranked_match(
            1003, "ranked_flex", 7, 3, "2025-01-06T12:00:00+00:00", "GOLD"
        )
        self._save_ranked_match(
            1004, "ranked_solo", 2, 1, "2025-06-02T12:00:00+00:00", "GOLD"
        )
        self._save_ranked_match(
            1005, "ranked_solo", 2, 3, "2025-06-04T12:00:00+00:00"
        )

        segments = match_history_service.get_history_ranked_segments(
            "101",
            db_path=self.db_path,
        )
        solo_segments = [segment for segment in segments if segment["modeKey"] == "ranked_solo"]
        flex_segments = [segment for segment in segments if segment["modeKey"] == "ranked_flex"]

        self.assertEqual(len(solo_segments), 2)
        self.assertEqual(len(flex_segments), 1)
        latest_solo = solo_segments[0]
        self.assertEqual((latest_solo["wins"], latest_solo["losses"]), (2, 3))
        self.assertEqual(latest_solo["recordedGames"], 2)
        self.assertEqual(latest_solo["finalRank"]["tier"], "GOLD")
        self.assertEqual(latest_solo["finalRankAt"], "2025-06-02T12:00:00+00:00")
        self.assertEqual(solo_segments[1]["finalRank"]["tier"], "SILVER")
        self.assertEqual(solo_segments[1]["finalRankAt"], "2025-01-02T12:00:00+00:00")
        self.assertEqual(flex_segments[0]["finalRank"]["tier"], "GOLD")

    def test_segment_and_custom_date_filters_apply_to_non_ranked_modes(self):
        self._save_ranked_match(
            2001, "ranked_solo", 5, 5, "2025-01-02T12:00:00+00:00"
        )
        self._save_aram_match(2002, "2025-02-10T12:00:00+00:00")
        self._save_ranked_match(
            2003, "ranked_solo", 1, 0, "2025-06-02T12:00:00+00:00"
        )
        self._save_aram_match(2004, "2025-06-10T12:00:00+00:00")
        segments = match_history_service.get_history_ranked_segments(
            "101",
            db_path=self.db_path,
        )
        older_segment = next(
            segment for segment in segments
            if segment["modeKey"] == "ranked_solo" and not segment["isCurrent"]
        )

        segment_games = match_history_service.list_history_games(
            account_key="101",
            mode="aram",
            segment_id=older_segment["id"],
            db_path=self.db_path,
        )
        custom_date_games = match_history_service.list_history_games(
            account_key="101",
            mode="aram",
            start_date="2025-02-10",
            end_date="2025-02-10",
            db_path=self.db_path,
        )
        custom_date_stats = match_history_service.get_history_stats(
            account_key="101",
            start_date="2025-02-10",
            end_date="2025-02-10",
            db_path=self.db_path,
        )

        self.assertEqual(segment_games["total"], 1)
        self.assertEqual(segment_games["games"][0]["game_id"], "2002")
        self.assertEqual(custom_date_games["total"], 1)
        self.assertEqual(custom_date_games["games"][0]["game_id"], "2002")
        self.assertEqual(custom_date_stats["games"], 1)

    def test_mode_group_filter_matches_history_legend_categories(self):
        self._save_ranked_match(
            3001, "ranked_solo", 5, 5, "2025-01-02T12:00:00+00:00"
        )
        self._save_ranked_match(
            3002, "ranked_flex", 5, 5, "2025-01-03T12:00:00+00:00"
        )
        for game_id, queue_id, game_mode in (
            (3003, 400, "CLASSIC"),
            (3004, 450, "ARAM"),
            (3005, 2400, "KIWI"),
            (3006, 1700, "CHERRY"),
            (3007, 700, "CLASSIC"),
        ):
            payload = game_payload()
            payload.update({
                "gameId": game_id,
                "queueId": queue_id,
                "queueType": None,
                "gameMode": game_mode,
                "ranked": False,
            })
            match_history_service.save_end_game_stats(
                payload,
                db_path=self.db_path,
            )

        totals_by_group = {
            group: match_history_service.list_history_games(
                account_key="101",
                mode_group=group,
                db_path=self.db_path,
            )["total"]
            for group in ("ranked", "normal", "aram", "arena", "other")
        }

        self.assertEqual(totals_by_group, {
            "ranked": 2,
            "normal": 1,
            "aram": 2,
            "arena": 1,
            "other": 1,
        })
        intersected_filter = match_history_service.list_history_games(
            account_key="101",
            mode="ranked_solo",
            mode_group="ranked",
            db_path=self.db_path,
        )
        self.assertEqual(intersected_filter["total"], 1)
        with self.assertRaisesRegex(ValueError, "catégorie du mode"):
            match_history_service.list_history_games(
                account_key="101",
                mode_group="unknown",
                db_path=self.db_path,
            )

    def test_champion_filter_applies_before_history_pagination(self):
        games = (
            (4001, 67, "2025-06-01T12:00:00+00:00"),
            (4002, 22, "2025-06-02T12:00:00+00:00"),
            (4003, 67, "2025-06-03T12:00:00+00:00"),
        )
        for game_id, champion_id, played_at in games:
            payload = game_payload()
            payload["gameId"] = game_id
            payload["gameCreation"] = int(datetime.fromisoformat(played_at).timestamp() * 1000)
            payload["teams"][0]["players"][0]["championId"] = champion_id
            if game_id == 4001:
                payload["myTeamStatus"] = "LOSS"
                payload["teams"][0]["isWinningTeam"] = False
                payload["teams"][1]["isWinningTeam"] = True
            match_history_service.save_end_game_stats(
                payload,
                captured_at=played_at,
                db_path=self.db_path,
            )

        first_page = match_history_service.list_history_games(
            account_key="101",
            champion_id=67,
            limit=1,
            offset=0,
            db_path=self.db_path,
        )
        second_page = match_history_service.list_history_games(
            account_key="101",
            champion_id=67,
            limit=1,
            offset=1,
            db_path=self.db_path,
        )

        self.assertEqual(first_page["total"], 2)
        self.assertEqual(second_page["total"], 2)
        self.assertEqual(
            first_page["record"],
            {"games": 2, "wins": 1, "losses": 1, "winRate": 50.0},
        )
        self.assertEqual(second_page["record"], first_page["record"])
        self.assertEqual(first_page["games"][0]["game_id"], "4003")
        self.assertEqual(second_page["games"][0]["game_id"], "4001")
        with self.assertRaisesRegex(ValueError, "champion est invalide"):
            match_history_service.list_history_games(
                account_key="101",
                champion_id="invalid",
                db_path=self.db_path,
            )

    def test_ranked_observation_migration_backfills_existing_end_game_counters(self):
        self._save_ranked_match(
            3001, "ranked_solo", 12, 9, "2025-03-01T12:00:00+00:00"
        )
        connection = sqlite3.connect(self.db_path)
        with connection:
            connection.execute("DELETE FROM history_ranked_observations")
            connection.execute("PRAGMA user_version = 4")
        connection.close()

        match_history_service.initialize_history_database(self.db_path)

        segments = match_history_service.get_history_ranked_segments(
            "101",
            db_path=self.db_path,
        )
        self.assertEqual(len(segments), 1)
        self.assertEqual((segments[0]["wins"], segments[0]["losses"]), (12, 9))

    def test_repair_leaves_unrecorded_progress_unavailable(self):
        match_history_service.save_end_game_stats(
            game_payload(),
            db_path=self.db_path,
        )
        game = match_history_service.list_history_games(
            account_key="101",
            db_path=self.db_path,
        )["games"][0]

        result = match_history_service.repair_history_game(
            game["id"],
            account_key="101",
            db_path=self.db_path,
        )

        self.assertTrue(result["repaired"])
        self.assertFalse(result["mastery_points_available"])
        self.assertFalse(result["account_xp_available"])

    def test_repair_prefers_end_game_snapshot_over_lcu_history(self):
        end_game_payload = game_payload()
        opponent = end_game_payload["teams"][0]["players"][1]
        opponent.pop("gameName")
        opponent.pop("tagLine")
        opponent["summonerName"] = "Opponent"
        match_history_service.save_end_game_stats(
            end_game_payload,
            db_path=self.db_path,
        )
        history_record = {
            "gameId": 987654,
            "gameCreation": 1797385385535,
            "gameDuration": 1200,
            "queueId": 420,
            "gameMode": "CLASSIC",
            "teams": [{"teamId": 100, "win": "Win"}],
            "participantIdentities": [
                {"participantId": 1, "player": {
                    "summonerId": 101, "puuid": "local-puuid",
                    "gameName": "LocalSummoner", "tagLine": "EUW",
                }},
                {"participantId": 2, "player": {
                    "summonerId": 102, "puuid": "opponent-puuid",
                    "gameName": "Opponent", "tagLine": "EUW",
                }},
            ],
            "participants": [
                {
                    "participantId": 1,
                    "teamId": 100,
                    "championId": 67,
                    "stats": {"kills": 8, "deaths": 3, "assists": 11,
                              "totalDamageDealtToChampions": 6000},
                },
                {
                    "participantId": 2,
                    "teamId": 100,
                    "championId": 22,
                    "stats": {"kills": 4, "deaths": 6, "assists": 3},
                },
            ],
        }
        match_history_service.import_lcu_match_history(
            [history_record],
            {
                "summonerId": 101,
                "gameName": "LocalSummoner",
                "tagLine": "EUW",
            },
            db_path=self.db_path,
        )
        game = match_history_service.list_history_games(
            account_key="101",
            db_path=self.db_path,
        )["games"][0]

        match_history_service.repair_history_game(
            game["id"],
            account_key="101",
            db_path=self.db_path,
        )
        repaired = match_history_service.list_history_games(
            account_key="101",
            db_path=self.db_path,
        )["games"][0]

        self.assertEqual(repaired["source_key"], "lcu+lcu_history")
        self.assertEqual(repaired["local_total_damage"], 12300)
        self.assertEqual(repaired["players"][0]["total_damage"], 12300)
        self.assertEqual(repaired["players"][0]["puuid"], "local-puuid")
        self.assertEqual(repaired["players"][1]["puuid"], "opponent-puuid")
        self.assertEqual(repaired["players"][1]["riot_id"], "Opponent#EUW")

    def test_existing_database_migration_adds_rank_snapshot_and_puuid_fields(self):
        connection = sqlite3.connect(self.db_path)
        connection.execute(
            """
            CREATE TABLE history_players (
                id INTEGER PRIMARY KEY,
                match_id INTEGER NOT NULL,
                player_index INTEGER NOT NULL,
                team_id TEXT,
                summoner_id TEXT,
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
                player_json TEXT NOT NULL,
                UNIQUE(match_id, player_index)
            )
            """
        )
        connection.commit()
        connection.close()

        match_history_service.initialize_history_database(self.db_path)

        connection = sqlite3.connect(self.db_path)
        columns = {
            row[1]
            for row in connection.execute("PRAGMA table_info(history_players)")
        }
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        connection.close()
        self.assertTrue({
            "rank_entries_json",
            "rank_source",
            "rank_captured_at",
            "puuid",
        }.issubset(columns))
        self.assertEqual(version, 5)

    def test_rank_backfill_recovers_puuid_from_existing_player_payload(self):
        match_history_service.save_end_game_stats(
            game_payload(),
            db_path=self.db_path,
        )
        connection = sqlite3.connect(self.db_path)
        try:
            connection.execute(
                """
                UPDATE history_players
                SET player_json = ?
                WHERE player_index = 0
                """,
                ('{"identity":{"puuid":"legacy-player-puuid"}}',),
            )
            connection.commit()
        finally:
            connection.close()

        players = match_history_service.get_players_missing_rank_snapshots(
            "101",
            db_path=self.db_path,
        )

        self.assertEqual(players[0]["puuid"], "legacy-player-puuid")

    def test_saves_resolved_player_identity_without_overwriting_existing_ids(self):
        match_history_service.save_end_game_stats(
            game_payload(),
            db_path=self.db_path,
        )
        player = match_history_service.get_match_players_for_rank_capture(
            "101",
            "987654",
            db_path=self.db_path,
        )[1]

        self.assertTrue(match_history_service.save_player_identity_snapshot(
            player["id"],
            puuid="resolved-player-puuid",
            riot_id="Resolved#EUW",
            db_path=self.db_path,
        ))
        match_history_service.save_player_identity_snapshot(
            player["id"],
            puuid="different-puuid",
            riot_id="Different#EUW",
            db_path=self.db_path,
        )

        saved = match_history_service.list_history_games(
            account_key="101",
            db_path=self.db_path,
        )["games"][0]["players"][1]
        self.assertEqual(saved["puuid"], "resolved-player-puuid")
        self.assertEqual(saved["riot_id"], "EnemyCarry#EUW")

    def test_saves_once_and_returns_all_players_without_sensitive_room_password(self):
        payload = game_payload()
        first_save = match_history_service.save_end_game_stats(
            payload,
            captured_at="2026-12-16T00:00:00+00:00",
            db_path=self.db_path,
        )
        duplicate_save = match_history_service.save_end_game_stats(
            payload,
            captured_at="2026-12-16T00:00:01+00:00",
            db_path=self.db_path,
        )
        history = match_history_service.list_history_games(
            account_key="101",
            db_path=self.db_path,
        )

        self.assertTrue(first_save)
        self.assertFalse(duplicate_save)
        self.assertEqual(history["total"], 1)
        self.assertEqual(len(history["games"][0]["players"]), 2)
        self.assertNotIn("roomPassword", history["games"][0]["raw"])
        self.assertIn("playerAugment1", history["games"][0]["players"][0]["stats"])

    def test_saves_end_game_with_connected_account_fallback(self):
        payload = game_payload()
        payload.pop("summonerId")
        payload.pop("accountId")

        saved = match_history_service.save_end_game_stats(
            payload,
            db_path=self.db_path,
            fallback_account_key="303",
        )
        history = match_history_service.list_history_games(
            account_key="303",
            db_path=self.db_path,
        )

        self.assertTrue(saved)
        self.assertEqual(history["total"], 1)

    def test_practice_tool_alias_is_included_in_canonical_mode_filter(self):
        payload = game_payload()
        payload["gameId"] = 987656
        payload["queueId"] = None
        payload["queueType"] = None
        payload["gameMode"] = "PRACTICETOOL"
        match_history_service.save_end_game_stats(payload, db_path=self.db_path)
        connection = sqlite3.connect(self.db_path)
        try:
            connection.execute(
                """
                UPDATE history_matches
                SET mode_key = 'practicetool', mode_label = 'Practicetool'
                WHERE game_id = ?
                """,
                ("987656",),
            )
            connection.commit()
        finally:
            connection.close()

        history = match_history_service.list_history_games(
            account_key="101",
            mode="practice_tool",
            db_path=self.db_path,
        )

        self.assertEqual(history["total"], 1)
        self.assertEqual(history["games"][0]["mode_key"], "practice_tool")
        self.assertEqual(history["games"][0]["mode_label"], "Outil d’entraînement")
        stats = match_history_service.get_history_stats(
            account_key="101",
            mode="practice_tool",
            db_path=self.db_path,
        )
        self.assertEqual(stats["modes"][0]["mode"], "Outil d’entraînement")

    def test_player_ranks_follow_queue_and_team_and_match_averages_ignore_unknowns(self):
        payload = game_payload()
        opponent = payload["teams"][0]["players"].pop()
        payload["teams"][1]["players"].append(opponent)
        match_history_service.save_end_game_stats(payload, db_path=self.db_path)
        players = match_history_service.get_match_players_for_rank_capture(
            "101",
            "987654",
            db_path=self.db_path,
        )
        solo_and_flex = [
            {
                "queueType": "RANKED_SOLO_5x5",
                "queueLabel": "Solo/Duo",
                "tier": "GOLD",
                "division": "II",
                "leaguePoints": 50,
            },
            {
                "queueType": "RANKED_FLEX_SR",
                "queueLabel": "Flex",
                "tier": "PLATINUM",
                "division": "IV",
                "leaguePoints": 10,
            },
        ]
        opponent_ranks = [
            {
                "queueType": "RANKED_SOLO_5x5",
                "queueLabel": "Solo/Duo",
                "tier": "SILVER",
                "division": "I",
                "leaguePoints": 90,
            },
            {
                "queueType": "RANKED_FLEX_SR",
                "queueLabel": "Flex",
                "tier": "DIAMOND",
                "division": "IV",
                "leaguePoints": 20,
            },
        ]
        match_history_service.save_player_rank_snapshot(
            players[0]["id"],
            solo_and_flex,
            "current",
            db_path=self.db_path,
        )
        match_history_service.save_player_rank_snapshot(
            players[1]["id"],
            opponent_ranks,
            "current",
            db_path=self.db_path,
        )

        game = match_history_service.list_history_games(
            account_key="101",
            db_path=self.db_path,
        )["games"][0]

        self.assertEqual(game["players"][0]["display_rank"]["tier"], "GOLD")
        self.assertEqual(game["players"][0]["display_rank"]["division"], "II")
        self.assertEqual(game["players"][1]["display_rank"]["tier"], "SILVER")
        self.assertEqual(game["team_rank_averages"]["100"]["tier"], "GOLD")
        self.assertEqual(game["team_rank_averages"]["200"]["tier"], "SILVER")
        self.assertEqual(game["rank_average"]["tier"], "GOLD")
        self.assertEqual(game["players"][0]["rank_source"], "current")

        self.assertEqual(
            match_history_service._selected_player_rank(game["players"][0], "ranked_flex")["tier"],
            "PLATINUM",
        )
        self.assertEqual(
            match_history_service._selected_player_rank(game["players"][0], "aram")["tier"],
            "PLATINUM",
        )
        self.assertEqual(
            match_history_service._average_player_rank(
                [game["players"][0], {"rank_entries": [], "rank_source": None}],
                "ranked_solo",
            )["tier"],
            "GOLD",
        )

    def test_end_match_rank_replaces_current_rank_but_not_the_reverse(self):
        match_history_service.save_end_game_stats(game_payload(), db_path=self.db_path)
        player = match_history_service.get_match_players_for_rank_capture(
            "101",
            "987654",
            db_path=self.db_path,
        )[0]
        current_rank = [{
            "queueType": "RANKED_SOLO_5x5",
            "queueLabel": "Solo/Duo",
            "tier": "SILVER",
            "division": "IV",
            "leaguePoints": 0,
        }]
        end_match_rank = [{
            "queueType": "RANKED_SOLO_5x5",
            "queueLabel": "Solo/Duo",
            "tier": "GOLD",
            "division": "IV",
            "leaguePoints": 0,
        }]

        self.assertTrue(match_history_service.save_player_rank_snapshot(
            player["id"], current_rank, "current", db_path=self.db_path
        ))
        refreshed_current_rank = [dict(current_rank[0], leaguePoints=5)]
        self.assertTrue(match_history_service.save_player_rank_snapshot(
            player["id"], refreshed_current_rank, "current", db_path=self.db_path
        ))
        refreshed = match_history_service.list_history_games(
            account_key="101",
            db_path=self.db_path,
        )["games"][0]["players"][0]
        self.assertEqual(refreshed["rank_entries"][0]["leaguePoints"], 5)
        self.assertTrue(match_history_service.save_player_rank_snapshot(
            player["id"], end_match_rank, "match_end", db_path=self.db_path
        ))
        self.assertFalse(match_history_service.save_player_rank_snapshot(
            player["id"], current_rank, "current", db_path=self.db_path
        ))
        stored = match_history_service.list_history_games(
            account_key="101",
            db_path=self.db_path,
        )["games"][0]["players"][0]
        self.assertEqual(stored["rank_source"], "match_end")
        self.assertEqual(stored["rank_entries"][0]["tier"], "GOLD")

    def test_statistics_aggregate_match_count_win_rate_and_modes(self):
        win = game_payload()
        loss = game_payload()
        loss["gameId"] = 987655
        loss["myTeamStatus"] = "LOSS"
        match_history_service.save_end_game_stats(win, db_path=self.db_path)
        match_history_service.save_end_game_stats(loss, db_path=self.db_path)

        stats = match_history_service.get_history_stats(
            account_key="101",
            db_path=self.db_path,
        )

        self.assertEqual(stats["games"], 2)
        self.assertEqual(stats["wins"], 1)
        self.assertEqual(stats["losses"], 1)
        self.assertEqual(stats["winRate"], 50.0)
        self.assertEqual(stats["topChampions"][0], {
            "championId": 67,
            "championName": None,
            "games": 2,
            "wins": 1,
            "losses": 1,
            "winRate": 50.0,
        })
        self.assertEqual(stats["modes"][0]["mode"], "Classé · Solo/Duo")

    def test_champion_statistics_return_all_champions_and_filter_by_mode(self):
        first = game_payload()
        second = game_payload()
        second["gameId"] = 987655
        second["queueId"] = 450
        second["gameMode"] = "ARAM"
        second["teams"][0]["players"][0]["championId"] = 22
        match_history_service.save_end_game_stats(first, db_path=self.db_path)
        match_history_service.save_end_game_stats(second, db_path=self.db_path)

        all_champions = match_history_service.get_history_champion_stats(
            account_key="101",
            db_path=self.db_path,
        )
        ranked = match_history_service.get_history_champion_stats(
            account_key="101",
            mode="ranked_solo",
            db_path=self.db_path,
        )

        self.assertEqual(all_champions["games"], 2)
        self.assertEqual(
            {champion["championId"] for champion in all_champions["champions"]},
            {22, 67},
        )
        self.assertEqual(
            [(champion["championId"], champion["games"]) for champion in ranked["champions"]],
            [(67, 1)],
        )

    def test_aram_mayhem_augment_stats_use_local_picks_once_per_game(self):
        def mayhem_game(game_id, champion_id, result, augment_ids):
            payload = game_payload()
            payload["gameId"] = game_id
            payload["queueId"] = 2400
            payload["gameMode"] = "KIWI"
            payload["myTeamStatus"] = result
            local_player = payload["teams"][0]["players"][0]
            local_player["championId"] = champion_id
            local_stats = local_player["stats"]
            local_stats.pop("playerAugment1", None)
            for index, augment_id in enumerate(augment_ids, start=1):
                local_stats[f"playerAugment{index}"] = augment_id
            payload["teams"][0]["players"][1]["stats"]["playerAugment1"] = 1001
            return payload

        match_history_service.save_end_game_stats(
            mayhem_game(987655, 67, "WIN", [1001]),
            db_path=self.db_path,
        )
        match_history_service.save_end_game_stats(
            mayhem_game(987656, 22, "LOSS", [1001, 1001, 1002]),
            db_path=self.db_path,
        )

        stats = match_history_service.get_history_augment_stats(
            account_key="101",
            db_path=self.db_path,
        )
        augments = {item["augmentId"]: item for item in stats["augments"]}

        self.assertEqual(stats["games"], 2)
        self.assertEqual(
            (augments[1001]["games"], augments[1001]["wins"], augments[1001]["losses"]),
            (2, 1, 1),
        )
        self.assertEqual(
            {champion["championId"] for champion in augments[1001]["champions"]},
            {22, 67},
        )
        self.assertEqual(
            (augments[1002]["games"], augments[1002]["wins"], augments[1002]["losses"]),
            (1, 0, 1),
        )

    def test_account_mode_record_uses_latest_snapshots_and_sums_modes(self):
        first_solo = game_payload()
        match_history_service.save_end_game_stats(
            first_solo,
            captured_at="2026-01-01T00:00:00+00:00",
            db_path=self.db_path,
        )

        latest_solo = game_payload()
        latest_solo["gameId"] = 987655
        latest_solo["teams"][0]["players"][0]["wins"] = 616
        match_history_service.save_end_game_stats(
            latest_solo,
            captured_at="2026-01-02T00:00:00+00:00",
            db_path=self.db_path,
        )

        stale_solo = game_payload()
        stale_solo["gameId"] = 987656
        stale_solo["teams"][0]["players"][0]["losses"] = 562
        match_history_service.save_end_game_stats(
            stale_solo,
            captured_at="2026-01-01T12:00:00+00:00",
            db_path=self.db_path,
        )

        aram = game_payload()
        aram.update({
            "gameId": 987657,
            "gameMode": "ARAM",
            "queueType": "ARAM_UNRANKED_5x5",
            "queueId": 450,
        })
        aram["teams"][0]["players"][0]["wins"] = 8
        aram["teams"][0]["players"][0]["losses"] = 5
        match_history_service.save_end_game_stats(
            aram,
            captured_at="2026-01-03T00:00:00+00:00",
            db_path=self.db_path,
        )

        another_account = game_payload()
        another_account["gameId"] = 987658
        another_account["summonerId"] = 303
        another_account["teams"][0]["players"][0]["summonerId"] = 303
        another_account["teams"][0]["players"][0]["wins"] = 99
        another_account["teams"][0]["players"][0]["losses"] = 1
        match_history_service.save_end_game_stats(
            another_account,
            captured_at="2026-01-04T00:00:00+00:00",
            db_path=self.db_path,
        )

        record = match_history_service.get_history_account_record(
            account_key="101",
            db_path=self.db_path,
        )
        self.assertEqual(
            (record["games"], record["wins"], record["losses"], record["winRate"]),
            (1190, 624, 566, 52.4),
        )
        modes = {mode["mode"]: mode for mode in record["modes"]}
        self.assertEqual(
            (modes["Classé · Solo/Duo"]["wins"], modes["Classé · Solo/Duo"]["losses"]),
            (616, 561),
        )
        self.assertEqual(
            (modes["ARAM"]["games"], modes["ARAM"]["wins"], modes["ARAM"]["losses"]),
            (13, 8, 5),
        )
        isolated_record = match_history_service.get_history_account_record(
            account_key="303",
            db_path=self.db_path,
        )
        self.assertEqual((isolated_record["wins"], isolated_record["losses"]), (99, 1))

    def test_account_mode_record_is_unavailable_without_client_counters(self):
        payload = game_payload()
        payload["teams"][0]["players"][0].pop("wins")
        payload["teams"][0]["players"][0].pop("losses")
        match_history_service.save_end_game_stats(payload, db_path=self.db_path)

        record = match_history_service.get_history_account_record(
            account_key="101",
            db_path=self.db_path,
        )

        self.assertFalse(record["available"])
        self.assertEqual(record["games"], 0)
        self.assertEqual(record["modes"], [])

    def test_import_is_idempotent_marks_provenance_and_lcu_enriches_exact_match(self):
        record = {
            "match_id": "EUW1_987654",
            "played_at": "1797385385535",
            "game_length_seconds": 1200,
            "queue_id": 420,
            "result": "WIN",
            "local_player_index": 0,
            "players": [
                {
                    "team_id": 100,
                    "summoner_id": 101,
                    "riot_id": "LocalSummoner#EUW",
                    "champion_id": 67,
                    "champion_name": "Caitlyn",
                    "role": "BOTTOM",
                    "kills": 8,
                    "deaths": 3,
                    "assists": 11,
                    "total_damage": 9000,
                    "gold_earned": 15000,
                    "cs": 120,
                    "items": [3031, 3036],
                    "is_local": True,
                },
                {
                    "team_id": 200,
                    "summoner_id": 102,
                    "riot_id": "EnemyCarry#EUW",
                    "champion_id": 22,
                    "champion_name": "Jinx",
                    "role": "BOTTOM",
                    "kills": 4,
                    "deaths": 6,
                    "assists": 3,
                    "total_damage": 16000,
                    "gold_earned": 13000,
                    "cs": 140,
                    "items": [3031],
                },
            ],
        }
        account_key = "101"
        first = match_history_service.import_history_matches(
            [record],
            account_key=account_key,
            account_name="LocalSummoner#EUW",
            db_path=self.db_path,
        )
        repeated = match_history_service.import_history_matches(
            [record],
            account_key=account_key,
            account_name="LocalSummoner#EUW",
            db_path=self.db_path,
        )
        history = match_history_service.list_history_games(
            account_key=account_key,
            db_path=self.db_path,
        )

        self.assertEqual(first, {"inserted": 1, "enriched": 0, "unchanged": 0})
        self.assertEqual(repeated, {"inserted": 0, "enriched": 0, "unchanged": 1})
        self.assertEqual(history["total"], 1)
        imported = history["games"][0]
        self.assertTrue(imported["is_imported"])
        self.assertEqual(imported["source_key"], "opgg")
        self.assertEqual(imported["mode_key"], "ranked_solo")
        self.assertEqual(imported["local_champion_name"], "Caitlyn")
        self.assertEqual(imported["local_total_damage"], 9000)
        self.assertEqual(len(imported["players"]), 2)

        lcu_payload = game_payload()
        lcu_payload["gameId"] = "EUW1_987654"
        self.assertFalse(
            match_history_service.save_end_game_stats(
                lcu_payload,
                db_path=self.db_path,
            )
        )
        enriched = match_history_service.list_history_games(
            account_key=account_key,
            db_path=self.db_path,
        )["games"][0]
        self.assertTrue(enriched["is_imported"])
        self.assertEqual(enriched["source_key"], "lcu+opgg")
        self.assertEqual(enriched["local_total_damage"], 12300)
        self.assertEqual(enriched["players"][0]["total_damage"], 12300)

    def test_import_rejects_missing_or_invalid_start_time(self):
        for played_at in (None, "not-a-date"):
            record = {
                "match_id": "EUW1_invalid",
                "played_at": played_at,
                "players": [],
            }
            with self.subTest(played_at=played_at):
                with self.assertRaises(ValueError):
                    match_history_service.normalize_imported_match(
                        record,
                        account_key="opgg:euw:player",
                    )

    def test_imports_lcu_match_history_with_client_provenance(self):
        account = {"summonerId": 101, "gameName": "Local", "tagLine": "EUW"}
        record = {
            "gameId": 987654,
            "gameCreation": 1797385385535,
            "gameDuration": 1200,
            "queueId": 2400,
            "gameMode": "KIWI",
            "teams": [{"teamId": 100, "win": "Fail"}],
            "participantIdentities": [
                {"participantId": 1, "player": {"summonerId": 101}}
            ],
            "participants": [
                {
                    "participantId": 1,
                    "teamId": 100,
                    "championId": 67,
                    "stats": {"kills": 1, "deaths": 2, "assists": 3},
                }
            ],
        }

        first = match_history_service.import_lcu_match_history(
            [record],
            account,
            db_path=self.db_path,
        )
        repeated = match_history_service.import_lcu_match_history(
            [record],
            account,
            db_path=self.db_path,
        )
        history = match_history_service.list_history_games(
            account_key="101",
            db_path=self.db_path,
        )

        self.assertEqual(first, {"inserted": 1, "enriched": 0, "unchanged": 0})
        self.assertEqual(repeated, {"inserted": 0, "enriched": 0, "unchanged": 1})
        self.assertEqual(history["total"], 1)
        imported = history["games"][0]
        self.assertTrue(imported["is_imported"])
        self.assertEqual(imported["source_key"], "lcu_history")
        self.assertEqual(imported["mode_key"], "aram_chaos")
        self.assertEqual(len(imported["players"]), 1)


class PostGameEndpointTests(unittest.TestCase):
    class FakeResponse:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self.payload = payload

        def json(self):
            return self.payload

    def test_end_game_stats_returns_the_local_payload_without_logging_it(self):
        payload = {"gameId": 15, "teams": [{"players": []}]}
        with patch.object(
            mastery_service,
            "_get_lcu_response",
            return_value=(self.FakeResponse(200, payload), None),
        ) as get_lcu_response:
            result, status = mastery_service.get_end_game_stats()

        get_lcu_response.assert_called_once_with("/lol-end-of-game/v1/eog-stats-block")
        self.assertEqual(status, 200)
        self.assertEqual(result, {"available": True, "stats": payload})

    def test_end_game_stats_marks_missing_post_game_results_unavailable(self):
        with patch.object(
            mastery_service,
            "_get_lcu_response",
            return_value=(self.FakeResponse(404, {}), None),
        ):
            result, status = mastery_service.get_end_game_stats()

        self.assertEqual(status, 200)
        self.assertEqual(result, {"available": False})

    def test_connected_account_identity_uses_current_summoner_id_puuid_and_riot_id(self):
        with patch.object(
            mastery_service,
            "get_lcu_current_summoner",
            return_value=(
                {
                    "account": {
                        "summonerId": 303,
                        "puuid": "local-puuid",
                        "gameName": "Local",
                        "tagLine": "EUW",
                    }
                },
                200,
            ),
        ) as get_current_summoner:
            identity = match_history_service._connected_account_identity(required=True)

        get_current_summoner.assert_called_once_with()
        self.assertEqual(
            identity,
            {
                "account_key": "303",
                "puuid": "local-puuid",
                "riot_id": "Local#EUW",
            },
        )

    def test_ranked_endpoint_returns_rank_snapshot(self):
        payload = {
            "queueMap": {
                "RANKED_SOLO_5x5": {
                    "tier": "GOLD",
                    "division": "II",
                    "leaguePoints": 32,
                }
            }
        }
        with patch.object(
            mastery_service,
            "_get_lcu_response",
            return_value=(self.FakeResponse(200, payload), None),
        ) as get_lcu_response:
            result, status = mastery_service.get_ranked_stats()

        get_lcu_response.assert_called_once_with("/lol-ranked/v1/current-ranked-stats")
        self.assertEqual(status, 200)
        self.assertEqual(result, {"available": True, "ranked": payload})


class MatchHistoryCollectorTests(unittest.TestCase):
    class StopAfterTwoIterations:
        def __init__(self):
            self.checks = 0

        def is_set(self):
            self.checks += 1
            return self.checks > 2

        def wait(self, _interval):
            return False

    def test_existing_match_still_schedules_identity_and_rank_enrichment(self):
        connected_account = {
            "account_key": "101",
            "puuid": "local-puuid",
            "riot_id": "LocalSummoner#EUW",
        }
        with patch.object(
            match_history_service,
            "_COLLECTOR_STOP",
            self.StopAfterTwoIterations(),
        ), patch.object(
            mastery_service,
            "get_gameflow_phase",
            side_effect=[
                ({"phase": "InProgress"}, 200),
                ({"phase": "EndOfGame"}, 200),
            ],
        ), patch.object(
            match_history_service,
            "_ranked_snapshot",
            return_value=None,
        ), patch.object(
            match_history_service,
            "_end_game_snapshot",
            return_value=game_payload(),
        ), patch.object(
            match_history_service,
            "_mastery_update",
            return_value=None,
        ), patch.object(
            match_history_service,
            "_connected_account_identity",
            return_value=connected_account,
        ), patch.object(
            match_history_service,
            "save_end_game_stats",
            return_value=False,
        ), patch.object(
            match_history_service,
            "_schedule_match_rank_capture",
        ) as schedule_capture:
            match_history_service._collector_loop()

        schedule_capture.assert_called_once_with(
            game_payload(),
            fallback_account_key="101",
        )


if __name__ == "__main__":
    unittest.main()
