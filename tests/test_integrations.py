import unittest

from myai.core.integrations import (
    INTEGRATIONS, STATUS_LABELS, get_integration, list_integrations,
)


class IntegrationCatalogTests(unittest.TestCase):
    def test_catalog_has_unique_ids(self):
        ids = [item.id for item in list_integrations()]
        self.assertEqual(len(ids), len(set(ids)))

    def test_core_local_integrations_are_present(self):
        self.assertIsNotNone(get_integration("ollama"))
        self.assertIsNotNone(get_integration("documents"))
        self.assertIsNotNone(get_integration("voice"))

    def test_future_connectors_are_marked_as_planned(self):
        self.assertEqual(get_integration("home_assistant").status, "planned")
        self.assertEqual(get_integration("web_search").status, "planned")

    def test_every_status_has_a_label(self):
        for item in INTEGRATIONS:
            self.assertIn(item.status, STATUS_LABELS)

    def test_unknown_integration_returns_none(self):
        self.assertIsNone(get_integration("not-a-real-integration"))


if __name__ == "__main__":
    unittest.main()
