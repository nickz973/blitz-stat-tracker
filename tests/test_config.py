import os
import unittest
from unittest.mock import patch

from app.core.config import get_settings, load_dotenv


class SettingsTests(unittest.TestCase):
    def tearDown(self) -> None:
        get_settings.cache_clear()

    def test_default_settings_load(self) -> None:
        get_settings.cache_clear()

        with patch.dict(os.environ, {}, clear=True):
            with patch("app.core.config.Path") as path_class:
                path_class.return_value.exists.return_value = False
                settings = get_settings()

        self.assertEqual(settings.app_name, "Blitz Stat Tracker")
        self.assertEqual(settings.app_env, "development")
        self.assertTrue(settings.app_debug)
        self.assertEqual(settings.wargaming_api_base_url, "https://api.wotblitz.com/wotb")
        self.assertEqual(settings.wargaming_cache_ttl_seconds, 3600)
        self.assertEqual(settings.discord_guild_id, "")
        self.assertEqual(settings.max_batch_replay_upload_count, 16)
        self.assertEqual(settings.replay_processing_mode, "queue")

    def test_environment_overrides_load(self) -> None:
        get_settings.cache_clear()

        with patch.dict(os.environ, {"APP_NAME": "Test Tracker", "APP_DEBUG": "false"}):
            with patch("app.core.config.Path") as path_class:
                path_class.return_value.exists.return_value = False
                settings = get_settings()

        self.assertEqual(settings.app_name, "Test Tracker")
        self.assertFalse(settings.app_debug)

    def test_dotenv_loads_missing_values(self) -> None:
        with unittest.mock.patch.dict(os.environ, {}, clear=True):
            with unittest.mock.patch("app.core.config.Path") as path_class:
                env_path = path_class.return_value
                env_path.exists.return_value = True
                env_path.read_text.return_value = "WARGAMING_APPLICATION_ID=test-id\n"

                load_dotenv()

                self.assertEqual(os.environ.get("WARGAMING_APPLICATION_ID"), "test-id")


if __name__ == "__main__":
    unittest.main()
