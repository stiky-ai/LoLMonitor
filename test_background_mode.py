import tempfile
import unittest
from pathlib import Path

import background_mode


class _RegistryKey:
    def __init__(self, registry):
        self.registry = registry

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False


class _MemoryRegistry:
    HKEY_CURRENT_USER = object()
    REG_SZ = 1

    def __init__(self):
        self.values = {}

    def CreateKey(self, root, key_path):
        return _RegistryKey(self)

    def OpenKey(self, root, key_path):
        return _RegistryKey(self)

    def SetValueEx(self, key, name, reserved, value_type, value):
        self.values[name] = value

    def QueryValueEx(self, key, name):
        if name not in self.values:
            raise FileNotFoundError(name)
        return self.values[name], self.REG_SZ

    def DeleteValue(self, key, name):
        if name not in self.values:
            raise FileNotFoundError(name)
        del self.values[name]


class BackgroundModeTests(unittest.TestCase):
    def test_settings_are_saved_and_loaded_for_the_user(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            settings_path = Path(temporary_directory) / "background.json"

            self.assertEqual(
                background_mode.load_settings(settings_path),
                {"startup_prompted": False},
            )
            background_mode.save_settings(
                settings_path, {"startup_prompted": True}
            )

            self.assertEqual(
                background_mode.load_settings(settings_path),
                {"startup_prompted": True},
            )

    def test_invalid_settings_are_not_silently_replaced(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            settings_path = Path(temporary_directory) / "background.json"
            settings_path.write_text('{"startup_prompted": "yes"}', encoding="utf-8")

            with self.assertRaises(ValueError):
                background_mode.load_settings(settings_path)

    def test_startup_registration_can_be_enabled_and_removed(self):
        registry = _MemoryRegistry()
        with tempfile.TemporaryDirectory() as temporary_directory:
            executable_path = Path(temporary_directory) / "LoL Monitor.exe"

            self.assertFalse(background_mode.is_startup_enabled(registry))
            background_mode.set_startup_enabled(
                True, executable_path, registry
            )

            self.assertTrue(background_mode.is_startup_enabled(registry))
            self.assertEqual(
                registry.values[background_mode.RUN_VALUE],
                background_mode.format_startup_command(executable_path),
            )

            background_mode.set_startup_enabled(
                False, executable_path, registry
            )
            self.assertFalse(background_mode.is_startup_enabled(registry))


if __name__ == "__main__":
    unittest.main()
