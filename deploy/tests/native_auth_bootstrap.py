"""Test-only real DeepTutor native bcrypt account in disposable fixture state.

Executed before the ACTUAL upstream DeepTutor API import. Credentials are
supplied by the isolated Python test runner's process environment, never
hardcoded or written into source or host files. The explicit restart fixture
uses random project-owned volumes; default acceptance uses container tmpfs.
"""
import json
import os
from pathlib import Path

import bcrypt


username = os.environ["NATIVE_TEST_USERNAME"]
password = os.environ["NATIVE_TEST_PASSWORD"]
if not username.startswith("synthetic-") or len(password) < 12:
    raise RuntimeError("Test-only native account not provisioned")
settings = {
    "enabled": True,
    "username": username,
    "password_hash": bcrypt.hashpw(password.encode("utf8"), bcrypt.gensalt()).decode("ascii"),
    "cookie_secure": False,
    "private_login_hosts": [],
}
directory = Path("/app/data/user/settings")
directory.mkdir(parents=True, exist_ok=True)
if os.environ.get("NATIVE_TEST_PERSISTENT_STATE") == "1" and (directory / "auth.json").exists():
    existing = json.loads((directory / "auth.json").read_text(encoding="utf8"))
    if existing.get("username") != username or existing.get("enabled") is not True or not bcrypt.checkpw(password.encode("utf8"), existing["password_hash"].encode("ascii")):
        raise RuntimeError("Persistent synthetic fixture account did not match")
    print("Retained native synthetic fixture auth settings for restart")
    raise SystemExit(0)
(directory / "auth.json").write_text(json.dumps(settings), encoding="utf8")
print("Prepared native test-only bcrypt auth settings in disposable fixture")
