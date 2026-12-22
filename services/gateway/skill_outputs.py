"""Owner-selected snapshots in the existing encrypted record store.

Each Partner writer has one operation. It cannot read, choose a path, replace
a record, or use another channel's approval.
"""
from datetime import datetime, timezone
import hmac
import re
import secrets
from sqlite3 import Error as StorageError

from fastapi import Depends, HTTPException, Request, Response

from credential_vault import RevisionConflict
from personal_skills import instructions, validate
from skill_guidance import CARD_WRITERS, WRITERS, available, packages_lock, policy_lock, stamp
from skill_registry import SkillNotFound

KIND = "skill-shelf"
KEY = re.compile("[0-9a-f]{64}")
OUTPUTS = {"tutor", "classroom", "replies"}


def text_only(value):
    if (not isinstance(value, str) or not value.strip() or re.search(r"[\0\ud800-\udfff]", value)
            or len(value.encode()) > 128*1024):
        raise HTTPException(400, "Select up to 128 KiB of plain text.")
    return value


def snapshot(data):
    kind = data.get("kind")
    if kind == "trial":
        if (set(data) != {"kind","engine","model","provider","instructions","question","text"}
                or data["engine"] not in ("tutor","classroom")):
            raise HTTPException(400, "Choose a completed trial.")
        for field, limit in (("model",256), ("provider",256), ("question",2000), ("instructions",16000)):
            if len(text_only(data[field])) > limit:
                raise HTTPException(400, "Choose a shorter trial.")
        return dict(data, text=text_only(data["text"]))
    if kind == "version":
        if set(data) != {"kind", "handle", "description", "instructions"}:
            raise HTTPException(400, "Save just the skill text.")
        handle, description, body, _ = validate({k:v for k,v in data.items() if k != "kind"} |
                                                {"destinations":["tutor"]})
        return dict(kind=kind, handle=handle, description=description, instructions=body)
    if kind in ("file", "page") and set(data) - {"label"} == {"kind", "sourceId", "artifactId"}:
        # A bookmark is not a read grant. Resolve it against the current
        # visible reply and authenticated file route on every open.
        source, artifact = data["sourceId"], data["artifactId"]
        if (isinstance(source, str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,256}", source)
                and isinstance(artifact, str) and KEY.fullmatch(artifact)):
            link = dict(kind=kind, sourceId=source, artifactId=artifact)
            if "label" in data:
                label = data["label"]
                if (not isinstance(label, str) or not 1 <= len(label.strip()) <= 80 or
                        re.search(r"[\x00-\x1f\x7f\ud800-\udfff]", label)):
                    raise HTTPException(400, "Use a short private label.")
                link["label"] = label.strip()
            return link
        raise HTTPException(400, "Choose a file or page from Chat.")
    if kind in ("lessons", "notes", "skills", "sessions") and set(data) == {"kind", "sourceId"}:
        # IDs are opaque catalog keys. The reader must resolve them against
        # the current list. Never save a destination URL, title or source text.
        key = data["sourceId"]
        if kind == "sessions" and (not isinstance(key, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,256}", key)):
            raise HTTPException(400, "Choose an original Classroom run.")
        if (isinstance(key, str) and key not in (".", "..") and len(key) <= 1536
                and re.fullmatch(r"(?:[a-zA-Z0-9_.!~*'()-]|%[0-9A-F]{2})+", key)):
            return dict(kind=kind, sourceId=key)
        raise HTTPException(400, "Choose an item from the current list.")
    if isinstance(kind, str) and kind in OUTPUTS and set(data) == {"kind", "text"}:
        return dict(kind=kind, text=text_only(data["text"]))
    raise HTTPException(400, "Choose a version or a text result.")


def store(vault, owner, key, fields):
    value = dict(fields, savedAt=datetime.now(timezone.utc).isoformat())
    try:
        return vault.put(owner, KIND, key, value, 0)
    except RevisionConflict:
        prior = vault.get(owner, KIND, key)
        if prior and {k:prior.get(k) for k in fields} == fields:
            return prior
        raise HTTPException(409, "This answer was already handled.") from None


def summary(row):
    return {k:row[k] for k in ("id", "revision", "kind", "savedAt", "handle", "description", "sourceId", "channel", "label", "engine") if k in row}


def register_outputs(app, library, csrf, current):
    @app.post("/internal/skills/partner-answer", include_in_schema=False)
    async def partner_answer(request: Request, response: Response):
        response.headers["Cache-Control"] = "private, no-store"
        cfg = library.config
        if (not cfg.local_workspace or not cfg.continuous_frontend or len(cfg.internal_secret) < 32
                or request.query_params or not hmac.compare_digest(cfg.internal_secret.encode(),
                        request.headers.get("x-camus-reader", "").encode())):
            raise HTTPException(404, "Not found")
        data = await instructions(request, limit=280*1024)
        alias, run = data.get("id"), data.get("run")
        if (set(data) != {"owner","id","run","text"} or data["owner"] != cfg.local_username
                or not isinstance(alias, str) or not re.fullmatch("cs-[a-z-]+-[0-9a-f]{20}", alias)
                or alias[3:-21] not in WRITERS
                or not isinstance(run, str) or not KEY.fullmatch(run)):
            raise HTTPException(409, "Check the private Partner selection.")
        owner = cfg.local_subject
        answer = text_only(data["text"])
        try:
            with packages_lock, policy_lock:
                if not available(cfg, owner, "partner", [alias]):
                    raise HTTPException(409, "Review Partner saving in Skills.")
                store(app.state.connection_vault, owner, stamp(owner, alias, run),
                      dict(kind="card" if alias[3:-21] in CARD_WRITERS else "partner",
                           channel=WRITERS[alias[3:-21]], text=answer))
        except (ValueError, KeyError, OSError, StorageError, SkillNotFound):
            raise HTTPException(409, "Could not save this answer.") from None
        return {"saved": True}

    @app.post("/gateway/skill-library/saved/{action}")
    async def saved(action: str, request: Request, response: Response, principal=Depends(csrf)):
        response.headers["Cache-Control"] = "private, no-store"
        cfg, owner, vault = library.config, principal.owner_id, app.state.connection_vault
        if (not cfg.local_workspace or not cfg.continuous_frontend or cfg.local_subject != owner
                or principal.origin != cfg.authority_origin or request.query_params):
            raise HTTPException(403, "Use your personal library in General.")
        data = await instructions(request, limit=280*1024)
        if current(request).session_hash != principal.session_hash:
            raise HTTPException(401, "Session changed. Reopen Skills.")
        try:
            if action == "save":
                return summary(store(vault, owner, secrets.token_hex(32), snapshot(data)))
            if action == "list" and set(data) <= {"before"}:
                before = data.get("before")
                if before is not None and (not isinstance(before, str) or not KEY.fullmatch(before)):
                    raise HTTPException(400, "Refresh your saved items.")
                return [summary(row) for row in vault.creations(owner, KIND, before)]
            key = data.get("id")
            if (action not in ("open","remove") or set(data) != {"id","revision"}
                    or not isinstance(key, str) or not KEY.fullmatch(key) or type(data["revision"]) is not int):
                raise HTTPException(400, "Select a saved item.")
            row = vault.get(owner, KIND, key)
            if not row or not row.get("kind") or row["revision"] != data["revision"]:
                raise HTTPException(409, "This copy changed. Refresh your saved items.")
            if action == "open":
                return row
            if row["kind"] in ("partner","card"):
                # Keep only an empty receipt. A redelivered job cannot recreate deleted text.
                vault.put(owner, KIND, key, {}, row["revision"])
            else:
                vault.delete(owner, KIND, key, row["revision"])
            return {"removed": True}
        except (OSError, StorageError, ValueError, KeyError):
            raise HTTPException(409, "Could not access saved items. Refresh and try again.") from None
