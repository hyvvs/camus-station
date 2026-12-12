"""Official, application-specific Sign in with ChatGPT. No native-token import.

Public protocol sources are linked in docs/CHATGPT-LOGIN.md. The only production
network destinations here are OpenAI's documented issuer and public API.
"""
from __future__ import annotations
import asyncio
import base64
import hashlib
import hmac
import json
import logging
import secrets
import re
import threading
import time
from urllib.parse import urlencode, urlsplit
import httpx
import jwt
from credential_vault import CredentialVault, RevisionConflict

ISSUER = "https://auth.openai.com"
RESOURCE = "https://api.openai.com/v1"
AUTHORIZE = ISSUER + "/api/accounts/authorize"
TOKEN = ISSUER + "/api/accounts/oauth/token"
SCOPES = "openid profile email offline_access resource.invoke chatgpt.tokens.use.direct"
PLAN_SCOPE = "chatgpt.tokens.use.direct"
TERMINAL_REFRESH_ERRORS = frozenset({"invalid_grant", "invalid_refresh_token", "token_expired", "refresh_token_expired", "refresh_token_invalidated", "refresh_token_reused"})
logger = logging.getLogger(__name__)


class ConnectionError(ValueError):
    def __init__(self, code, message, status=400):
        self.code, self.status = code, status
        super().__init__(message)


def safe_token_error(response):
    try:
        value=response.json()
        code = value.get("error") if isinstance(value,dict) else None
    except ValueError:
        code = None
    if isinstance(code, dict):
        code = code.get("code")
    code = code if isinstance(code, str) else None
    if code in TERMINAL_REFRESH_ERRORS:
        return ConnectionError(code, "Reconnect ChatGPT in Settings > Connections & models, then retry your message.", 401)
    if response.status_code == 429 or response.status_code >= 500 or code == "temporarily_unavailable":
        return ConnectionError("temporarily_unavailable", "ChatGPT is temporarily unavailable. Your saved authorization has been kept. Try again shortly.", 503)
    if code == "invalid_client":
        return ConnectionError(code, "ChatGPT could not verify this app registration. Try reconnecting the saved account in Settings > Connections & models.", 502)
    code = code if code in {"access_denied"} else "connection_failed"
    return ConnectionError(code, "ChatGPT could not complete this connection. Try signing in again.", 502)


class ChatGPTService:
    def __init__(self, vault: CredentialVault, app_name: str, callback_port=1459, transport=None, listener=None):
        self.vault, self.app_name, self.port = vault, app_name, callback_port
        self.transport, self.listener = transport, listener
        self.jobs = {}
        self.guard = threading.RLock()
        self.discovery = None

    def client(self):
        return httpx.AsyncClient(timeout=25, follow_redirects=False, trust_env=False, transport=self.transport)

    async def document(self, url):
        parsed = urlsplit(url)
        if parsed.scheme != "https" or parsed.netloc != "auth.openai.com" or parsed.fragment:
            raise ConnectionError("issuer_configuration", "The account issuer configuration is invalid.", 502)
        async with self.client() as client:
            result = await client.get(url)
        if result.status_code != 200 or len(result.content) > 2 * 1024 * 1024:
            raise ConnectionError("issuer_unavailable", "ChatGPT sign-in is temporarily unavailable.", 503)
        value=result.json()
        if not isinstance(value,dict):raise ConnectionError("issuer_configuration","The account issuer configuration is invalid.",502)
        return value

    async def metadata(self):
        if self.discovery is None:
            doc = await self.document(ISSUER + "/.well-known/openid-configuration")
            if doc.get("issuer") != ISSUER or not doc.get("jwks_uri"):
                raise ConnectionError("issuer_configuration", "The account issuer configuration is invalid.", 502)
            self.discovery = doc
        return self.discovery

    async def identity(self, token, client_id, nonce=None):
        stage="header"
        try:
            header = jwt.get_unverified_header(token)
            if header.get("alg") not in {"RS256", "ES256"}:
                raise ValueError("unsupported signature")
            stage="published_key"
            keys = await self.document((await self.metadata())["jwks_uri"])
            key = next(k for k in keys["keys"] if k.get("kid") == header.get("kid") and k.get("use", "sig") == "sig")
            stage="signature_and_claims"
            parsed = jwt.decode(token, jwt.PyJWK.from_dict(key).key, algorithms=[header["alg"]],
                                issuer=ISSUER, audience=client_id, options={"require": ["iss", "aud", "exp", "iat", "sub"]}, leeway=15)
            stage="subject"
            if not isinstance(parsed.get("sub"), str) or not parsed["sub"]:
                raise ValueError("missing subject")
            stage="nonce"
            if nonce is not None and not hmac.compare_digest(str(parsed.get("nonce", "")), nonce):
                raise ValueError("invalid nonce")
            stage="authorized_party"
            if isinstance(parsed.get("aud"), list) and len(parsed["aud"]) > 1 and parsed.get("azp") != client_id:
                raise ValueError("invalid authorized party")
            return parsed
        except (ValueError, KeyError, StopIteration, jwt.PyJWTError) as error:
            category = type(error).__name__ if isinstance(error, jwt.PyJWTError) else "claim_or_key_mismatch"
            logger.warning("ChatGPT identity validation failed: %s/%s", stage, category)
            raise ConnectionError("identity_invalid", "ChatGPT identity could not be verified. Start a new sign-in.", 401) from None

    def accounts(self, owner):
        active = self.vault.get(owner, "preferences", "chatgpt") or {}
        return [{"id": x["id"], "revision": x["revision"], "email": x.get("email", ""),
                 "label": x.get("label", "ChatGPT account"), "connected": bool(x.get("access_token")),
                 "planUsage": PLAN_SCOPE in x.get("scopes", []), "active": active.get("account") == x["id"]}
                for x in self.vault.list(owner, "chatgpt")]

    def begin(self, owner, account_id=None):
        account = self.vault.get(owner, "chatgpt", account_id) if account_id else None
        if account_id and not account:
            raise ConnectionError("not_found", "The selected account is unavailable.", 404)
        if self.listener is not None:
            self.listener()
        now = time.time()
        with self.guard:
            self.jobs = {id: job for id, job in self.jobs.items() if job["expires"] > now}
            if sum(j["owner"] == owner and j["phase"] == "waiting" for j in self.jobs.values()) >= 3 or len(self.jobs) >= 128:
                raise ConnectionError("attempt_limit", "Finish or cancel your current sign-in first.", 429)
            id, state, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(4))
            callback = f"http://127.0.0.1:{self.port}/auth/callback"
            self.jobs[id] = dict(owner=owner, state=state, nonce=nonce, verifier=verifier, callback=callback,
                                 expires=now + 600, phase="waiting", account=account, message="Waiting for browser sign-in")
        client_id = account["client_id"] if account else "dynamic_agent_client"
        query = dict(client_id=client_id, ext_agent_host_id=self.vault.host_id(), response_type="code",
                     redirect_uri=callback, scope=SCOPES, resource=RESOURCE, state=state, nonce=nonce,
                     code_challenge_method="S256", code_challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("="))
        if not account:
            query["agent_name_hint"] = self.app_name
        elif account.get("id_token"):
            query["id_token_hint"] = account["id_token"]
        return {"attempt": id, "authorizeUrl": AUTHORIZE + "?" + urlencode(query)}

    def status(self, owner, id):
        with self.guard:
            job = self.jobs.get(id)
            if not job or job["owner"] != owner:
                raise ConnectionError("not_found", "Sign-in attempt not found.", 404)
            if job["expires"] <= time.time() and job["phase"] in {"waiting", "exchanging"}:
                job.update(phase="expired", message="Sign-in expired. Start again.")
            return {"phase": job["phase"], "message": job["message"]}

    def cancel(self, owner, id=None):
        with self.guard:
            for key, job in self.jobs.items():
                if job["owner"] == owner and (id is None or key == id) and job["phase"] in {"waiting", "exchanging"}:
                    job.update(phase="cancelled", message="Sign-in cancelled")

    async def complete(self, query):
        state = query.get("state", "")
        with self.guard:
            job = next((j for j in self.jobs.values() if hmac.compare_digest(j["state"], state)), None) if isinstance(state, str) and re.fullmatch(r"[A-Za-z0-9_-]{20,128}",state) else None
            if not job or job["phase"] != "waiting" or job["expires"] <= time.time():
                raise ConnectionError("invalid_state", "This sign-in attempt is invalid or expired.", 403)
            job["phase"] = "exchanging"
        try:
            if query.get("error"):
                raise ConnectionError("consent_declined", "ChatGPT connection was not approved. Other providers remain available.")
            issued = query.get("client_id") or (job["account"] or {}).get("client_id")
            if not isinstance(issued, str) or not 1 <= len(issued) <= 256 or issued == "dynamic_agent_client":
                raise ConnectionError("registration_incomplete", "ChatGPT registration did not return an application ID.")
            if job["account"] and issued != job["account"]["client_id"]:
                raise ConnectionError("registration_mismatch", "The returned registration does not match this account.", 403)
            code = query.get("code")
            if not isinstance(code, str) or not 1 <= len(code) <= 8192:
                raise ConnectionError("code_missing", "ChatGPT sign-in did not return an authorization code.")
            async with self.client() as client:
                response = await client.post(TOKEN, data=dict(grant_type="authorization_code", client_id=issued, code=code,
                                             code_verifier=job["verifier"], redirect_uri=job["callback"], resource=RESOURCE))
            if response.status_code != 200:
                raise safe_token_error(response)
            tokens = response.json()
            if not isinstance(tokens,dict):raise ConnectionError("token_invalid","The account connection response was invalid.",502)
            identity = await self.identity(tokens.get("id_token", ""), issued, job["nonce"])
            if job["account"] and identity["sub"] != job["account"]["subject"]:
                raise ConnectionError("account_mismatch", "Sign in with the selected ChatGPT account.", 403)
            if not tokens.get("access_token") or str(tokens.get("token_type", "")).lower() != "bearer":
                raise ConnectionError("token_invalid", "ChatGPT did not return a usable connection.", 502)
            scopes = str(tokens.get("scope", "")).split()
            email = identity.get("email", "") if isinstance(identity.get("email", ""), str) else ""
            existing = next((a for a in self.vault.list(job["owner"], "chatgpt") if a["client_id"] == issued), None)
            if existing and existing["subject"] != identity["sub"]:
                raise ConnectionError("account_mismatch", "The registration belongs to another account.", 403)
            value = dict(**{k:v for k,v in (existing or {}).items() if k not in {"id","revision","issuer","subject","client_id","email","label","scopes","access_token","refresh_token","id_token","expires_at","earliest_refresh_at"}}, issuer=ISSUER, subject=identity["sub"], client_id=issued, email=email, label=(existing or {}).get("label") or ((email or "ChatGPT")+" / "+hashlib.sha256(issued.encode()).hexdigest()[:6]),
                         scopes=scopes, access_token=tokens["access_token"], refresh_token=tokens.get("refresh_token"),
                         id_token=tokens["id_token"], expires_at=time.time() + min(max(int(tokens.get("expires_in", 3600)), 1), 86400),
                         earliest_refresh_at=tokens.get("earliest_refresh_at", 0))
            with self.guard:
                if job["phase"] != "exchanging" or job["expires"] <= time.time():
                    raise ConnectionError("attempt_cancelled", "This sign-in attempt was cancelled or expired.")
                id = existing["id"] if existing else "chatgpt-" + secrets.token_hex(16)
                saved = self.vault.put(job["owner"], "chatgpt", id, value, existing["revision"] if existing else 0)
                active = self.vault.get(job["owner"], "preferences", "chatgpt") or {"revision": 0}
                self.vault.put(job["owner"], "preferences", "chatgpt", {"account": saved["id"]}, active["revision"])
                if job.get("native_ciphertext"):
                    saved=self.vault.put(job["owner"],"chatgpt",id,{**saved,"native_ciphertext":job["native_ciphertext"]},saved["revision"])
                job.update(account_id=id,phase="connected", message="ChatGPT connected" if PLAN_SCOPE in scopes else "Account linked. ChatGPT plan usage was not enabled.")
                job.pop("verifier", None)
                job.pop("nonce", None)
            return {"phase": job["phase"], "planUsage": PLAN_SCOPE in scopes}
        except (httpx.HTTPError, ValueError, KeyError, TypeError, jwt.PyJWTError) as error:
            safe = error if isinstance(error, ConnectionError) else ConnectionError("connection_failed", "ChatGPT could not complete sign-in. Try again.", 502)
            with self.guard:
                if job["phase"] == "exchanging":
                    job.update(phase="failed", message=str(safe), error_code=safe.code)
                    logger.warning("ChatGPT sign-in failed: %s", safe.code)
                job.pop("verifier", None)
                job.pop("nonce", None)
            raise safe from None

    async def access(self, owner, id):
        holder = secrets.token_hex(16)
        deadline = time.monotonic() + 30
        while not self.vault.acquire(owner, id, holder, seconds=90):
            if time.monotonic() > deadline:
                raise ConnectionError("connection_busy", "The account connection is being renewed. Try again.", 503)
            await asyncio.sleep(.05)
        try:
            record = self.vault.get(owner, "chatgpt", id)
            if not record or not record.get("access_token"):
                raise ConnectionError("sign_in_required", "Reconnect your ChatGPT account.", 401)
            if PLAN_SCOPE not in record.get("scopes", []):
                raise ConnectionError("plan_not_enabled", "Enable ChatGPT plan usage or choose another provider.", 403)
            if record["expires_at"] > time.time() + 90:
                return record["access_token"]
            if not record.get("refresh_token"):
                raise ConnectionError("sign_in_required", "Reconnect your ChatGPT account.", 401)
            try:
                async with self.client() as client:
                    response = await client.post(TOKEN, data=dict(grant_type="refresh_token", client_id=record["client_id"],
                                                  refresh_token=record["refresh_token"], resource=RESOURCE))
            except httpx.HTTPError:
                raise ConnectionError("temporarily_unavailable", "ChatGPT renewal is temporarily unavailable. Your saved authorization has been kept. Try again shortly.", 503) from None
            if response.status_code != 200:
                error = safe_token_error(response)
                if error.code in TERMINAL_REFRESH_ERRORS:
                    self.vault.put(owner, "chatgpt", id, {**record, "access_token": None, "refresh_token": None, "id_token": None}, record["revision"])
                # Only allowlisted codes, never issuer text, tokens or account identifiers.
                logger.warning("ChatGPT renewal rejected: %s", error.code)
                raise error
            data = response.json()
            if not isinstance(data,dict):raise ConnectionError("token_invalid","The account renewal response was invalid.",502)
            if not data.get("access_token") or not data.get("refresh_token"):
                raise ConnectionError("token_invalid", "ChatGPT returned an incomplete renewal. Reconnect the account.", 502)
            if data.get("id_token"):
                identity = await self.identity(data["id_token"], record["client_id"])
                if identity["sub"] != record["subject"]:
                    raise ConnectionError("account_mismatch", "Account renewal identity did not match.", 403)
            value = {**record, "access_token": data["access_token"], "refresh_token": data["refresh_token"],
                     "id_token": data.get("id_token", record.get("id_token")),
                     "scopes": str(data["scope"]).split() if "scope" in data else record["scopes"],
                     "expires_at": time.time() + min(max(int(data.get("expires_in", 3600)), 1), 86400)}
            saved = self.vault.put(owner, "chatgpt", id, value, record["revision"])
            if PLAN_SCOPE not in saved["scopes"]:
                raise ConnectionError("plan_not_enabled", "ChatGPT plan usage is no longer enabled.", 403)
            return saved["access_token"]
        finally:
            self.vault.release(owner, id, holder)

    async def models(self, owner, id):
        access = await self.access(owner, id)
        async with self.client() as client:
            response = await client.get(RESOURCE + "/models", headers={"Authorization": "Bearer " + access})
        if response.status_code != 200:
            raise ConnectionError("models_unavailable", "The account model list is unavailable. Check your connection and usage limit.", 502)
        data = response.json()
        if not isinstance(data,dict) or not isinstance(data.get("models"),list):raise ConnectionError("models_unavailable","The account model list was invalid.",502)
        return [{"id": x["slug"], "name": x.get("display_name") or x["slug"]} for x in data.get("models", [])
                if isinstance(x, dict) and isinstance(x.get("slug"), str) and x.get("visibility") == "list" and 1<=len(x["slug"])<=256]

    async def sign_out(self,owner):
        records=[r for r in self.vault.list(owner,"chatgpt") if r.get("access_token") or r.get("refresh_token")]
        async def end(record):
            try:return (await asyncio.wait_for(self.disconnect(owner,record["id"]),timeout=10))["remoteRevocationConfirmed"]
            except (asyncio.TimeoutError,ConnectionError,RevisionConflict,httpx.HTTPError):
                # Incrementing the record revision also prevents an earlier
                # in-flight refresh from writing credentials back after logout.
                for _ in range(3):
                    current=self.vault.get(owner,"chatgpt",record["id"])
                    if not current:return False
                    try:
                        self.vault.put(owner,"chatgpt",record["id"],{**current,"access_token":None,"refresh_token":None,"id_token":None},current["revision"])
                        break
                    except RevisionConflict:continue
                return False
        results=await asyncio.gather(*(end(record) for record in records))
        return all(results)

    async def disconnect(self, owner, id):
        holder=secrets.token_hex(16);deadline=time.monotonic()+30
        while not self.vault.acquire(owner,id,holder,seconds=90):
            if time.monotonic()>deadline:raise ConnectionError("connection_busy","The account connection is being renewed. Try again.",503)
            await asyncio.sleep(.05)
        try:
            return await self._disconnect(owner,id)
        finally:self.vault.release(owner,id,holder)

    async def _disconnect(self, owner, id):
        self.cancel(owner)
        record = self.vault.get(owner, "chatgpt", id)
        if not record:
            raise ConnectionError("not_found", "Account not found.", 404)
        confirmed = not record.get("refresh_token")
        if record.get("refresh_token"):
            try:
                endpoint = (await self.metadata()).get("revocation_endpoint", "")
                if urlsplit(endpoint).scheme != "https" or urlsplit(endpoint).netloc != "auth.openai.com":
                    raise ConnectionError("issuer_configuration", "Revocation endpoint is unavailable.", 502)
                for delay in [0, .2, .5]:
                    await asyncio.sleep(delay)
                    async with self.client() as client:
                        response = await client.post(endpoint, data=dict(token=record["refresh_token"], token_type_hint="refresh_token", client_id=record["client_id"]))
                    if response.status_code == 200:
                        confirmed = True
                        break
                    if response.status_code < 500:
                        break
            except (httpx.HTTPError, ConnectionError, ValueError):
                pass
        self.vault.put(owner, "chatgpt", id, {**record, "access_token": None, "refresh_token": None, "id_token": None}, record["revision"])
        return {"disconnected": True, "remoteRevocationConfirmed": confirmed,
                "message": "Disconnected" if confirmed else "Disconnected locally. Remote revocation was not confirmed; disconnect the app in ChatGPT Settings."}
