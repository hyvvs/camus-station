"""Owner-scoped, additive desktop preferences; no native configuration is modified."""
from __future__ import annotations
import json
import math
from pathlib import Path
import sqlite3
from contextlib import contextmanager
from fastapi import Depends, HTTPException, Request

_SCHEMA_PATH = Path(__file__).resolve().parent.parent.parent / "apps/shell/lib/appearance.schema.json"
if not _SCHEMA_PATH.is_file():
    _SCHEMA_PATH = Path("/desktop-appearance.schema.json")
SCHEMA = json.loads(_SCHEMA_PATH.read_text(encoding="utf-8"))
DEFAULTS = {key: rule["default"] for key, rule in SCHEMA["properties"].items()}


def validate(value):
    if type(value) is not dict or set(value) != set(DEFAULTS):
        raise ValueError("Expected the complete appearance settings")
    for key, rule in SCHEMA["properties"].items():
        item = value[key]
        if rule["type"] == "number" and not (
            type(item) in (int, float) and math.isfinite(item)
            and rule["minimum"] <= item <= rule["maximum"]
        ):
            raise ValueError("Invalid appearance value: " + key)
        if rule["type"] == "boolean" and type(item) is not bool:
            raise ValueError("Invalid appearance value: " + key)
        if rule["type"] == "string" and item not in rule["enum"]:
            raise ValueError("Invalid appearance value: " + key)
    return value


class AppearanceStore:
    def __init__(self, root: Path):
        # Separate additive storage. Existing identity, skill and native stores stay intact.
        self.path = root / "desktop.sqlite3"
        with self.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS appearance (owner TEXT PRIMARY KEY, revision INTEGER NOT NULL, value TEXT NOT NULL)")
        self.path.chmod(0o600)

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.path, timeout=10)
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def get(self, owner):
        with self.connect() as db:
            row = db.execute("SELECT revision, value FROM appearance WHERE owner=?", (owner,)).fetchone()
        return {"revision": row[0], "appearance": json.loads(row[1])} if row else {"revision": 0, "appearance": None}

    def put(self, owner, revision, value):
        validate(value)
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT revision FROM appearance WHERE owner=?", (owner,)).fetchone()
            if revision != (row[0] if row else 0):
                raise HTTPException(status_code=409, detail="Appearance changed in another window. Reload saved settings before trying again.")
            db.execute("INSERT INTO appearance VALUES (?, ?, ?) ON CONFLICT(owner) DO UPDATE SET revision=excluded.revision, value=excluded.value", (owner, revision + 1, json.dumps(value)))
        return {"revision": revision + 1, "appearance": value}


def register_desktop(app, config, require_session, require_csrf, json_body):
    store = AppearanceStore(config.state_dir)

    @app.get("/gateway/desktop")
    def desktop(principal=Depends(require_session)):
        return {**store.get(principal.owner_id), "ownerId": principal.owner_id,
                "origins": {"shell": config.authority_origin, **config.target_origins}}

    @app.post("/gateway/desktop/appearance")
    async def save(request: Request, principal=Depends(require_csrf)):
        body = await json_body(request)
        if set(body) != {"revision", "appearance"} or type(body.get("revision")) is not int or body["revision"] < 0:
            raise HTTPException(status_code=400, detail="Invalid appearance revision")
        try:
            return store.put(principal.owner_id, body["revision"], body["appearance"])
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
