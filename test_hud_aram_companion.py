import json
import os
import tempfile
import unittest
from unittest.mock import Mock, patch

def fake_data_dragon_response(url, **kwargs):
    payload = ["test-version"] if "versions.json" in url else {"data": {}}
    response = Mock()
    response.json.return_value = payload
    response.raise_for_status.return_value = None
    return response


with patch("requests.get", side_effect=fake_data_dragon_response):
    import hud_monitor


class AramCompanionSettingsTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.prefs_path = os.path.join(self.temp_dir.name, "tft_prefs.json")
        self.prefs_patcher = patch.object(hud_monitor, "TFT_PREFS_FILE", self.prefs_path)
        self.prefs_patcher.start()
        self.addCleanup(self.prefs_patcher.stop)
        self.client = hud_monitor.app.test_client()

    def test_base_companion_is_selected_by_default_and_saved(self):
        settings = self.client.get("/automation-settings")
        self.assertEqual(settings.status_code, 200)
        self.assertTrue(settings.json["aram_base_companion_enabled"])

        response = self.client.post("/set_aram_companion", json={"enabled": True})

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json["enabled"])
        with open(self.prefs_path, encoding="utf-8") as prefs_file:
            prefs = json.load(prefs_file)
        self.assertEqual(prefs["aram_companion_id"], 66001)

    def test_disabling_base_companion_restores_the_previous_aram_companion(self):
        response = self.client.post("/set_aram_companion", json={"enabled": False})

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json["enabled"])
        with open(self.prefs_path, encoding="utf-8") as prefs_file:
            prefs = json.load(prefs_file)
        self.assertEqual(prefs["aram_companion_id"], 67001)

    def test_rejects_missing_or_non_boolean_setting(self):
        for payload in ({}, {"enabled": "true"}, {"enabled": None}):
            with self.subTest(payload=payload):
                response = self.client.post("/set_aram_companion", json=payload)
                self.assertEqual(response.status_code, 400)

    def test_control_is_rendered_in_the_top_automation_row(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'id="aram-base-companion"', response.data)
        self.assertIn(b"Farfadet de base en ARAM", response.data)


if __name__ == "__main__":
    unittest.main()
