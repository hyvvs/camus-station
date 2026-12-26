"""Owner-bound encrypted local records; additive to native storage.

Only ciphertext and opaque record identifiers reach SQLite. Existing gateway
key material derives a separate vault key; neither key nor tokens are exported.
"""
from __future__ import annotations
from contextlib import contextmanager
from pathlib import Path
import hashlib
import json
import os
import sqlite3
import time
import uuid
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives import hashes


class RevisionConflict(ValueError):
    pass


class CredentialVault:
    def __init__(self, root: Path, secret: bytes):
        if len(secret) < 32:
            raise ValueError("A private vault key is required")
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path = root / "connections.sqlite3"
        self.cipher = AESGCM(HKDF(algorithm=hashes.SHA256(), length=32, salt=None,
                                 info=b"camus-atelier.connections.v1").derive(secret))
        with self.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS records(owner TEXT,kind TEXT,id TEXT,revision INTEGER,cipher BLOB,PRIMARY KEY(owner,kind,id))")
            db.execute("CREATE TABLE IF NOT EXISTS host(id TEXT PRIMARY KEY,value TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS leases(owner TEXT,id TEXT,holder TEXT,expires REAL,PRIMARY KEY(owner,id))")
            db.execute("INSERT OR IGNORE INTO host VALUES('local',?)", ("urn:uuid:" + str(uuid.uuid4()),))
        self.path.chmod(0o600)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=15, isolation_level=None)
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def host_id(self):
        with self.connect() as db:
            return db.execute("SELECT value FROM host WHERE id='local'").fetchone()[0]

    @staticmethod
    def aad(owner, kind, id):
        return json.dumps([owner, kind, id], separators=(",", ":")).encode()

    def decode(self, owner, kind, id, revision, cipher):
        value = json.loads(self.cipher.decrypt(cipher[:12], cipher[12:], self.aad(owner, kind, id)))
        return {"id": id, "revision": revision, **value}

    def revisions(self, owner, kind, ids):
        """Read a related set of revision counters in one snapshot, without decrypting records."""
        with self.connect() as db:
            rows = dict(db.execute("SELECT id,revision FROM records WHERE owner=? AND kind=?",
                                   (owner, kind)))
        return tuple(rows.get(key, 0) for key in ids)

    def revision(self, owner, kind, id):
        """Check freshness without opening the encrypted settings."""
        with self.connect() as db:
            row = db.execute("SELECT revision FROM records WHERE owner=? AND kind=? AND id=?",
                             (owner, kind, id)).fetchone()
        return row[0] if row else 0

    def get(self, owner, kind, id):
        with self.connect() as db:
            row = db.execute("SELECT revision,cipher FROM records WHERE owner=? AND kind=? AND id=?", (owner, kind, id)).fetchone()
        return self.decode(owner, kind, id, *row) if row else None

    def list(self, owner, kind):
        with self.connect() as db:
            rows = db.execute("SELECT id,revision,cipher FROM records WHERE owner=? AND kind=? ORDER BY rowid", (owner, kind)).fetchall()
        return [self.decode(owner, kind, *row) for row in rows]

    def creations(self, owner, kind, before=None):
        """One newest-first page for create-only collections. Revisions > 1 are receipts."""
        with self.connect() as db:
            args = [owner, kind]
            query = "SELECT id,revision,cipher FROM records WHERE owner=? AND kind=? AND revision=1"
            if before is not None:
                cursor = db.execute("SELECT rowid FROM records WHERE owner=? AND kind=? AND id=?",
                                    (owner, kind, before)).fetchone()
                if not cursor:
                    raise RevisionConflict("Refresh the collection.")
                query += " AND rowid < ?"
                args.append(cursor[0])
            rows = db.execute(query + " ORDER BY rowid DESC LIMIT 20", args).fetchall()
        return [self.decode(owner, kind, *row) for row in rows]

    def _encode(self, owner, kind, id, value):
        raw = json.dumps(value, separators=(",", ":")).encode()
        if len(raw) > 2 * 1024 * 1024:
            raise ValueError("Connection record is too large")
        nonce = os.urandom(12)
        return nonce + self.cipher.encrypt(nonce, raw, self.aad(owner, kind, id))

    def put(self, owner, kind, id, value, expected, *, requires=None, companion=None):
        value = {key: value for key, value in value.items() if key not in ("id", "revision")}
        encrypted = self._encode(owner, kind, id, value)
        with self.connect() as db:
            # A preference edit may depend on the state of a separate
            # switch in this same owner namespace. Check both under one lock.
            if requires is not None:
                sibling, version = requires
                row = db.execute("SELECT revision FROM records WHERE owner=? AND kind=? AND id=?",
                                 (owner, kind, sibling)).fetchone()
                if (row[0] if row else 0) != version:
                    raise RevisionConflict("The linked setting changed.")
            current = db.execute("SELECT revision FROM records WHERE owner=? AND kind=? AND id=?", (owner, kind, id)).fetchone()
            if (current[0] if current else 0) != expected:
                raise RevisionConflict("The connection changed. Reload before saving.")
            sql = ("INSERT INTO records VALUES(?,?,?,?,?) ON CONFLICT(owner,kind,id) "
                   "DO UPDATE SET revision=excluded.revision,cipher=excluded.cipher")
            db.execute(sql, (owner, kind, id, expected + 1, encrypted))
            # Explicit preference corrections and their audit entry must
            # commit together. Any exception here rolls back the first edit.
            if companion is not None:
                other, record = companion
                if other == id:
                    raise ValueError("A separate setting is required")
                row = db.execute("SELECT revision FROM records WHERE owner=? AND kind=? AND id=?",
                                 (owner, kind, other)).fetchone()
                version = record["revision"]
                if (row[0] if row else 0) != version:
                    raise RevisionConflict("The related setting changed.")
                payload = {k: v for k, v in record.items() if k not in ("id", "revision")}
                encoded = self._encode(owner, kind, other, payload)
                db.execute(sql, (owner, kind, other, version + 1, encoded))
        return {**value, "id": id, "revision": expected + 1}

    def delete(self, owner, kind, id, expected):
        with self.connect() as db:
            row = db.execute("SELECT revision FROM records WHERE owner=? AND kind=? AND id=?", (owner, kind, id)).fetchone()
            if not row or row[0] != expected:
                raise RevisionConflict("The connection changed. Reload before deleting.")
            db.execute("DELETE FROM records WHERE owner=? AND kind=? AND id=?", (owner, kind, id))

    def acquire(self, owner, id, holder, seconds=45):
        with self.connect() as db:
            db.execute("DELETE FROM leases WHERE expires < ?", (time.time(),))
            return db.execute("INSERT OR IGNORE INTO leases VALUES(?,?,?,?)", (owner, id, holder, time.time() + seconds)).rowcount == 1

    def release(self, owner, id, holder):
        with self.connect() as db:
            db.execute("DELETE FROM leases WHERE owner=? AND id=? AND holder=?", (owner, id, holder))
