import json
import os
import tempfile
import unittest
import uuid
from unittest.mock import patch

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

    def test_rank_lookup_skips_lcu_numeric_summoner_ids_without_riot_id(self):
        with open(self.config_path, "w", encoding="utf-8") as config_file:
            json.dump(
                {"api_key": "RGAPI-private-test-value", "region": "euw1"},
                config_file,
            )
        with patch.object(riot_rank_service.requests, "get") as request:
            ranks = riot_rank_service.get_player_ranks({
                "summoner_id": "1",
                "summoner_name": "LegacyName",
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
        already_captured = {
            "id": 4,
            "rank_entries_json": "[]",
            "puuid": "already-captured-puuid",
        }

        self.assertEqual(
            riot_rank_service._match_rank_candidates(
                [unresolved, by_puuid, by_riot_id, already_captured]
            ),
            [by_puuid, by_riot_id],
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


if __name__ == "__main__":
    unittest.main()
