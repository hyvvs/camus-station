"""Test-only real DeepTutor native bcrypt account under container tmpfs.

Executed before the ACTUAL upstream DeepTutor API import. Credentials are
supplied by the isolated Python test runner's process environment, never
hardcoded or written into persistent source, Docker volumes or host files.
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
(directory / "auth.json").write_text(json.dumps(settings), encoding="utf8")
print("Prepared native test-only bcrypt auth settings under tmpfs")
