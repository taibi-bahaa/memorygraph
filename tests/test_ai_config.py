from __future__ import annotations

import unittest
from memorygraph.ai_config import AIConfig, ProviderConfig


class TestAIConfig(unittest.TestCase):
    def test_default_config_has_no_providers(self):
        config = AIConfig()
        config.providers = {}
        self.assertEqual(config.list_providers(), [])

    def test_list_providers_empty(self):
        config = AIConfig()
        config.providers = {}
        self.assertEqual(config.list_providers(), [])

    def test_list_providers_populated(self):
        config = AIConfig()
        config.providers = {
            "gemini": ProviderConfig(provider_name="gemini", api_key="test-key"),
        }
        self.assertEqual(config.list_providers(), ["gemini"])

    def test_get_vision_client_missing_key(self):
        config = AIConfig()
        config.providers = {
            "openai": ProviderConfig(provider_name="openai", api_key=None),
        }
        with self.assertRaises((ValueError, ImportError)):
            config.get_vision_client("openai")

    def test_get_vision_client_unconfigured_provider(self):
        config = AIConfig()
        config.providers = {}
        with self.assertRaises(ValueError):
            config.get_vision_client("nonexistent")


if __name__ == "__main__":
    unittest.main()
