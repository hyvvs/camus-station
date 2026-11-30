"""Explicit settings redirects do not broaden SSO into arbitrary URL routing."""
import unittest
from identity import SSO_DESTINATIONS
class SettingsRouteTests(unittest.TestCase):
    def test_complete_fixed_settings_destinations(self):
        self.assertEqual(SSO_DESTINATIONS["tutor"]["settings-general"],"/settings/general")
        self.assertEqual(SSO_DESTINATIONS["classroom"]["settings-course-models"],"/#settings/course-models")
        for engine in ("tutor","classroom"):
            for name,path in SSO_DESTINATIONS[engine].items():
                if name.startswith("settings-"):
                    self.assertTrue(path.startswith("/settings/") if engine=="tutor" else path.startswith("/#settings/"))
                    self.assertNotIn("//",path)
        self.assertNotIn("settings-https://example.com",SSO_DESTINATIONS["tutor"])
