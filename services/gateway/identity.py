"""Gateway-owned local identity with revocable sessions and typed upstream bridges.

This module never creates a DeepTutor token. If explicitly enabled it verifies
the *native* DeepTutor login API and stores only the upstream-issued cookie,
encrypted at rest. OpenMAIC receives a short-lived RS256 gateway assertion only
through an internal Caddy authorization endpoint; its documented host method
must still be registered by a separately reviewed upstream patch.

Single configured local owner ONLY. No account migration, auto-provisioning,
public access, HTTP OAuth flow, or assumption that different upstream owners
are already mapped. The HTTP adapter must authenticate every owner/workspace
before calling the separate skill data stores.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from base64 import urlsafe_b64decode, urlsafe_b64encode
from contextlib import contextmanager
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import threading
import time
from urllib.parse import urlsplit

import httpx
import jwt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa


SESSION_SECONDS = 8 * 60 * 60
SSO_CODE_SECONDS = 60
ASSERTION_SECONDS = 60
FAILED_LOGIN_LIMIT = 5
FAILED_LOGIN_WINDOW = 5 * 60
SSO_DESTINATIONS = {
    "tutor": {
        "home": "/", "chat": "/chat", "settings": "/settings", "providers": "/settings/connections", "tools": "/settings/tools", "workspace-settings": "/settings/workspace", "auth-settings": "/settings/network", "learning": "/learning",
        "reading": "/learning/reading", "books": "/learning/books", "practice": "/learning/practice",
        "knowledge": "/knowledge-bases", "notebook": "/co-writer", "memory": "/memory",
        "tasks": "/kanban",
    },
    "classroom": {"home": "/", "workspace": "/workspace", "models": "/#models"},
}
_SETTINGS_ROUTES_PATH = Path(__file__).resolve().parent.parent.parent / "apps/shell/lib/settings-routes.json"
if not _SETTINGS_ROUTES_PATH.is_file(): _SETTINGS_ROUTES_PATH = Path("/desktop-settings-routes.json")
for _setting in json.loads(_SETTINGS_ROUTES_PATH.read_text(encoding="utf-8")):
    if _setting["engine"] in SSO_DESTINATIONS:
        SSO_DESTINATIONS[_setting["engine"]]["settings-"+_setting["section"]] = _setting["path"]
def sso_destination(target, dest):
    if target == "tutor" and isinstance(dest,str) and re.fullmatch(r"chat/[A-Za-z0-9_-]{1,160}",dest):
        return "/"+dest+"?dt_workspace="
    return SSO_DESTINATIONS.get(target,{}).get(dest)

_SUBJECT_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}\Z")
_SCHEME_HOST = re.compile(r"^[a-z0-9.-]+(?::[0-9]{1,5})?$", re.I)
_SCRYPT_RE = re.compile(r"scrypt\$16384\$8\$1\$([A-Za-z0-9_-]{22,64})\$([A-Za-z0-9_-]{43})\Z")
_LOCK = threading.RLock()


def _b64(raw: bytes) -> str:
    return urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _unb64(raw: str) -> bytes:
    return urlsafe_b64decode(raw + "=" * (-len(raw) % 4))


def hash_password(password: str, *, salt: bytes | None = None) -> str:
    """Explicit initial provisioning helper; do not pass secrets in CLI args.

    Use getpass in an interactive terminal and provide the resulting verifier
    through GATEWAY_LOCAL_PASSWORD_SCRYPT. Never commit a real verifier.
    """
    if not isinstance(password, str) or not 12 <= len(password) <= 1024:
        raise ValueError("local password must have 12–1024 characters")
    salt = secrets.token_bytes(16) if salt is None else salt
    if not isinstance(salt, bytes) or len(salt) != 16:
        raise ValueError("scrypt salt must be 16 bytes")
    key = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
    return f"scrypt$16384$8$1${_b64(salt)}${_b64(key)}"


def verify_password(password: str, verifier: str) -> bool:
    match = _SCRYPT_RE.fullmatch(verifier)
    if not match or not isinstance(password, str) or len(password) > 1024:
        return False
    try:
        salt, expected = _unb64(match[1]), _unb64(match[2])
        if len(salt) != 16 or len(expected) != 32:
            return False
        actual = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
        return hmac.compare_digest(actual, expected)
    except (ValueError, UnicodeError):
        return False


def _origin(value: str, *, dev_http: bool) -> str:
    if not isinstance(value, str):
        raise ValueError("configured origin must be a string")
    parsed = urlsplit(value)
    if (
        parsed.scheme not in ("http", "https") or not parsed.hostname
        or not _SCHEME_HOST.fullmatch(parsed.netloc) or parsed.username or parsed.password
        or parsed.path not in ("", "/") or parsed.query or parsed.fragment
    ):
        raise ValueError("configured origins must be HTTP(S) scheme plus host and optional port")
    if parsed.scheme == "http" and not (
        dev_http and (
            parsed.hostname in ("localhost", "127.0.0.1", "::1")
            or parsed.hostname.endswith(".localhost")
        )
    ):
        raise ValueError("HTTP origins require explicit loopback-only GATEWAY_DEV_HTTP=1")
    return parsed.scheme + "://" + parsed.netloc.lower()


def _deeptutor_api_origin(value: str, *, dev_http: bool) -> str:
    """Operator-only native credential endpoint, never request-derived.

    Docker's fixed private service DNS name is an explicit exception to HTTPS
    on the isolated internal Compose network. No arbitrary plaintext host is
    permitted and this does not affect browser/cookie allowed origins.
    """
    if value in ("http://tutor:8001", "http://tutor-core-api:8001"):
        return value
    return _origin(value, dev_http=dev_http)


def _openmaic_api_origin(value: str, *, dev_http: bool) -> str:
    if value == "http://classroom:3000":
        return value
    return _origin(value, dev_http=dev_http)


@dataclass(frozen=True, repr=False)
class GatewayConfig:
    allowed_origins: tuple[str, ...]
    authority_origin: str
    local_username: str
    local_subject: str
    password_verifier: str
    session_secret: bytes
    state_dir: Path
    internal_secret: str
    issuer: str
    signing_key_file: Path | None = None
    deeptutor_api_origin: str | None = None
    openmaic_api_origin: str | None = None
    deeptutor_sync_login: bool = False
    dev_http: bool = False
    local_workspace: bool = False
    continuous_frontend: bool = False
    openmaic_delete_workspace_action: str | None = None

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> "GatewayConfig":
        env = os.environ if env is None else env
        dev_http = env.get("GATEWAY_DEV_HTTP") == "1"
        origins = tuple(
            _origin(raw.strip(), dev_http=dev_http)
            for raw in env.get("GATEWAY_ALLOWED_ORIGINS", "").split(",") if raw.strip()
        )
        authority = _origin(env.get("GATEWAY_AUTHORITY_ORIGIN", ""), dev_http=dev_http)
        state = Path(env.get("GATEWAY_STATE_DIR", ""))
        if not state.is_absolute():
            raise ValueError("GATEWAY_STATE_DIR must be an absolute private path")
        secret = env.get("GATEWAY_SESSION_SECRET", "")
        try:
            secret_bytes = _unb64(secret)
        except (ValueError, TypeError) as exc:
            raise ValueError("GATEWAY_SESSION_SECRET must be base64url-encoded random bytes") from exc
        signing_path = env.get("GATEWAY_SIGNING_KEY_FILE", "")
        deeptutor = env.get("GATEWAY_DEEPTUTOR_API_URL", "")
        classroom = env.get("GATEWAY_OPENMAIC_API_URL", "")
        config = cls(
            allowed_origins=origins,
            authority_origin=authority,
            local_username=env.get("GATEWAY_LOCAL_USERNAME", ""),
            local_subject=env.get("GATEWAY_LOCAL_SUBJECT", ""),
            password_verifier=env.get("GATEWAY_LOCAL_PASSWORD_SCRYPT", ""),
            session_secret=secret_bytes,
            state_dir=state,
            internal_secret=env.get("GATEWAY_INTERNAL_SECRET", ""),
            issuer=env.get("GATEWAY_ISSUER", ""),
            signing_key_file=Path(signing_path) if signing_path else None,
            deeptutor_api_origin=_deeptutor_api_origin(deeptutor, dev_http=dev_http) if deeptutor else None,
            openmaic_api_origin=_openmaic_api_origin(classroom, dev_http=dev_http) if classroom else None,
            deeptutor_sync_login=env.get("GATEWAY_DEEPTUTOR_SYNC_LOGIN") == "1",
            dev_http=dev_http,
            local_workspace=env.get("GATEWAY_LOCAL_WORKSPACE") == "1",
            continuous_frontend=env.get("CAMUS_CONTINUOUS_FRONTEND") == "1",
            openmaic_delete_workspace_action=env.get("CLASSROOM_DELETE_WORKSPACE_ACTION") or None,
        )
        config.validate()
        return config

    def validate(self) -> None:
        if not self.allowed_origins or len(set(self.allowed_origins)) != len(self.allowed_origins):
            raise ValueError("configure unique GATEWAY_ALLOWED_ORIGINS")
        for origin in self.allowed_origins:
            if _origin(origin, dev_http=self.dev_http) != origin:
                raise ValueError("invalid allowed origin")
        if self.authority_origin not in self.allowed_origins:
            raise ValueError("authority origin must be included in allowed origins")
        if not self.local_username or len(self.local_username) > 128 or any(
            ord(ch) < 33 or ord(ch) > 126 for ch in self.local_username
        ):
            raise ValueError("explicit ASCII GATEWAY_LOCAL_USERNAME required")
        if not _SUBJECT_RE.fullmatch(self.local_subject):
            raise ValueError("explicit stable GATEWAY_LOCAL_SUBJECT required")
        password_shape = _SCRYPT_RE.fullmatch(self.password_verifier)
        if (
            not password_shape
            or len(_unb64(password_shape[1])) != 16
            or len(_unb64(password_shape[2])) != 32
        ):
            raise ValueError("valid GATEWAY_LOCAL_PASSWORD_SCRYPT verifier required")
        if not isinstance(self.session_secret, bytes) or len(self.session_secret) < 32:
            raise ValueError("session secret must contain at least 32 random bytes")
        if not isinstance(self.internal_secret, str) or len(self.internal_secret) < 32:
            raise ValueError("GATEWAY_INTERNAL_SECRET must be at least 32 random characters")
        issuer = urlsplit(self.issuer)
        if issuer.scheme != "https" and not (
            self.dev_http and issuer.scheme == "http"
            and issuer.hostname and (
                issuer.hostname == "localhost" or issuer.hostname.endswith(".localhost")
                or issuer.hostname == "127.0.0.1"
            )
        ):
            raise ValueError("issuer requires HTTPS except explicit local development")
        if issuer.username or issuer.password or issuer.fragment or not issuer.hostname:
            raise ValueError("invalid GATEWAY_ISSUER")
        if not self.state_dir.is_absolute():
            raise ValueError("state directory must be absolute")
        if self.openmaic_delete_workspace_action is not None and not re.fullmatch(r"[a-f0-9]{42}", self.openmaic_delete_workspace_action):
            raise ValueError("Classroom action must match the pinned native build manifest")
        if self.continuous_frontend and (not self.deeptutor_sync_login or self.deeptutor_api_origin is None or self.signing_key_file is None):
            raise ValueError("Continuous frontend requires the native owner adapters")
        if self.local_workspace:
            if not self.dev_http or any(urlsplit(origin).scheme!="http" or not (urlsplit(origin).hostname in {"localhost","127.0.0.1"} or urlsplit(origin).hostname.endswith(".localhost")) for origin in self.allowed_origins):
                raise ValueError("Direct workspace requires only explicit HTTP loopback origins")
            native=urlsplit(self.deeptutor_api_origin or "")
            if native.scheme!="http" or native.hostname not in {"tutor","tutor-core-api","127.0.0.1","localhost"}:
                raise ValueError("Direct workspace requires a fixed private or loopback native API")
            if not self.deeptutor_sync_login or self.deeptutor_api_origin is None:
                raise ValueError("Direct workspace requires the native owner adapter")
        if self.deeptutor_sync_login and self.deeptutor_api_origin is None:
            raise ValueError("DeepTutor native sync requires an explicitly configured API origin")
        if self.deeptutor_api_origin is not None:
            _deeptutor_api_origin(self.deeptutor_api_origin, dev_http=self.dev_http)
        if self.openmaic_api_origin is not None:
            _openmaic_api_origin(self.openmaic_api_origin, dev_http=self.dev_http)
        if self.signing_key_file is not None and not self.signing_key_file.is_absolute():
            raise ValueError("signing key file path must be absolute")

    @property
    def secure_cookies(self) -> bool:
        return not self.dev_http

    @property
    def session_cookie(self) -> str:
        return "merge_sid_dev" if self.dev_http else "__Host-merge_sid"

    @property
    def csrf_cookie(self) -> str:
        return "merge_csrf_dev" if self.dev_http else "__Host-merge_csrf"

    @property
    def sso_cookie(self) -> str:
        return "merge_sso_dev" if self.dev_http else "__Host-merge_sso"

    @property
    def target_origins(self) -> dict[str, str]:
        result = {}
        for origin in self.allowed_origins:
            host = urlsplit(origin).hostname or ""
            if host.startswith("classroom."):
                result["classroom"] = origin
            elif host.startswith("tutor."):
                result["tutor"] = origin
        return result


@dataclass(frozen=True)
class GatewayPrincipal:
    owner_id: str
    subject: str
    session_hash: str = field(repr=False)
    origin: str
    csrf_hash: str = field(repr=False)
    native_token_ciphertext: str | None = field(default=None, repr=False)


class GatewaySessions:
    """Local-only revocable SQLite control-plane; no raw session tokens stored."""

    def __init__(self, config: GatewayConfig):
        self.config = config
        self.root = config.state_dir.resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        if os.name != "nt":
            os.chmod(self.root, 0o700)
        self.path = self.root / "gateway-identity.sqlite3"
        with self._db() as db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                  token_hash TEXT PRIMARY KEY, subject TEXT NOT NULL,
                  origin TEXT NOT NULL, expires INTEGER NOT NULL,
                  csrf_hash TEXT NOT NULL, native_ciphertext TEXT
                );
                CREATE TABLE IF NOT EXISTS sso_codes (
                  code_hash TEXT PRIMARY KEY, target TEXT NOT NULL,
                  state_hash TEXT NOT NULL, subject TEXT NOT NULL,
                  expires INTEGER NOT NULL, native_ciphertext TEXT,
                  destination TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS login_attempts (
                  source_hash TEXT PRIMARY KEY, count INTEGER NOT NULL,
                  window_start INTEGER NOT NULL
                );
                """
            )
        if os.name != "nt":
            os.chmod(self.path, 0o600)

    @contextmanager
    def _db(self):
        db = sqlite3.connect(self.path, timeout=5.0, isolation_level=None)
        try:
            db.execute("PRAGMA busy_timeout=5000")
            yield db
        finally:
            db.close()

    def _digest(self, kind: str, value: str) -> str:
        return hmac.new(self.config.session_secret, (kind + ":" + value).encode(), hashlib.sha256).hexdigest()

    def _encrypt_native(self, token: str | None, subject: str) -> str | None:
        if token is None:
            return None
        cipher = AESGCM(hashlib.sha256(b"gateway-native-token-v1\0" + self.config.session_secret).digest())
        nonce = secrets.token_bytes(12)
        body = cipher.encrypt(nonce, token.encode("utf-8"), subject.encode("utf-8"))
        return _b64(nonce + body)

    def _decrypt_native(self, value: str | None, subject: str) -> str | None:
        if not value:
            return None
        raw = _unb64(value)
        cipher = AESGCM(hashlib.sha256(b"gateway-native-token-v1\0" + self.config.session_secret).digest())
        return cipher.decrypt(raw[:12], raw[12:], subject.encode("utf-8")).decode("utf-8")

    def issue(self, origin: str, native_token: str | None = None, *, encrypted_native: str | None = None) -> tuple[str, str]:
        if origin not in self.config.allowed_origins:
            raise ValueError("untrusted session origin")
        if native_token is not None and encrypted_native is not None:
            raise ValueError("native token and ciphertext must not both be supplied")
        token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        ciphertext = (
            encrypted_native if encrypted_native is not None
            else self._encrypt_native(native_token, self.config.local_subject)
        )
        with _LOCK, self._db() as db:
            db.execute(
                "INSERT INTO sessions VALUES (?, ?, ?, ?, ?, ?)",
                (self._digest("session", token), self.config.local_subject, origin,
                 int(time.time()) + SESSION_SECONDS, self._digest("csrf", csrf), ciphertext),
            )
        return token, csrf

    def principal(self, token: str | None, origin: str) -> GatewayPrincipal | None:
        if not token or len(token) > 256 or origin not in self.config.allowed_origins:
            return None
        with _LOCK, self._db() as db:
            row = db.execute(
                "SELECT subject, origin, expires, csrf_hash, native_ciphertext "
                "FROM sessions WHERE token_hash=?",
                (self._digest("session", token),),
            ).fetchone()
        if not row or row[1] != origin or row[2] <= int(time.time()):
            return None
        if row[0] != self.config.local_subject:
            return None
        return GatewayPrincipal(
            owner_id=row[0], subject=row[0], session_hash=self._digest("session", token),
            origin=origin, csrf_hash=row[3], native_token_ciphertext=row[4],
        )

    def rotate_csrf(self, principal: GatewayPrincipal) -> str:
        token = secrets.token_urlsafe(32)
        with _LOCK, self._db() as db:
            cursor = db.execute(
                "UPDATE sessions SET csrf_hash=? WHERE token_hash=? AND expires>?",
                (self._digest("csrf", token), principal.session_hash, int(time.time())),
            )
        if cursor.rowcount != 1:
            raise PermissionError("session expired")
        return token

    def csrf_valid(self, token: str, principal: GatewayPrincipal) -> bool:
        return hmac.compare_digest(self._digest("csrf", token), principal.csrf_hash)

    def csrf_cookie_equal(self, header: str | None, cookie: str | None) -> bool:
        return bool(header and cookie and len(header) <= 128 and len(cookie) <= 128
                    and hmac.compare_digest(header, cookie))

    def revoke_session(self, principal: GatewayPrincipal) -> None:
        with self._db() as db:
            db.execute("DELETE FROM sessions WHERE token_hash=? AND subject=?",(principal.session_hash,principal.subject))

    def revoke_all(self, subject: str) -> None:
        with _LOCK, self._db() as db:
            db.execute("DELETE FROM sessions WHERE subject=?", (subject,))
            db.execute("DELETE FROM sso_codes WHERE subject=?", (subject,))

    def has_live_owner(self, owner: str) -> bool:
        if owner != self.config.local_subject:
            return False
        with self._db() as db:
            return db.execute("SELECT 1 FROM sessions WHERE subject=? AND expires>? LIMIT 1", (owner, int(time.time()))).fetchone() is not None

    def native_token(self, principal: GatewayPrincipal) -> str | None:
        return self._decrypt_native(principal.native_token_ciphertext, principal.subject)

    def native_token_for_session(self, principal: GatewayPrincipal) -> str | None:
        """Explicit privileged extraction, never via response serialization.

        The caller MUST recheck the live session before using this native JWT.
        Only a trusted adapter or native-session handoff may call this method.
        """
        if principal.subject != self.config.local_subject:
            return None
        with _LOCK, self._db() as db:
            row = db.execute(
                "SELECT origin,expires,native_ciphertext FROM sessions WHERE token_hash=?",
                (principal.session_hash,),
            ).fetchone()
        if not row or row[0] != principal.origin or row[1] <= int(time.time()):
            return None
        return self._decrypt_native(row[2], principal.subject)

    def login_allowed(self, source: str) -> bool:
        now = int(time.time())
        fingerprint = self._digest("attempt", source)
        with _LOCK, self._db() as db:
            row = db.execute(
                "SELECT count, window_start FROM login_attempts WHERE source_hash=?", (fingerprint,)
            ).fetchone()
        return not row or row[1] + FAILED_LOGIN_WINDOW <= now or row[0] < FAILED_LOGIN_LIMIT

    def login_failure(self, source: str) -> None:
        now = int(time.time())
        fingerprint = self._digest("attempt", source)
        with _LOCK, self._db() as db:
            db.execute(
                "INSERT INTO login_attempts (source_hash,count,window_start) VALUES (?,1,?) "
                "ON CONFLICT(source_hash) DO UPDATE SET "
                "count=CASE WHEN window_start<? THEN 1 ELSE count+1 END, "
                "window_start=CASE WHEN window_start<? THEN ? ELSE window_start END",
                (fingerprint, now, now - FAILED_LOGIN_WINDOW, now - FAILED_LOGIN_WINDOW, now),
            )

    def login_success(self, source: str) -> None:
        with _LOCK, self._db() as db:
            db.execute("DELETE FROM login_attempts WHERE source_hash=?", (self._digest("attempt", source),))

    def create_sso_state(self, target: str, dest: str) -> str:
        if target not in self.config.target_origins or not sso_destination(target, dest):
            raise ValueError("invalid SSO target/destination")
        nonce, created = secrets.token_urlsafe(24), str(int(time.time()))
        data = f"{nonce}.{created}.{target}.{dest}"
        signature = _b64(hmac.new(
            self.config.session_secret, ("sso-start:" + data).encode(), hashlib.sha256
        ).digest()[:16])
        return nonce + "." + created + "." + signature

    def validate_sso_state(self, target: str, dest: str, state: str) -> bool:
        if target not in self.config.target_origins or not sso_destination(target, dest):
            return False
        if not isinstance(state, str) or len(state) > 128:
            return False
        parts = state.split(".")
        if len(parts) != 3 or not parts[1].isdigit() or len(parts[1]) != 10:
            return False
        created = int(parts[1])
        now = int(time.time())
        if not now - 120 <= created <= now + 5:
            return False
        expected = _b64(hmac.new(
            self.config.session_secret,
            ("sso-start:" + f"{parts[0]}.{parts[1]}.{target}.{dest}").encode(),
            hashlib.sha256,
        ).digest()[:16])
        return hmac.compare_digest(parts[2], expected)

    def create_sso_code(self, principal: GatewayPrincipal, target: str, dest: str, state: str) -> str:
        if not self.validate_sso_state(target, dest, state):
            raise ValueError("invalid SSO target/state")
        code = secrets.token_urlsafe(32)
        with _LOCK, self._db() as db:
            db.execute(
                "INSERT INTO sso_codes VALUES (?, ?, ?, ?, ?, ?, ?)",
                (self._digest("sso", code), target, self._digest("state", state),
                 principal.subject, int(time.time()) + SSO_CODE_SECONDS,
                 principal.native_token_ciphertext, dest),
            )
        return code

    def consume_sso_code(self, code: str, target: str, state: str) -> tuple[str | None, str]:
        if not 24 <= len(code) <= 128 or not 24 <= len(state) <= 128:
            raise PermissionError("invalid or expired one-time code")
        with _LOCK, self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                row = db.execute(
                    "SELECT target,state_hash,subject,expires,native_ciphertext,destination FROM sso_codes "
                    "WHERE code_hash=?", (self._digest("sso", code),)
                ).fetchone()
                if not row or row[0] != target or row[2] != self.config.local_subject or row[3] <= int(time.time()) or not hmac.compare_digest(
                    row[1], self._digest("state", state)
                ):
                    raise PermissionError("invalid or expired one-time code")
                if not sso_destination(target, row[5]):
                    raise PermissionError("unrecognized SSO destination")
                db.execute("DELETE FROM sso_codes WHERE code_hash=?", (self._digest("sso", code),))
                db.execute("COMMIT")
                return row[4], sso_destination(target, row[5])
            except BaseException:
                db.execute("ROLLBACK")
                raise


class OpenMaicAssertions:
    """RS256/JWKS for one configured stable owner; no unsigned identity headers."""

    def __init__(self, config: GatewayConfig):
        self.config = config
        self.private_key = None
        self.jwk = None
        self.kid = None
        if config.signing_key_file is not None:
            raw = config.signing_key_file.read_bytes()
            key = serialization.load_pem_private_key(raw, password=None)
            if not isinstance(key, rsa.RSAPrivateKey) or key.key_size < 2048:
                raise ValueError("GATEWAY_SIGNING_KEY_FILE must contain RSA >=2048-bit private key")
            self.private_key = key
            public_numbers = key.public_key().public_numbers()
            jwk = {
                "kty": "RSA", "e": _b64(public_numbers.e.to_bytes((public_numbers.e.bit_length()+7)//8, "big")),
                "n": _b64(public_numbers.n.to_bytes((public_numbers.n.bit_length()+7)//8, "big")),
            }
            thumbprint = _b64(hashlib.sha256(json.dumps(jwk, sort_keys=True, separators=(",", ":")).encode()).digest())
            self.kid = thumbprint
            self.jwk = {**jwk, "alg": "RS256", "use": "sig", "kid": thumbprint}

    def public_jwks(self) -> dict:
        if self.jwk is None:
            raise RuntimeError("OpenMAIC signing adapter not configured")
        return {"keys": [self.jwk]}

    def sign(self, principal: GatewayPrincipal) -> str:
        if self.private_key is None:
            raise RuntimeError("OpenMAIC signing adapter not configured")
        if principal.subject != self.config.local_subject or principal.origin not in self.config.allowed_origins:
            raise PermissionError("invalid gateway principal")
        now = int(time.time())
        claims = {
            "iss": self.config.issuer, "aud": "openmaic",
            "sub": principal.subject, "iat": now, "nbf": now - 1,
            "exp": now + ASSERTION_SECONDS, "jti": secrets.token_urlsafe(16),
        }
        return jwt.encode(
            claims, self.private_key, algorithm="RS256",
            headers={"kid": self.kid, "typ": "JWT"},
        )


async def deeptutor_native_login(api_origin: str, username: str, password: str) -> str:
    """Strict login with native credentials, native JWT and native status proof.

    Credential is never stored or logged. Caller must ensure this internal
    origin is operator-configured; never accept URLs from a client request.
    Any disabled native-auth, mismatched account or unavailable service fails.
    """
    timeout = httpx.Timeout(3.0, connect=1.5)
    async with httpx.AsyncClient(base_url=api_origin, timeout=timeout, follow_redirects=False, trust_env=False) as client:
        response = await client.post("/api/auth/login", json={"username": username, "password": password})
        if response.status_code != 200:
            raise PermissionError("native DeepTutor credential exchange refused")
        token = response.cookies.get("dt_token")
        if not token or len(token) > 8192 or not re.fullmatch(r"[A-Za-z0-9._-]+", token):
            raise PermissionError("native DeepTutor login did not issue dt_token")
        # Verify using DeepTutor's OWN authoritative token-decoding endpoint.
        checked = await client.get("/api/auth/status", headers={"Authorization": "Bearer " + token})
        if checked.status_code != 200:
            raise PermissionError("DeepTutor did not verify its issued session")
        info = checked.json()
        if (
            not isinstance(info, dict) or info.get("enabled") is not True
            or info.get("authenticated") is not True
            or info.get("username") != username or info.get("is_admin") is not True
        ):
            raise PermissionError("native DeepTutor identity or admin role does not match")
        return token


async def deeptutor_session_valid(api_origin: str | None, username: str, token: str) -> bool:
    """Verify an existing native credential without login, minting or refresh."""
    if not api_origin or not re.fullmatch(r"[A-Za-z0-9._-]{8,8192}", token):
        return False
    try:
        async with httpx.AsyncClient(
            base_url=api_origin, timeout=httpx.Timeout(1.5), follow_redirects=False, trust_env=False
        ) as client:
            response = await client.get("/api/auth/status", headers={"Authorization": "Bearer " + token})
        if response.status_code != 200:
            return False
        data = response.json()
        return (isinstance(data, dict) and data.get("enabled") is True
                and data.get("authenticated") is True and data.get("username") == username
                and data.get("is_admin") is True)
    except (httpx.HTTPError, ValueError):
        return False


async def deeptutor_native_status(api_origin: str | None) -> dict:
    """Public native-status probe; never claims a gateway-authenticated session."""
    if not api_origin:
        return {"mode": "not-configured", "nativeAuthEnabled": None, "nativeSessionEstablished": False}
    try:
        async with httpx.AsyncClient(
            base_url=api_origin, timeout=httpx.Timeout(1.5), follow_redirects=False, trust_env=False
        ) as client:
            response = await client.get("/api/auth/status")
        if response.status_code != 200:
            return {"mode": "upstream-unavailable", "nativeAuthEnabled": None, "nativeSessionEstablished": False}
        data = response.json()
        if not isinstance(data, dict) or type(data.get("enabled")) is not bool:
            raise ValueError("invalid native status")
        return {
            "mode": "native-credentials-only",
            "nativeAuthEnabled": data["enabled"],
            "nativeSessionEstablished": False,
        }
    except (httpx.HTTPError, ValueError):
        return {"mode": "upstream-unavailable", "nativeAuthEnabled": None, "nativeSessionEstablished": False}
