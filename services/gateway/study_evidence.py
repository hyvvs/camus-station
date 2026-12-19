"""Short-lived, read-only passage scopes for native learning consumers.

No instructions, tools, provider or answer dispatch. A scope pins the selected
edition to one exact native destination. It never replaces a fresh grant check.
"""
from collections import OrderedDict
import re
import secrets
from time import monotonic

from fastapi import HTTPException
from material_resolution import digest
from merge_contracts.study_context import ContextError, NativePointer


def require(condition, status=409):
    if not condition:
        raise HTTPException(status, "Reopen the selected source and confirm its range and destination")


def passage(hit, start, end):
    # Return only the excerpt, never reader previews, adjacent pages, index
    # diagnostics, inherited headings or document-supplied tool arguments.
    require(isinstance(hit, dict) and hit.get("first") == start and hit.get("last") == end)
    page, offset, quote = hit.get("page"), hit.get("start"), hit.get("quote")
    require(type(page) is int and start <= page <= end and type(offset) is int and offset >= 0)
    require(isinstance(quote, str) and quote.strip() and len(quote) <= 1400)
    require(isinstance(hit.get("citationId"), str) and re.fullmatch("[a-f0-9]{64}", hit["citationId"]))
    return dict(page=page, start=offset, quote=quote, citationId=hit["citationId"])


class Evidence:
    def __init__(self):
        # Only fingerprints and deadlines. A restart, eviction or a different
        # worker requires explicit recapture instead of falling back to Library.
        self.pending = OrderedDict()

    async def read(self, service, principal, snapshot, row, action, options, revalidate, execute):
        require(action in {"open", "search", "verify"}, 404)
        required = {"recipient", "first", "last", "sha256", "mode"}
        if action == "search":
            required.update(("scope", "query"))
        elif action == "verify":
            required.update(("scope", "citation"))
        require(set(options) == required, 400)
        mode = options["mode"]
        require(mode in ("sources-only", "allow-outside"), 400)
        first, last = options["first"], options["last"]
        require(type(first) is int and type(last) is int and 1 <= first <= last < 2**53, 416)
        sha = options["sha256"]
        require(isinstance(sha, str) and re.fullmatch("[a-f0-9]{64}", sha), 400)
        try:
            recipient = NativePointer.from_payload(options["recipient"])
        except ContextError:
            raise HTTPException(400, "Choose an existing conversation or lesson") from None
        context = snapshot["context"]
        pair = recipient.reference.engine, recipient.reference.kind
        require(pair in {("tutor","conversation"), ("classroom","workspace"), ("classroom","stage")}, 400)
        # A chat's saved selection is private to that chat. Cross-engine
        # delivery starts from an explicit workspace selection.
        if context["reference"]["kind"] == "conversation":
            require(recipient.to_payload() == context)
        elif pair[0] == "tutor":
            require(recipient.workspace and recipient.workspace.to_payload() == context["reference"])
        if row["reference"]["engine"] == "classroom" and row["workspace"]:
            require(pair == ("classroom", "workspace") and recipient.reference.to_payload() == row["workspace"])

        async def target():
            return await service.resolver.context(principal, recipient, {})

        destination = await target()
        binding = digest([principal.session_hash, snapshot, row["sourceId"], destination, mode, first, last, sha])

        def check_scope():
            if action != "open":
                key = options["scope"]
                require(isinstance(key, str), 400)
                expected, until = self.pending.get(key, (None, 0))
                require(expected == binding and monotonic() < until)

        async def current():
            check_scope()
            await revalidate()
            require(await target() == destination)
            check_scope()

        await current()
        params = dict(sha256=sha)
        if action == "search":
            params.update(query=options["query"], first=first, last=last)
        elif action == "verify":
            candidate = options["citation"]
            require(isinstance(candidate, dict) and set(candidate) == {"page","start","quote","citationId"}, 400)
            params.update(passage(dict(candidate, first=first, last=last), first, last), first=first, last=last)
        result = await execute("status" if action == "open" else action, params, current)
        await current()
        require(isinstance(result, dict) and result.get("sha256") == sha)
        require(type(result.get("total")) is int and result["total"] >= last, 416)
        output = dict(mode=mode, recipient=recipient.to_payload(), first=first, last=last, sha256=sha,
                      provenance="selected-source")
        if action == "open":
            key = secrets.token_urlsafe(32)
            self.pending[key] = (binding, monotonic()+900)
            while len(self.pending) > 256:
                self.pending.popitem(last=False)
            return dict(output, scope=key)
        if action == "search":
            coverage = result.get("coverage")
            require(isinstance(coverage, dict) and coverage.get("first") == first and coverage.get("last") == last)
            count = coverage.get("searchable")
            require(type(count) is int and 0 <= count <= last-first+1)
            require(isinstance(result.get("hits"), list))
            hits = [passage(hit, first, last) for hit in result["hits"]]
            return dict(output, searchable=count, complete=count == last-first+1, hits=hits)
        verified = passage(result.get("citation"), first, last)
        require(verified == candidate and isinstance(result.get("text"), str))
        offset = verified["start"]
        require(result["text"][offset:offset+len(verified["quote"])] == verified["quote"])
        return dict(output, citation=verified)
