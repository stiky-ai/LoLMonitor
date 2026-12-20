import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app_data


class PreferenceStorageTests(unittest.TestCase):
    def test_source_mode_keeps_the_working_directory_preference_path(self):
        with patch.object(app_data.sys, "frozen", False, create=True):
            self.assertEqual(
                app_data.get_preference_file("skin_prefs.json"),
                "skin_prefs.json",
            )

    def test_release_migrates_a_legacy_file_without_removing_it(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            legacy_directory = root / "release"
            local_app_data = root / "local"
            legacy_directory.mkdir()
            legacy_file = legacy_directory / "champselect_pull_prefs.json"
            legacy_file.write_text('{"champions":{"266":["TOP"]}}', encoding="utf-8")

            with patch.dict(os.environ, {"LOCALAPPDATA": str(local_app_data)}):
                with patch.object(app_data.sys, "frozen", True, create=True):
                    with patch.object(Path, "cwd", return_value=legacy_directory):
                        preference_file = Path(
                            app_data.get_preference_file("champselect_pull_prefs.json")
                        )

            self.assertEqual(
                preference_file,
                local_app_data / "LoLMonitor" / "champselect_pull_prefs.json",
            )
            self.assertEqual(
                preference_file.read_text(encoding="utf-8"),
                '{"champions":{"266":["TOP"]}}',
            )
            self.assertTrue(legacy_file.exists())

    def test_release_migrates_preferences_beside_the_executable(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            working_directory = root / "working"
            executable_directory = root / "release"
            local_app_data = root / "local"
            working_directory.mkdir()
            executable_directory.mkdir()
            executable = executable_directory / "ChampSelectPull.exe"
            executable.touch()
            legacy_file = executable_directory / "champselect_pull_prefs.json"
            legacy_file.write_text('{"champions":{"266":["TOP"]}}', encoding="utf-8")

            with patch.dict(os.environ, {"LOCALAPPDATA": str(local_app_data)}):
                with patch.object(app_data.sys, "frozen", True, create=True):
                    with patch.object(app_data.sys, "executable", str(executable)):
                        with patch.object(Path, "cwd", return_value=working_directory):
                            preference_file = Path(
                                app_data.get_preference_file(
                                    "champselect_pull_prefs.json"
                                )
                            )

            self.assertEqual(
                preference_file.read_text(encoding="utf-8"),
                '{"champions":{"266":["TOP"]}}',
            )
            self.assertTrue(legacy_file.exists())

    def test_release_does_not_overwrite_existing_preferences(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            legacy_directory = root / "release"
            local_app_data = root / "local"
            legacy_directory.mkdir()
            legacy_file = legacy_directory / "tft_prefs.json"
            legacy_file.write_text('{"source":"old"}', encoding="utf-8")
            destination = local_app_data / "LoLMonitor" / "tft_prefs.json"
            destination.parent.mkdir(parents=True)
            destination.write_text('{"source":"new"}', encoding="utf-8")

            with patch.dict(os.environ, {"LOCALAPPDATA": str(local_app_data)}):
                with patch.object(app_data.sys, "frozen", True, create=True):
                    with patch.object(Path, "cwd", return_value=legacy_directory):
                        preference_file = app_data.get_preference_file("tft_prefs.json")

            self.assertEqual(Path(preference_file).read_text(encoding="utf-8"), '{"source":"new"}')
            self.assertEqual(legacy_file.read_text(encoding="utf-8"), '{"source":"old"}')


if __name__ == "__main__":
    unittest.main()
