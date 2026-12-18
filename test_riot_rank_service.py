import json
import os
import tempfile
import unittest
import uuid
from unittest.mock import patch

import match_history_service
import riot_rank_service


class FakeRiotResponse:
    def __init__(self, payload, status_code=200, headers=None):
        self.payload = payload
        self.status_code = status_code
        self.headers = headers or {}

    def json(self):
        return self.payload


class RiotRankServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.config_path = os.path.join(self.temp_dir.name, "riot_api_key.json")
        self.cache_patch = patch.object(riot_rank_service, "_RANK_CACHE", {})
        self.cache_patch.start()
        self.interval_patch = patch.object(riot_rank_service, "_MIN_REQUEST_INTERVAL", 0)
        self.interval_patch.start()
        self.path_patch = patch.object(
            riot_rank_service,
            "_config_path",
            return_value=self.config_path,
        )
        self.path_patch.start()

    def tearDown(self):
        self.path_patch.stop()
        self.interval_patch.stop()
        self.cache_patch.stop()
        self.temp_dir.cleanup()

    def test_api_key_is_validated_and_public_settings_never_return_it(self):
        secret = "RGAPI-private-test-value"
        with patch.object(
            riot_rank_service.requests,
            "get",
            return_value=FakeRiotResponse({"entries": []}),
        ) as request:
            saved = riot_rank_service.save_rank_settings(secret, "euw1")

        self.assertEqual(saved, {"configured": True, "region": "euw1"})
        self.assertEqual(
            riot_rank_service.get_rank_settings(),
            {"configured": True, "region": "euw1"},
        )
        with open(self.config_path, "r", encoding="utf-8") as config_file:
            self.assertEqual(json.load(config_file)["api_key"], secret)
        request.assert_called_once()
        self.assertEqual(request.call_args.kwargs["headers"]["X-Riot-Token"], secret)

    def test_invalid_key_is_not_saved(self):
        with patch.object(
            riot_rank_service.requests,
            "get",
            return_value=FakeRiotResponse({}, status_code=401),
        ):
            with self.assertRaises(riot_rank_service.RiotRankError):
                riot_rank_service.save_rank_settings("expired-key", "euw1")

        self.assertFalse(os.path.exists(self.config_path))

    def test_rank_lookup_normalizes_entries_and_uses_cache(self):
        with open(self.config_path, "w", encoding="utf-8") as config_file:
            json.dump(
                {"api_key": "RGAPI-private-test-value", "region": "euw1"},
                config_file,
            )
        response = FakeRiotResponse([
            {
                "queueType": "RANKED_SOLO_5x5",
                "tier": "GOLD",
                "rank": "II",
                "leaguePoints": 37,
            },
            {
                "queueType": "RANKED_FLEX_SR",
                "tier": "PLATINUM",
                "rank": "I",
                "leaguePoints": 50,
            },
            {
                "queueType": "RANKED_SOLO_5x5",
                "tier": "UNRANKED",
                "rank": "I",
                "leaguePoints": 0,
            },
        ])
        player = {"puuid": "player-puuid", "riot_id": "Player#EUW"}
        with patch.object(riot_rank_service.requests, "get", return_value=response) as request:
            first = riot_rank_service.get_player_ranks(player)
            second = riot_rank_service.get_player_ranks(player)

        self.assertEqual(first, second)
        self.assertEqual(
            first,
            [
                {
                    "queueType": "RANKED_SOLO_5x5",
                    "queueLabel": "Solo/Duo",
                    "tier": "GOLD",
                    "division": "II",
                    "leaguePoints": 37,
                },
                {
                    "queueType": "RANKED_FLEX_SR",
                    "queueLabel": "Flex",
                    "tier": "PLATINUM",
                    "division": "I",
                    "leaguePoints": 50,
                },
            ],
        )
        request.assert_called_once()
        self.assertEqual(
            request.call_args.args[0],
            "https://euw1.api.riotgames.com/lol/league/v4/entries/by-puuid/player-puuid",
        )

    def test_rank_lookup_resolves_puuid_from_riot_id(self):
        with open(self.config_path, "w", encoding="utf-8") as config_file:
            json.dump(
                {"api_key": "RGAPI-private-test-value", "region": "euw1"},
                config_file,
            )
        responses = [
            FakeRiotResponse({"puuid": "player-puuid"}),
            FakeRiotResponse([{
                "queueType": "RANKED_SOLO_5x5",
                "tier": "EMERALD",
                "rank": "III",
                "leaguePoints": 41,
            }]),
        ]
        with patch.object(
            riot_rank_service.requests,
            "get",
            side_effect=responses,
        ) as request:
            ranks = riot_rank_service.get_player_ranks({
                "summoner_id": "unresolved-id",
                "riot_id": "Player Name#EUW",
            })

        self.assertEqual(ranks[0]["tier"], "EMERALD")
        urls = [call.args[0] for call in request.call_args_list]
        self.assertEqual(
            urls,
            [
                "https://europe.api.riotgames.com/riot/account/v1/accounts/by-riot-id/Player%20Name/EUW",
                "https://euw1.api.riotgames.com/lol/league/v4/entries/by-puuid/player-puuid",
            ],
        )

    def test_rank_lookup_ignores_uuid_shaped_puuid_and_uses_riot_id(self):
        with open(self.config_path, "w", encoding="utf-8") as config_file:
            json.dump(
                {"api_key": "RGAPI-private-test-value", "region": "euw1"},
                config_file,
            )
        responses = [
            FakeRiotResponse({"puuid": "resolved-puuid"}),
            FakeRiotResponse([{
                "queueType": "RANKED_SOLO_5x5",
                "tier": "DIAMOND",
                "rank": "II",
                "leaguePoints": 31,
            }]),
        ]
        with patch.object(
            riot_rank_service.requests,
            "get",
            side_effect=responses,
        ) as request:
            ranks = riot_rank_service.get_player_ranks({
                "puuid": str(uuid.uuid4()),
                "riot_id": "Player Name#EUW",
            })

        self.assertEqual(ranks[0]["tier"], "DIAMOND")
        urls = [call.args[0] for call in request.call_args_list]
        self.assertEqual(
            urls,
            [
                "https://europe.api.riotgames.com/riot/account/v1/accounts/by-riot-id/Player%20Name/EUW",
                "https://euw1.api.riotgames.com/lol/league/v4/entries/by-puuid/resolved-puuid",
            ],
        )

    def test_rank_lookup_resolves_puuid_from_legacy_summoner_id(self):
        with open(self.config_path, "w", encoding="utf-8") as config_file:
            json.dump(
                {"api_key": "RGAPI-private-test-value", "region": "euw1"},
                config_file,
            )
        responses = [
            FakeRiotResponse({"puuid": "resolved-puuid"}),
            FakeRiotResponse([{
                "queueType": "RANKED_FLEX_SR",
                "tier": "PLATINUM",
                "rank": "II",
                "leaguePoints": 18,
            }]),
        ]
        with patch.object(
            riot_rank_service.requests,
            "get",
            side_effect=responses,
        ) as request:
            ranks = riot_rank_service.get_player_ranks({
                "summoner_id": "legacy-encrypted-id",
            })

        self.assertEqual(ranks[0]["queueType"], "RANKED_FLEX_SR")
        urls = [call.args[0] for call in request.call_args_list]
        self.assertEqual(
            urls,
            [
                "https://euw1.api.riotgames.com/lol/summoner/v4/summoners/legacy-encrypted-id",
                "https://euw1.api.riotgames.com/lol/league/v4/entries/by-puuid/resolved-puuid",
            ],
        )

    def test_rank_lookup_does_not_resolve_players_by_lcu_summoner_name(self):
        with open(self.config_path, "w", encoding="utf-8") as config_file:
            json.dump(
                {"api_key": "RGAPI-private-test-value", "region": "euw1"},
                config_file,
            )
        responses = [
            FakeRiotResponse({"puuid": "player-puuid"}),
            FakeRiotResponse([{
                "queueType": "RANKED_SOLO_5x5",
                "tier": "GOLD",
                "rank": "III",
                "leaguePoints": 24,
            }]),
        ]
        with patch.object(
            riot_rank_service.requests,
            "get",
            side_effect=responses,
        ) as request:
            ranks = riot_rank_service.get_player_ranks({
                "summoner_id": "1",
                "summoner_name": "Legacy Name",
            })

        self.assertEqual(ranks, [])
        request.assert_not_called()

    def test_match_v5_enrichment_saves_unique_participant_identities(self):
        player = {
            "id": 12,
            "puuid": None,
            "riot_id": None,
            "summoner_name": "Legacy Name",
            "team_id": "100",
            "champion_id": 22,
            "kills": 1,
            "deaths": 2,
            "assists": 3,
        }
        participant = {
            "puuid": "resolved-puuid",
            "riotIdGameName": "Legacy Name",
            "riotIdTagline": "EUW",
            "summonerName": "Legacy Name",
            "teamId": 100,
            "championId": 22,
            "kills": 1,
            "deaths": 2,
            "assists": 3,
        }
        with patch.object(
            riot_rank_service.requests,
            "get",
            return_value=FakeRiotResponse({"info": {"participants": [participant]}}),
        ) as request, patch.object(
            match_history_service,
            "get_match_players_for_rank_capture",
            return_value=[player],
        ), patch.object(
            match_history_service,
            "save_player_identity_snapshot",
        ) as save_identity:
            resolved, error = riot_rank_service._enrich_match_from_riot_match(
                "101",
                "987654",
                "euw1",
                "RGAPI-private-test-value",
            )

        self.assertEqual((resolved, error), (1, None))
        request.assert_called_once_with(
            "https://europe.api.riotgames.com/lol/match/v5/matches/EUW1_987654",
            headers={"X-Riot-Token": "RGAPI-private-test-value"},
            timeout=8,
        )
        save_identity.assert_called_once_with(
            12,
            puuid="resolved-puuid",
            riot_id="Legacy Name#EUW",
        )

    def test_match_v5_enrichment_skips_ambiguous_participant_matches(self):
        player = {"id": 12, "summoner_name": "Duplicate Name"}
        participants = [
            {"puuid": "first-puuid", "summonerName": "Duplicate Name"},
            {"puuid": "second-puuid", "summonerName": "Duplicate Name"},
        ]
        with patch.object(
            riot_rank_service.requests,
            "get",
            return_value=FakeRiotResponse({"info": {"participants": participants}}),
        ), patch.object(
            match_history_service,
            "get_match_players_for_rank_capture",
            return_value=[player],
        ), patch.object(
            match_history_service,
            "save_player_identity_snapshot",
        ) as save_identity:
            resolved, error = riot_rank_service._enrich_match_from_riot_match(
                "101",
                "EUW1_987654",
                "euw1",
                "RGAPI-private-test-value",
            )

        self.assertEqual(resolved, 0)
        self.assertIsNotNone(error)
        save_identity.assert_not_called()

    def test_identity_lookup_resolves_riot_id_from_puuid(self):
        with open(self.config_path, "w", encoding="utf-8") as config_file:
            json.dump(
                {"api_key": "RGAPI-private-test-value", "region": "euw1"},
                config_file,
            )
        with patch.object(
            riot_rank_service.requests,
            "get",
            return_value=FakeRiotResponse({
                "puuid": "player-puuid",
                "gameName": "Player Name",
                "tagLine": "EUW",
            }),
        ) as request:
            identity = riot_rank_service.resolve_player_identity({
                "puuid": "player-puuid",
            })

        self.assertEqual(
            identity,
            {"puuid": "player-puuid", "riot_id": "Player Name#EUW"},
        )
        request.assert_called_once_with(
            "https://europe.api.riotgames.com/riot/account/v1/"
            "accounts/by-puuid/player-puuid",
            headers={"X-Riot-Token": "RGAPI-private-test-value"},
            timeout=8,
        )

    def test_rank_lookup_skips_lcu_numeric_summoner_ids_without_riot_id(self):
        with open(self.config_path, "w", encoding="utf-8") as config_file:
            json.dump(
                {"api_key": "RGAPI-private-test-value", "region": "euw1"},
                config_file,
            )
        with patch.object(riot_rank_service.requests, "get") as request:
            ranks = riot_rank_service.get_player_ranks({
                "summoner_id": "1",
            })

        self.assertEqual(ranks, [])
        request.assert_not_called()

    def test_rank_job_requires_a_resolvable_player_identity(self):
        unresolved = {
            "id": 1,
            "rank_entries_json": None,
            "summoner_id": "12345",
            "summoner_name": "Player",
        }
        by_puuid = {
            "id": 2,
            "rank_entries_json": None,
            "puuid": "player-puuid",
        }
        by_riot_id = {
            "id": 3,
            "rank_entries_json": None,
            "riot_id": "Player#EUW",
        }
        current_rank = {
            "id": 5,
            "rank_entries_json": '[{"tier":"GOLD"}]',
            "rank_source": "current",
            "puuid": "current-rank-puuid",
        }
        empty_snapshot = {
            "id": 6,
            "rank_entries_json": "[]",
            "rank_source": "match_end",
            "puuid": "previously-unresolved-puuid",
        }
        already_captured = {
            "id": 4,
            "rank_entries_json": '[{"tier":"SILVER"}]',
            "rank_source": "match_end",
            "riot_id": "Captured#EUW",
            "puuid": "already-captured-puuid",
        }

        self.assertEqual(
            riot_rank_service._match_rank_candidates(
                [
                    unresolved,
                    by_puuid,
                    by_riot_id,
                    already_captured,
                    current_rank,
                    empty_snapshot,
                ]
            ),
            [unresolved, by_puuid, by_riot_id, current_rank, empty_snapshot],
        )

    def test_match_enrichment_imports_only_the_requested_recent_lcu_game(self):
        account = {"summonerId": 101, "puuid": "local-puuid"}
        requested_match = {"gameId": 987654, "participants": []}
        with patch(
            "mastery_service.get_lcu_current_summoner",
            return_value=({"account": account}, 200),
        ), patch(
            "mastery_service.get_lcu_match_history_page",
            return_value=({"games": [{"gameId": 987655}, requested_match]}, 200),
        ), patch(
            "match_history_service.import_lcu_match_history",
            return_value={"inserted": 0, "enriched": 1, "unchanged": 0},
        ) as import_history:
            result = riot_rank_service._enrich_match_from_lcu_history("101", "987654")

        self.assertEqual(result, (True, None))
        import_history.assert_called_once_with([requested_match], account)

    def test_match_enrichment_searches_older_lcu_history_pages(self):
        account = {"summonerId": 101, "puuid": "local-puuid"}
        older_match = {"gameId": 123456, "participants": []}
        first_page = [{"gameId": index} for index in range(20)]
        pages = [
            ({"games": first_page, "gameCount": 21}, 200),
            ({"games": [older_match], "gameCount": 21}, 200),
        ]
        with patch(
            "mastery_service.get_lcu_current_summoner",
            return_value=({"account": account}, 200),
        ), patch(
            "mastery_service.get_lcu_match_history_page",
            side_effect=pages,
        ) as get_history, patch(
            "match_history_service.import_lcu_match_history",
            return_value={"inserted": 0, "enriched": 1, "unchanged": 0},
        ) as import_history:
            result = riot_rank_service._enrich_match_from_lcu_history("101", "123456")

        self.assertEqual(result, (True, None))
        self.assertEqual(
            [call.args[1:] for call in get_history.call_args_list],
            [(0, 20), (20, 40)],
        )
        import_history.assert_called_once_with([older_match], account)

    def test_match_enrichment_adds_lcu_identities_to_end_game_players(self):
        account = {
            "summonerId": 101,
            "puuid": "local-puuid",
            "gameName": "Local",
            "tagLine": "EUW",
        }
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
                    "gameName": "Local", "tagLine": "EUW",
                }},
                {"participantId": 2, "player": {
                    "summonerId": 102, "puuid": "opponent-puuid",
                    "gameName": "Opponent", "tagLine": "EUW",
                }},
            ],
            "participants": [
                {"participantId": 1, "teamId": 100, "championId": 67, "stats": {}},
                {"participantId": 2, "teamId": 100, "championId": 22, "stats": {}},
            ],
        }
        end_game_stats = {
            "gameId": 987654,
            "summonerId": 101,
            "gameLength": 1200,
            "gameMode": "CLASSIC",
            "queueId": 420,
            "myTeamStatus": "WIN",
            "teams": [{
                "teamId": 100,
                "isPlayerTeam": True,
                "players": [
                    {"summonerId": 101, "summonerName": "Local", "championId": 67},
                    {"summonerId": 102, "summonerName": "Opponent", "championId": 22},
                ],
            }],
        }
        db_path = os.path.join(self.temp_dir.name, "history.sqlite3")
        with patch.object(match_history_service, "HISTORY_DB_PATH", db_path):
            match_history_service.save_end_game_stats(end_game_stats)
            with patch(
                "mastery_service.get_lcu_current_summoner",
                return_value=({"account": account}, 200),
            ), patch(
                "mastery_service.get_lcu_match_history_page",
                return_value=({"games": [history_record]}, 200),
            ):
                result = riot_rank_service._enrich_match_from_lcu_history("101", "987654")
            players = match_history_service.get_match_players_for_rank_capture(
                "101",
                "987654",
            )

        self.assertEqual(result, (True, None))
        self.assertEqual(len(players), 2)
        opponent = next(player for player in players if player["summoner_id"] == "102")
        self.assertEqual(opponent["puuid"], "opponent-puuid")
        self.assertEqual(opponent["riot_id"], "Opponent#EUW")
        self.assertIn(opponent, riot_rank_service._match_rank_candidates(players))

    def test_match_enrichment_does_not_import_for_another_connected_account(self):
        with patch(
            "mastery_service.get_lcu_current_summoner",
            return_value=({"account": {"summonerId": 202, "puuid": "other-puuid"}}, 200),
        ), patch(
            "mastery_service.get_lcu_match_history_page"
        ) as get_history:
            result = riot_rank_service._enrich_match_from_lcu_history("101", "987654")

        self.assertEqual(result, (False, "Le compte connecté ne correspond plus à la partie."))
        get_history.assert_not_called()

    def test_match_rank_capture_is_queued_even_without_api_key(self):
        with patch.object(
            riot_rank_service,
            "_load_config",
            return_value={"api_key": None, "region": "euw1"},
        ), patch.object(riot_rank_service, "_enqueue_rank_job") as enqueue:
            self.assertTrue(riot_rank_service.start_match_rank_capture("101", "987654"))

        enqueue.assert_called_once_with({
            "type": "match",
            "account_key": "101",
            "game_id": "987654",
            "region": "euw1",
            "rank_source": "match_end",
        })
        enqueue.reset_mock()
        with patch.object(
            riot_rank_service,
            "_load_config",
            return_value={"api_key": None, "region": "euw1"},
        ), patch.object(riot_rank_service, "_enqueue_rank_job") as enqueue:
            riot_rank_service.start_match_rank_capture(
                "101",
                "987654",
                rank_source="current",
            )
        enqueue.assert_called_once_with({
            "type": "match",
            "account_key": "101",
            "game_id": "987654",
            "region": "euw1",
            "rank_source": "current",
        })

    def test_lcu_identity_and_rank_accept_local_uuid_without_api_key(self):
        local_puuid = "11111111-2222-4333-8444-555555555555"
        queues = [
            {"queueType": "RANKED_SOLO_5x5", "tier": "GOLD", "division": "II", "leaguePoints": 32},
            {"queueType": "RANKED_FLEX_SR", "tier": "UNRANKED", "division": "NA", "leaguePoints": 0},
        ]
        with patch(
            "mastery_service.get_lcu_summoner",
            return_value=({"puuid": local_puuid, "gameName": "Player", "tagLine": "EUW"}, 200),
        ), patch(
            "mastery_service.get_lcu_player_ranked_stats",
            return_value=({"queues": queues}, 200),
        ) as ranked:
            identity, entries, error = riot_rank_service._lcu_player_identity_and_ranks(
                {"summoner_id": "123", "puuid": local_puuid}
            )
        self.assertEqual(identity, {"puuid": local_puuid, "riot_id": "Player#EUW"})
        self.assertEqual(entries[0]["tier"], "GOLD")
        self.assertEqual(entries[1], {"queueType": "RANKED_FLEX_SR", "unranked": True})
        self.assertIsNone(error)
        ranked.assert_called_once_with(local_puuid)

    def test_lcu_unavailable_rank_does_not_save_unranked(self):
        player = {"id": 8, "puuid": "local-puuid", "riot_id": "Player#EUW"}
        with patch(
            "mastery_service.get_lcu_player_ranked_stats",
            return_value=({"error": "Client indisponible."}, 503),
        ), patch.object(
            match_history_service, "save_player_identity_snapshot"
        ), patch.object(
            match_history_service, "save_player_rank_snapshot"
        ) as save_rank:
            has_rank, has_id, error = riot_rank_service._collect_player_snapshot(
                player, "euw1", None, "current", {}
            )
        self.assertFalse(has_rank)
        self.assertTrue(has_id)
        self.assertEqual(error, "Client indisponible.")
        save_rank.assert_not_called()

    def test_lcu_confirms_unranked_but_rejects_incomplete_queues(self):
        player = {"puuid": "local-puuid", "riot_id": "Player#EUW"}
        queues = [
            {"queueType": queue, "tier": "UNRANKED"}
            for queue in ("RANKED_SOLO_5x5", "RANKED_FLEX_SR")
        ]
        with patch("mastery_service.get_lcu_player_ranked_stats", return_value=({"queues": queues}, 200)):
            _, entries, error = riot_rank_service._lcu_player_identity_and_ranks(player)
        self.assertEqual(entries, [
            {"queueType": "RANKED_SOLO_5x5", "unranked": True},
            {"queueType": "RANKED_FLEX_SR", "unranked": True},
        ])
        self.assertIsNone(error)
        with patch("mastery_service.get_lcu_player_ranked_stats", return_value=({"queues": queues[:1]}, 200)):
            _, entries, error = riot_rank_service._lcu_player_identity_and_ranks(player)
        self.assertEqual(entries[1], {"queueType": "RANKED_FLEX_SR", "unavailable": True})
        self.assertIsNotNone(error)

    def test_lcu_preserves_known_rank_when_another_queue_is_provisional(self):
        player = {"puuid": "local-puuid", "riot_id": "Player#EUW"}
        queues = [
            {"queueType": "RANKED_SOLO_5x5", "tier": "", "division": "", "leaguePoints": 0, "isProvisional": True},
            {"queueType": "RANKED_FLEX_SR", "tier": "GOLD", "division": "II", "leaguePoints": 32},
        ]
        with patch("mastery_service.get_lcu_player_ranked_stats", return_value=({"queues": queues}, 200)):
            _, entries, error = riot_rank_service._lcu_player_identity_and_ranks(player)
        self.assertIsNotNone(error)
        self.assertEqual(entries[0], {"queueType": "RANKED_SOLO_5x5", "unavailable": True})
        self.assertEqual(entries[1]["tier"], "GOLD")
        self.assertIsNone(match_history_service._selected_player_rank({"rank_entries": entries}, "ranked_solo"))
        self.assertEqual(match_history_service._selected_player_rank({"rank_entries": entries}, "ranked_flex")["tier"], "GOLD")

    def test_match_job_retries_delayed_detail_without_key(self):
        class OneJobQueue:
            def __init__(self):
                self.jobs = [{"type": "match", "account_key": "101", "game_id": "987654"}]

            def get(self):
                if self.jobs:
                    return self.jobs.pop(0)
                raise StopIteration

            def task_done(self):
                pass

        with patch.object(riot_rank_service, "_RANK_JOB_QUEUE", OneJobQueue()), patch.object(
            riot_rank_service, "_load_config", return_value={"api_key": None, "region": "euw1"}
        ), patch.object(
            riot_rank_service, "_enrich_match_from_lcu_detail",
            side_effect=[(False, "Retard", True), (True, None, False)],
        ) as detail, patch.object(
            match_history_service, "get_match_players_for_rank_capture", return_value=[]
        ), patch.object(riot_rank_service.time, "sleep") as sleep:
            with self.assertRaises(StopIteration):
                riot_rank_service._rank_job_worker()
        self.assertEqual(detail.call_count, 2)
        sleep.assert_called_once_with(2)
        self.assertEqual(riot_rank_service.get_rank_job_status()["state"], "completed")

    def test_lcu_detail_merges_ten_players_without_duplicates(self):
        account = {"summonerId": 101, "puuid": "local", "gameName": "Local", "tagLine": "EUW"}
        participants = []
        identities = []
        eog_players = []
        for index in range(10):
            summoner_id = 101 + index
            participants.append({
                "participantId": index + 1, "teamId": 100 if index < 5 else 200,
                "championId": index + 1, "stats": {},
            })
            identities.append({
                "participantId": index + 1,
                "player": {
                    "summonerId": summoner_id,
                    "puuid": "local" if index == 0 else f"puuid-{index}",
                    "gameName": "Local" if index == 0 else f"Player{index}",
                    "tagLine": "EUW",
                },
            })
            eog_players.append({
                "summonerId": summoner_id, "championId": index + 1,
                "summonerName": "Local" if index == 0 else f"Player{index}",
            })
        detail = {
            "gameId": 987654, "gameCreation": 1797385385535,
            "gameDuration": 1200, "queueId": 420, "gameMode": "CLASSIC",
            "teams": [{"teamId": 100, "win": "Win"}],
            "participants": participants, "participantIdentities": identities,
        }
        eog = {
            "gameId": 987654, "summonerId": 101, "gameLength": 1200,
            "gameMode": "CLASSIC", "queueId": 420, "myTeamStatus": "WIN",
            "teams": [
                {"teamId": 100, "isPlayerTeam": True, "players": eog_players[:5]},
                {"teamId": 200, "players": eog_players[5:]},
            ],
        }
        db_path = os.path.join(self.temp_dir.name, "history.sqlite3")
        with patch.object(match_history_service, "HISTORY_DB_PATH", db_path):
            match_history_service.save_end_game_stats(eog)
            with patch("mastery_service.get_lcu_current_summoner", return_value=({"account": account}, 200)), patch(
                "mastery_service.get_lcu_match_detail", return_value=(detail, 200)
            ):
                result = riot_rank_service._enrich_match_from_lcu_detail("101", "987654")
            players = match_history_service.get_match_players_for_rank_capture("101", "987654")
        self.assertEqual(result, (True, None, False))
        self.assertEqual(len(players), 10)
        self.assertEqual(sum(bool(p["riot_id"] and "#" in p["riot_id"]) for p in players), 10)

        imported_db = os.path.join(self.temp_dir.name, "imported.sqlite3")
        reduced = {**detail, "participants": participants[:1], "participantIdentities": identities[:1]}
        with patch.object(match_history_service, "HISTORY_DB_PATH", imported_db):
            match_history_service.import_lcu_match_history([reduced], account)
            with patch("mastery_service.get_lcu_current_summoner", return_value=({"account": account}, 200)), patch(
                "mastery_service.get_lcu_match_detail", return_value=(detail, 200)
            ):
                riot_rank_service._enrich_match_from_lcu_detail("101", "987654")
            players = match_history_service.get_match_players_for_rank_capture("101", "987654")
        self.assertEqual(len(players), 10)
        self.assertEqual(sum(bool(p["riot_id"] and "#" in p["riot_id"]) for p in players), 10)
        partial = [{"queueType": "RANKED_SOLO_5x5", "unavailable": True}]
        self.assertTrue(match_history_service.save_player_rank_snapshot(
            players[0]["id"], partial, "match_end", db_path=imported_db,
        ))
        self.assertFalse(match_history_service.save_player_rank_snapshot(
            players[0]["id"], [{"queueType": "RANKED_SOLO_5x5", "tier": "GOLD"}],
            "current", db_path=imported_db,
        ))

    def test_backfill_can_be_queued_without_riot_key(self):
        with patch.object(riot_rank_service, "_load_config", return_value={"api_key": None, "region": "euw1"}), patch.object(
            riot_rank_service, "_enqueue_rank_job"
        ) as enqueue:
            riot_rank_service.start_current_rank_enrichment(account_key="101", game_ids=[987654])
        self.assertEqual(enqueue.call_args.args[0]["game_ids"], ["987654"])
        self.assertEqual(enqueue.call_args.args[0]["account_key"], "101")

    def test_match_job_resolves_and_saves_player_identity_before_ranks(self):
        player = {
            "id": 12,
            "rank_entries_json": None,
            "summoner_id": "12345",
            "summoner_name": "Legacy Name",
        }
        class OneJobQueue:
            def __init__(self):
                self.jobs = [{
                    "type": "match",
                    "account_key": "101",
                    "game_id": "987654",
                    "region": "euw1",
                    "rank_source": "current",
                }]

            def get(self):
                if self.jobs:
                    return self.jobs.pop(0)
                raise StopIteration

            def task_done(self):
                return None

        with patch.object(riot_rank_service, "_RANK_JOB_QUEUE", OneJobQueue()), patch.object(
            riot_rank_service,
            "_load_config",
            return_value={"api_key": "RGAPI-private-test-value", "region": "euw1"},
        ), patch.object(
            riot_rank_service,
            "_enrich_match_from_lcu_detail",
            return_value=(True, None, False),
        ), patch.object(
            match_history_service,
            "get_match_players_for_rank_capture",
            return_value=[player],
        ), patch.object(
            riot_rank_service,
            "_lcu_player_identity_and_ranks",
            return_value=(
                {"puuid": "resolved-puuid", "riot_id": "Player#EUW"},
                [{"queueType": "RANKED_SOLO_5x5"}],
                None,
            ),
        ) as resolve_identity, patch.object(
            match_history_service,
            "save_player_identity_snapshot",
        ) as save_identity, patch.object(
            riot_rank_service,
            "_get_player_ranks_with_retry",
        ) as get_ranks, patch.object(
            match_history_service,
            "save_player_rank_snapshot",
        ) as save_ranks:
            with self.assertRaises(StopIteration):
                riot_rank_service._rank_job_worker()

        resolve_identity.assert_called_once_with(player)
        save_identity.assert_called_once_with(
            12,
            puuid="resolved-puuid",
            riot_id="Player#EUW",
        )
        get_ranks.assert_not_called()
        self.assertEqual(
            save_ranks.call_args.args,
            (12, [{"queueType": "RANKED_SOLO_5x5"}], "current"),
        )

    def test_rank_api_rate_limit_exposes_retry_delay(self):
        with patch.object(
            riot_rank_service.requests,
            "get",
            return_value=FakeRiotResponse(
                {},
                status_code=429,
                headers={"Retry-After": "12"},
            ),
        ):
            with self.assertRaises(riot_rank_service.RiotRankError) as raised:
                riot_rank_service._request_json(
                    "https://euw1.api.riotgames.com/test",
                    "RGAPI-private-test-value",
                )

        self.assertEqual(raised.exception.status_code, 429)
        self.assertEqual(raised.exception.retry_after, 12)

    def test_rank_api_forbidden_error_identifies_operation_without_leaking_player_name(self):
        with patch.object(
            riot_rank_service.requests,
            "get",
            return_value=FakeRiotResponse({}, status_code=403),
        ):
            with self.assertRaises(riot_rank_service.RiotRankError) as raised:
                riot_rank_service._request_json(
                    "https://europe.api.riotgames.com/lol/match/v5/matches/EUW1_private-id",
                    "RGAPI-private-test-value",
                )

        self.assertIn("détail de partie Match-V5", str(raised.exception))
        self.assertIn("HTTP 403", str(raised.exception))
        self.assertNotIn("private-id", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
