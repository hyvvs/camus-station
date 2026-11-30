"""Authenticated cross-origin appearance persistence; synthetic fixtures only."""
import unittest
from fastapi.testclient import TestClient
from desktop import AppearanceStore, DEFAULTS
import test_identity as fixture
from test_identity import AUTHORITY, TUTOR

class AppearanceTests(unittest.TestCase):
    setUp = fixture.IdentityTests.setUp
    csrf = fixture.IdentityTests.csrf
    login = fixture.IdentityTests.login

    def save(self, client, value, revision=0, csrf=True):
        headers = {"Origin": str(client.base_url).rstrip("/")}
        if csrf: headers["X-CSRF-Token"] = self.csrf(client)
        return client.post("/gateway/desktop/appearance", json={"revision": revision, "appearance": value}, headers=headers)

    def test_authenticated_csrf_and_host_bound(self):
        self.assertEqual(self.shell.get("/gateway/desktop").status_code, 401)
        self.login()
        self.assertEqual(self.save(self.shell, DEFAULTS, csrf=False).status_code, 403)
        result = self.save(self.shell, {**DEFAULTS, "blur": 2, "chromeBlur": 0})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["revision"], 1)
        self.assertEqual(self.tutor.get("/gateway/desktop").status_code, 401)
        token, _ = self.app.state.gateway_sessions.issue(TUTOR)
        self.tutor.cookies.set(self.config.session_cookie, token)
        self.assertEqual(self.tutor.get("/gateway/desktop").json()["appearance"]["chromeBlur"], 0)
        # A second application instance sees the same persisted owner record.
        store = AppearanceStore(self.config.state_dir)
        self.assertEqual(store.get(self.config.local_subject)["revision"], 1)
        self.assertEqual(store.get("different-owner")["appearance"], None)

    def test_conflicting_writes_do_not_overwrite(self):
        self.login()
        self.assertEqual(self.save(self.shell, DEFAULTS).status_code, 200)
        self.assertEqual(self.save(self.shell, {**DEFAULTS, "blur": 23}).status_code, 409)
        self.assertEqual(self.shell.get("/gateway/desktop").json()["appearance"]["blur"], 3)

    def test_invalid_or_executable_preferences_rejected(self):
        self.login()
        for value in ({**DEFAULTS, "blur": True}, {**DEFAULTS, "opacity": 101},
                      {**DEFAULTS, "theme": "url(https://invalid/)"}, {**DEFAULTS, "background": "C:/secret"}, {}):
            self.assertEqual(self.save(self.shell, value).status_code, 400)
        token = self.csrf(self.shell)
        response = self.shell.post("/gateway/desktop/appearance", json={"revision":0,"appearance":DEFAULTS},
                                   headers={"Origin": TUTOR, "X-CSRF-Token": token})
        self.assertEqual(response.status_code, 403)
