import unittest
from unittest.mock import Mock, patch

import tft_randomizer


class AramCompanionSelectionTests(unittest.TestCase):
    def test_base_tft_companion_is_selected_by_default(self):
        self.assertEqual(tft_randomizer.ARAM_COMPANION_ID, 66001)

    def test_old_null_preference_resolves_to_base_tft_companion(self):
        self.assertEqual(tft_randomizer.get_aram_companion_id({"aram_companion_id": None}), 66001)

    def test_saved_numeric_preference_is_preserved(self):
        self.assertEqual(tft_randomizer.get_aram_companion_id({"aram_companion_id": 67001}), 67001)

    @patch.object(tft_randomizer.requests, "put")
    def test_none_is_sent_as_json_null(self, put):
        put.return_value = Mock(status_code=204, text="")
        headers = {"Authorization": "Basic test"}

        with patch.object(tft_randomizer, "log"):
            result = tft_randomizer.apply_random_selection(
                "https://127.0.0.1:1234",
                headers,
                "companions",
                None,
            )

        self.assertTrue(result)
        put.assert_called_once_with(
            "https://127.0.0.1:1234/lol-cosmetics/v1/selection/companion",
            data="null",
            headers={
                "Authorization": "Basic test",
                "Content-Type": "application/json",
            },
            verify=False,
            timeout=5,
        )
        self.assertEqual(headers, {"Authorization": "Basic test"})

    def test_aram_setting_is_reapplied_when_changed_during_the_same_lobby(self):
        should_reapply = tft_randomizer.should_apply_aram_companion(
            "ARAM",
            67001,
            66001,
        )

        self.assertTrue(should_reapply)

    def test_unchanged_aram_setting_is_not_reapplied_each_poll(self):
        should_reapply = tft_randomizer.should_apply_aram_companion(
            "ARAM",
            None,
            None,
        )

        self.assertFalse(should_reapply)

    def test_new_aram_lobby_applies_current_setting(self):
        should_apply = tft_randomizer.should_apply_aram_companion(
            "OTHER",
            None,
            None,
        )

        self.assertTrue(should_apply)

    @patch.object(tft_randomizer.requests, "put")
    def test_numeric_companion_selection_keeps_existing_json_payload(self, put):
        put.return_value = Mock(status_code=204, text="")

        with patch.object(tft_randomizer, "log"):
            result = tft_randomizer.apply_random_selection(
                "https://127.0.0.1:1234",
                {"Authorization": "Basic test"},
                "companions",
                66001,
            )

        self.assertTrue(result)
        put.assert_called_once_with(
            "https://127.0.0.1:1234/lol-cosmetics/v1/selection/companion",
            json=66001,
            headers={"Authorization": "Basic test"},
            verify=False,
            timeout=5,
        )


if __name__ == "__main__":
    unittest.main()
