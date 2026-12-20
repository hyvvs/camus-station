"""Short-lived, read-only passage scopes for native learning consumers.

Reader handles and reviewed generation handles are independent. Neither one
replaces a fresh native grant, citation or destination check.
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
        self.running = set()

    def issue(self, binding, ttl):
        key = secrets.token_urlsafe(32)
        self.pending[key] = (binding, monotonic()+ttl)
        while len(self.pending) > 256:
            self.pending.popitem(last=False)
        return key

    async def read(self, service, principal, snapshot, row, action, options, revalidate, execute, *, selection=None):
        from source_turn import GenerationGuard, checked_generation, route
        pin = action in {"pin-review","pin"}
        course = action in {"course-review","course"}
        lesson = course or action in {"lesson-review","lesson"}
        review = action in {"review","pin-review","lesson-review","course-review"}
        turn = pin or lesson or action in {"review","generate"}
        if pin or lesson:
            require(snapshot.get("intent")=="single-turn",400)
        require(turn or action in {"open", "search", "verify"}, 404)
        required = {"recipient", "first", "last", "sha256", "mode"}
        if turn:
            required.update(("question", "citation"))
            if not review:
                required.add("scope")
        elif action == "search":
            required.update(("scope", "query"))
        elif action == "verify":
            required.update(("scope", "citation"))
        if pin and "remember" in options:
            require(type(options["remember"]) is bool,400)
            required.add("remember")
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
        purpose = "read"
        if turn:
            require(pair in {("tutor","conversation"), ("classroom","stage")}, 400)
            question = options["question"]
            require(isinstance(question, str) and question.strip() and len(question)<=1000, 400)
            model = await route(service, principal, pair[0])
            purpose = ["turn", options["citation"], question, model["stamp"]]
            if pin:
                require(pair[0]=="tutor",400)
                prior = await service.app.state.bound_chats.native(principal,recipient)
                require(selection is not None and len(selection.references)==1,400)
                # Retain the requested pointer as well as the resolved identity.
                # General's empty workspace ID resolves to a concrete native ID.
                purpose.extend(["pin", prior, options.get("remember",False), selection.references[0].to_payload()])
            if lesson:
                require(pair[0]=="classroom" and mode=="sources-only",400)
                purpose.append("course" if course else "lesson")
                if course:
                    await service.app.state.source_courses.ready(service,principal)
        binding = digest([principal.session_hash, snapshot, row["sourceId"], destination, mode, first, last, sha, purpose])

        def check_scope():
            if action!="open" and not review:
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
        elif action == "verify" or turn:
            candidate = options["citation"]
            require(isinstance(candidate, dict) and set(candidate) == {"page","start","quote","citationId"}, 400)
            params.update(passage(dict(candidate, first=first, last=last), first, last), first=first, last=last)
        operation = "verify" if turn else ("status" if action == "open" else action)
        result = await execute(operation, params, current)
        await current()
        require(isinstance(result, dict) and result.get("sha256") == sha)
        require(type(result.get("total")) is int and result["total"] >= last, 416)
        output = dict(mode=mode, recipient=recipient.to_payload(), first=first, last=last, sha256=sha,
                      provenance="selected-source")

        if action == "open":
            return dict(output, scope=self.issue(binding,900))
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
        if review:
            return dict(output, scope=self.issue(binding,300), model=model["model"], provider=model["provider"])
        if action in {"generate","pin","lesson","course"}:
            # Claim synchronously after the last await. A concurrent submit or
            # retry must not produce another provider charge.
            check_scope()
            key = options["scope"]
            require(key not in self.running)
            self.running.add(key)
            try:
                if pin:
                    require(await route(service,principal,"tutor")==model)
                    await current()
                    return await service.app.state.bound_chats.bind(
                        principal, recipient, snapshot, row, options, model, prior, selection)
                guarded = GenerationGuard(current)
                answer = await checked_generation(service, principal, pair[0], model, options, verified, guarded,
                                                  lesson=lesson, recipient=recipient)
                # Reopen the original after generation, including byte checks
                # for metadata-only Classroom files. Never trust a cached quote.
                final = await execute("verify", params, guarded)
                await guarded()
                require(final.get("sha256") == sha and final.get("citation") == result["citation"])
                require(final.get("text") == result["text"])
                require(await route(service, principal, pair[0]) == model)
                await guarded()
                if course:
                    async def checkpoint():
                        await guarded()
                        require(await route(service,principal,"classroom")==model)
                        reopened = await execute("verify",params,guarded)
                        require(reopened.get("sha256")==sha and reopened.get("citation")==result["citation"])
                        require(reopened.get("text")==result["text"])
                        await guarded()
                    return await service.app.state.source_courses.start(
                        service,principal,answer,options,verified,checkpoint,snapshot,selection,model)
                if lesson:
                    from study_lesson import save_lesson
                    return await save_lesson(service,principal,answer,options,verified,guarded,snapshot,selection)
                return dict(output, citation=verified, answer=answer)
            finally:
                self.running.discard(key)
                self.pending.pop(key, None)
        return dict(output, citation=verified)
