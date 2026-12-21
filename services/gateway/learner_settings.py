"""Owner choices for source-bound study. Never ingest messages, scores or model output."""
import re
import secrets
import time
import unicodedata

from fastapi import Depends, HTTPException, Request
from fastapi.responses import JSONResponse

from credential_vault import RevisionConflict
from material_resolution import digest
from teaching_events import session_limits
from teaching_path import older_results, path_scope, practice_options, read_path
from merge_contracts.study_context import ContextError, NativePointer


KIND = "study-teaching"
# Only these closed choices can become instructions. Never interpolate a
# subject label, a native identifier, an observation or the settings record.
# A learner can opt out of an inherited goal or topic for one subject.
NEUTRAL = {"goal": "lesson", "interest": "material"}
CUES = {
    "approach": {
        "example": "Prefer a concrete example before a general rule.",
        "principle": "Prefer a definition or general principle before an example.",
        "question": "Prefer a passage that invites a prediction or a guiding question.",
    },
    "pace": {
        "step": "Focus on one manageable step at a time.",
        "concise": "Focus on the essential connection and avoid repetition.",
    },
    "support": {
        "hint": "Favor a useful clue before a complete explanation.",
        "worked": "Favor a worked demonstration with visible reasoning steps.",
    },
    "challenge": {
        "foundation": "Prioritize the underlying concepts and prerequisites.",
        "transfer": "Prioritize applying the concept to a different case.",
    },
    "goal": {
        "remember": "Prioritize a key point to recall and a passage to check it against.",
        "explain": "Prioritize a connection the learner can explain in their own words.",
        "use": "Prioritize a case that shows when to use the idea.",
        "exam": "Prioritize a distinction likely to trip someone up in a practice question.",
    },
    # Only a tie-breaker between equally relevant examples in the allowed material.
    "interest": {
        key: (f"Among equally relevant examples already in the allowed sources, prefer one "
              f"about {topic}. Skip this preference if none fits. Do not invent an example.")
        for key, topic in {
            "everyday": "everyday life", "music": "music", "sport": "sport",
            "nature": "nature", "tech": "technology", "art": "art and design", "history": "history",
        }.items()
    },
}
CHANGED = "Teaching preferences changed. Reload them before trying again."


def teaching_cues(values):
    return " ".join(CUES[field][values[field]] for field in CUES
                    if field in values and values[field] != NEUTRAL.get(field))


def review_window(principal, key, access, choices_revision, settings, since, path):
    return digest([principal.session_hash, key, access["revision"], choices_revision,
                   settings["revision"], since, path])


def valid(ok):
    if not ok:
        raise HTTPException(400, "Check the selected teaching options.")


def exact(data, *fields):
    valid(isinstance(data, dict) and set(data) == set(fields))


def choices(values):
    valid(isinstance(values, dict) and all(
        key in CUES and isinstance(value, str) and (value in CUES[key] or value == NEUTRAL.get(key))
        for key, value in values.items()))
    return dict(values)


def writable(data, access, profile=None):
    if type(data["accessRevision"]) is not int or data["accessRevision"] != access["revision"]:
        raise HTTPException(409, CHANGED)
    if profile is not None and (type(data["revision"]) is not int or data["revision"] != profile["revision"]):
        raise HTTPException(409, CHANGED)


def subject(profile, key):
    valid(isinstance(key, str))
    if key not in profile["subjects"]:
        raise HTTPException(409, CHANGED)
    return profile["subjects"][key]


def update(profile, action, data):
    common = ("revision", "accessRevision")
    subjects = profile["subjects"]
    now = int(time.time())
    if action == "clear":
        exact(data, *common, "confirm")
        valid(data["confirm"] == "clear teaching preferences")
        profile.update(general={}, subjects={}, assignments={}, updated=now)
        return ""
    if action == "move":
        exact(data, *common, "source", "target", "field")
        source, target, key = data["source"], data["target"], data["field"]
        valid(source != target and isinstance(key, str) and key in CUES)
        def scope(name):
            return subject(profile, name) if name != "" else profile
        old, new = scope(source), scope(target)
        a = old["values"] if source else old["general"]
        b = new["values"] if target else new["general"]
        valid(key in a and key not in b)
        b[key] = a.pop(key)
        new["updated"] = old["updated"] = now
        return target
    if action == "forget":
        exact(data, *common, "subject")
        key = data["subject"]
        subject(profile, key)
        del subjects[key]
        profile["assignments"] = {k: v for k, v in profile["assignments"].items() if v != key}
        return ""
    valid(action == "save")
    exact(data, *common, "subject", "values", "name")
    key, name, values = data["subject"], data["name"], choices(data["values"])
    if key == "":
        valid(name == "")
        profile.update(general=values, updated=now)
        return ""
    if key is None:
        valid(len(subjects) < 100)
        key = secrets.token_hex(12)
    else:
        subject(profile, key)
    valid(isinstance(name, str) and not any(unicodedata.category(c).startswith("C") for c in name))
    name = " ".join(unicodedata.normalize("NFC", name).split())
    valid(1 <= len(name) <= 64)
    if any(k != key and entry["name"].casefold() == name.casefold() for k, entry in subjects.items()):
        raise HTTPException(400, "A subject with this name already exists.")
    subjects[key] = {"name": name, "values": values, "updated": now}
    return key


def access_state(access, key=None):
    paused = key in access["paused"]
    return dict(enabled=access["enabled"], paused=paused, accessRevision=access["revision"])


def effective(profile, assignment):
    specific = profile["subjects"][assignment]["values"] if assignment else {}
    return {**choices(profile["general"]), **choices(specific)}


def describe(access, profile, key=None, focus=None):
    state = access_state(access, key)
    if key is None:
        # Only the explicit editor sees the details for every subject.
        return dict(state, general=profile["general"], updated=profile["updated"],
                    subjects=profile["subjects"], revision=profile["revision"], focus=focus)
    if state["enabled"] and not state["paused"]:
        selected = profile["assignments"].get(key, "")
        state.update(revision=profile["revision"], subject=selected,
                     subjects={k: v["name"] for k, v in profile["subjects"].items()},
                     values=effective(profile, selected))
    return state


def scope_values(profile, key):
    return subject(profile, key)["values"] if key else profile["general"]


def decision_view(record, profile):
    history = record["history"]
    latest = history[0] if history else None
    undo = bool(latest and latest["revision"] == profile["revision"] and
                latest["action"] in {"edit", "apply"} and latest.get("changes"))
    return dict(history=history, canUndo=undo)


def journal(profile, record, action, data):
    """Only explicit actions. No speculative text, source identifiers or grades."""
    history = record["history"]
    entry = dict(at=int(time.time()), revision=profile["revision"] + 1)
    if action == "clear":
        focus = update(profile, action, data)
        history.clear()
        return focus
    if action == "forget":
        focus = update(profile, action, data)
        key = data["subject"]
        history[:] = [row for row in history if key not in (row.get("subject"), row.get("source"))]
        return focus
    if action == "move":
        focus = update(profile, action, data)
        entry.update(action=action, source=data["source"], subject=focus, field=data["field"])
    elif action == "undo":
        exact(data, "revision", "accessRevision")
        if not decision_view(record, profile)["canUndo"]:
            raise HTTPException(409, CHANGED)
        latest = history[0]
        focus = latest["subject"]
        values = scope_values(profile, focus)
        prior = dict(values)
        for field, pair in latest["changes"].items():
            old, new = pair
            if values.get(field) != new:
                raise HTTPException(409, CHANGED)
            if old is None:
                values.pop(field, None)
            else:
                values[field] = old
        choices(values)
        target = subject(profile, focus) if focus else profile
        target["updated"] = entry["at"]
        entry.update(action="undo", subject=focus,
                     changes={field:[prior.get(field), values.get(field)] for field in latest["changes"]})
    elif action == "decline":
        entry.update(action="decline")
        focus = ""
    else:
        valid(action in {"save", "apply"} and "subject" in data)
        key = data["subject"]
        before = dict(scope_values(profile, key)) if key is not None else {}
        name = subject(profile, key)["name"] if key else ""
        if action == "apply":
            valid(isinstance(key, str) and isinstance(data["field"], str))
            change = choices({data["field"]:data["value"]})
            focus = update(profile, "save", dict(revision=data["revision"], accessRevision=data["accessRevision"],
                                                subject=key, name=name, values={**before, **change}))
        else:
            focus = update(profile, "save", data)
        after = scope_values(profile, focus)
        changes = {field: [before.get(field), after.get(field)]
                   for field in CUES if before.get(field) != after.get(field)}
        label = "apply" if action == "apply" else "create" if key is None else "edit"
        if key and name != subject(profile, key)["name"] and not changes:
            label = "rename"
        entry.update(action=label, subject=focus, changes=changes)
    history.insert(0, entry)
    del history[32:]
    return focus


def proposal(access, profile, record, key, fingerprint, session, action, data, path=None, legacy=None):
    # A decision belongs to this learner and native scope, regardless of
    # a later rename, undo, or subject reassignment. Never return the exclusions.
    valid(isinstance(fingerprint, str) and re.fullmatch("[a-f0-9]{64}", fingerprint))
    exclusion = digest([key, fingerprint])
    handled = exclusion in record["excluded"] or (
        legacy is not None and digest([legacy, fingerprint]) in record["excluded"])
    selected = data.get("subject", profile["assignments"].get(key, ""))
    valid(isinstance(selected, str))
    if selected:
        subject(profile, selected)
    proof = digest([session, exclusion, selected, access["revision"], profile["revision"], path])
    if action == "review":
        valid(set(data) <= {"subject"})
        if handled:
            return dict(access_state(access, key), handled=True)
        return dict(describe(access, profile, key), proof=proof, handled=False,
                    subject=selected, values=effective(profile, selected),
                    **practice_options(effective(profile, selected), path))
    fields = ("revision", "accessRevision", "proof", "subject")
    exact(data, *fields, *(("field", "value") if action == "apply" else ()))
    writable(data, access, profile)
    if handled or data["proof"] != proof:
        raise HTTPException(409, CHANGED)
    record["excluded"].append(exclusion)
    journal(profile, record, action, data)
    return None


class TeachingSettings:
    def __init__(self, app):
        self.app = app

    @property
    def vault(self):
        return self.app.state.connection_vault

    async def owner(self, principal):
        resolver = self.app.state.native_context_resolver
        async with resolver.owner_client(principal).http() as client:
            return await resolver.verify_owner(client, principal)

    def revision(self, principal):
        # A session-scoped change signal. Polls and deferred work must never
        # fetch preferences, subject names, history or recommendation evidence.
        counters = self.vault.revisions(principal.subject, KIND, ("access", "choices", "recommendations"))
        return digest(["teaching-revision", principal.session_hash, principal.subject, counters])

    def access(self, principal):
        return self.vault.get(principal.subject, KIND, "access") or dict(
            enabled=False, paused=[], revision=0)

    def profile(self, principal, actor):
        profile = self.vault.get(principal.subject, KIND, "choices")
        self.app.state.study_context.check_actor(profile, actor)
        return profile or dict(general={}, subjects={}, assignments={}, revision=0, updated=None)

    async def scope(self, principal, recipient):
        pair = recipient.reference.engine, recipient.reference.kind
        valid(pair in {("tutor", "conversation"), ("classroom", "stage")})
        proof = await self.app.state.material_resolution.context(principal, recipient, {})
        return digest(["teaching", principal.subject, proof["resolvedReference"], proof["resolvedWorkspace"]])

    def decisions(self, principal, actor):
        record = self.vault.get(principal.subject, KIND, "decisions")
        self.app.state.study_context.check_actor(record, actor)
        return record or dict(history=[], excluded=[], revision=0)

    def recommendations(self, principal, actor):
        value = self.vault.get(principal.subject, KIND, "recommendations")
        self.app.state.study_context.check_actor(value, actor)
        return value or dict(enabled=False, since=0, resumed={}, hidden={}, revision=0)

    def suggestions(self, principal, actor, key, access, action, data, path=None, legacy=None):
        # Consent precedes even reading the outcome history in the browser.
        active = access["enabled"] and key not in access["paused"]
        if action != "recommendations" and not active:
            if action != "window":
                raise HTTPException(409, CHANGED)
            exact(data)
            return {"available": False}
        settings = self.recommendations(principal, actor)
        if action == "recommendations":
            exact(data, "accessRevision", "reviewRevision", "recommendations")
            writable(data, access)
            valid(type(data["recommendations"]) is bool)
            if type(data["reviewRevision"]) is not int or data["reviewRevision"] != settings["revision"]:
                raise HTTPException(409, CHANGED)
            if settings["enabled"] != data["recommendations"]:
                settings["enabled"] = data["recommendations"]
                settings["since"] = max(settings["since"], time.time_ns() // 1_000_000 + 1,
                                        max(settings["resumed"].values(), default=0))
                # Retain destination-specific boundaries for deliberate reviews.
                settings = self.store(principal, actor, "recommendations", settings, ("access", access["revision"]))
            return dict(recommendations=settings["enabled"], reviewRevision=settings["revision"])
        if not settings["enabled"]:
            if action != "window":
                raise HTTPException(409, CHANGED)
            exact(data)
            return {"available": False}
        now = time.time_ns() // 1_000_000
        since = max(settings["since"], settings["resumed"].get(key, 0))
        choices_revision = self.vault.revision(principal.subject, KIND, "choices")
        window = review_window(principal, key, access, choices_revision, settings, since, path)
        if action == "window":
            exact(data)
            return dict(available=True, since=since, now=now, window=window)
        exact(data, "window", "fingerprint")
        valid(isinstance(data["fingerprint"], str) and re.fullmatch("[a-f0-9]{64}", data["fingerprint"]))
        if data["window"] != window or not 0 < since < now:
            raise HTTPException(409, CHANGED)
        # A suppression is an explicit decision, scoped to this set of
        # outcomes. No learner work, source identifiers or scores are saved.
        tag = digest([key, data["fingerprint"]])
        hidden = settings["hidden"]
        previous = hidden.get(digest([legacy, data["fingerprint"]]), 0) if legacy else 0
        until = hidden.get(tag, previous)
        if until == -1 or until > now:
            return dict(available=False, snoozed=until > now)
        if action == "recommend":
            profile = self.profile(principal, actor)
            if profile["revision"] != choices_revision or self.vault.revisions(
                    principal.subject, KIND, ("access", "choices", "recommendations")) != (
                    access["revision"], choices_revision, settings["revision"]):
                raise HTTPException(409, CHANGED)
            # Only the effective, closed practice controls for this destination.
            practice = effective(profile, profile["assignments"].get(key, ""))
            return dict(available=True, ownerId=principal.owner_id, practice=practice,
                        **practice_options(practice, path))
        settings["hidden"] = {k:v for k,v in hidden.items() if v == -1 or v > now}
        settings["hidden"][tag] = -1 if action == "dismiss" else now + 86_400_000
        # While opted in, every access transition advances this same
        # settings revision in the access transaction. Also fence corrections.
        self.store(principal, actor, "recommendations", settings, ("choices", choices_revision))
        return dict(available=False, snoozed=action == "snooze")

    def method_review(self, principal, actor, key, access, path, response, history, decision):
        # The existing private suppression map stores an opaque tag only.
        # A session-scoped decision can address only a still-current report.
        settings = self.recommendations(principal, actor)
        choices_revision = self.vault.revision(principal.subject, KIND, "choices")
        window = response["window"]
        if (window != review_window(principal, key, access, choices_revision, settings, response["since"], path) or
                self.vault.revision(principal.subject, KIND, "access") != access["revision"]):
            raise HTTPException(409, CHANGED)
        rows = []
        for identity, summary in history or []:
            tag = digest(["method-review", key, identity])
            token = digest([window, tag])
            excluded = settings["hidden"].get(tag) == -1
            if decision and decision["token"] == token and decision["excluded"] != excluded:
                if excluded:
                    settings["hidden"].pop(tag)
                else:
                    settings["hidden"][tag] = -1
                self.store(principal, actor, "recommendations", settings, ("choices", choices_revision))
                # Never return a result under the old review window.
                return None
            rows.append(dict(token=token, excluded=excluded, **({} if excluded else summary)))
        if decision:
            raise HTTPException(409, CHANGED)
        return rows if history is not None else None

    def store(self, principal, actor, record, value, requires=None, decisions=None, related="decisions"):
        value["nativeActor"] = {"engine": "tutor", "id": actor.native_id}
        try:
            companion = None
            if decisions is not None:
                decisions["nativeActor"] = value["nativeActor"]
                companion = (related, decisions)
            return self.vault.put(principal.subject, KIND, record, value, value["revision"],
                                  requires=requires, companion=companion)
        except RevisionConflict:
            raise HTTPException(409, CHANGED) from None

    async def edit(self, principal, action, data, check):
        valid(isinstance(data, dict))
        key = path = legacy = None
        changing = action == "method-choice"
        decision = None
        scoped = "pathId" in data
        if changing:
            valid(scoped)
            exact(data, "recipient", "pathId", "objective", "window", "token", "excluded")
            valid(type(data["excluded"]) is bool and isinstance(data["token"], str))
            decision = {k:data.pop(k) for k in ("window", "token", "excluded")}
            data["methods"] = True
            action = "window"
        comparing = action in {"window", "recommend", "snooze", "dismiss"}
        reviewing = comparing or action in {"review", "apply", "decline"}
        if reviewing or action in ("state", "pause", "select"):
            try:
                recipient = NativePointer.from_payload(data.pop("recipient", None))
            except (ContextError, TypeError, AttributeError):
                raise HTTPException(400, "Choose an existing chat or lesson.") from None
            if scoped or (reviewing and recipient.reference.engine == "tutor"):
                valid(recipient.reference.engine == "tutor")
                valid(recipient.reference.kind == "workspace" and recipient.workspace is None)
                proof = await self.app.state.material_resolution.context(principal, recipient, {})
                key = digest(["objective", principal.subject, proof["resolvedWorkspace"]])
                if scoped:
                    identifier = data.pop("pathId")
                    legacy, key = key, path_scope(key, identifier)
            else:
                if reviewing:
                    valid(recipient.reference.engine == "classroom")
                key = await self.scope(principal, recipient)
        actor = await self.owner(principal)
        check()
        access = self.access(principal)
        if access["revision"]:
            self.app.state.study_context.check_actor(access, actor)
        objective = None
        linked = methods = False
        if scoped:
            valid(key is not None)
            if action == "state" and "reviewObjective" in data:
                objective = data.pop("reviewObjective")
                valid(isinstance(objective, str) and 0 < len(objective.strip()) <= 512)
            if action == "window" and "objective" in data:
                objective = data.pop("objective")
                linked = data.pop("linked", False)
                methods = data.pop("methods", False)
                valid(type(linked) is bool and type(methods) is bool and not (linked and methods))
                valid(isinstance(objective, str) and 0 < len(objective.strip()) <= 512)
            active = access["enabled"] and key not in access["paused"]
            # Do not open the native learner profile for a pause, a disabled
            # destination or when the independent review switch is off.
            consent = self.recommendations(principal, actor) if active and comparing else None
            if active and action != "pause" and (not comparing or consent["enabled"]):
                path = await read_path(self.app, principal, recipient.reference.id, identifier)
                check()
                if self.vault.revision(principal.subject, KIND, "access") != access["revision"]:
                    raise HTTPException(409, CHANGED)
                if comparing and self.vault.revision(principal.subject, KIND, "recommendations") != consent["revision"]:
                    raise HTTPException(409, CHANGED)
                if action == "select" and data.pop("pathVersion", None) != digest([key, path]):
                    raise HTTPException(409, CHANGED)
        if comparing or action == "recommendations":
            response = self.suggestions(principal, actor, key, access, action, data, path, legacy)
            if changing and (not response["available"] or decision["window"] != response["window"]):
                raise HTTPException(409, CHANGED)
            if objective and response["available"]:
                if not path:
                    raise HTTPException(409, CHANGED)
                history = await older_results(self.app, principal, recipient.reference.id, identifier,
                                              path["revision"], objective, response["since"], response["now"],
                                              cutoff=session_limits(principal, proof["resolvedWorkspace"], access, consent),
                                              linked=linked, methods=methods,
                                              decision_scope=(key, consent["hidden"]) if linked else None)
                if methods or linked or history is not None:
                    check()
                    if (self.vault.revision(principal.subject, KIND, "access") != access["revision"] or
                            self.vault.revision(principal.subject, KIND, "recommendations") != consent["revision"]):
                        raise HTTPException(409, CHANGED)
                    if path != await read_path(self.app, principal, recipient.reference.id, identifier):
                        raise HTTPException(409, CHANGED)
                check()
                if self.vault.revision(principal.subject, KIND, "access") != access["revision"]:
                    raise HTTPException(409, CHANGED)
                refreshed = self.suggestions(principal, actor, key, access, action, {}, path, legacy)
                if refreshed.get("window") != response["window"]:
                    raise HTTPException(409, CHANGED)
                if methods:
                    rows = self.method_review(principal, actor, key, access, path, response, history, decision)
                    if changing:
                        return {"changed": True}
                    response["methods"] = rows
                else:
                    response["linked" if linked else "history"] = history
            return response
        if action in ("enable", "pause"):
            field = "enabled" if action == "enable" else "paused"
            exact(data, "accessRevision", field)
            writable(data, access)
            valid(type(data[field]) is bool)
            changes_scope = data[field] != (access["enabled"] if not key else key in access["paused"])
            if action == "enable":
                access["enabled"] = data[field]
            else:
                paused = set(access["paused"])
                if data[field]:
                    paused.add(key)
                else:
                    paused.discard(key)
                access["paused"] = sorted(paused)
            settings = self.recommendations(principal, actor)
            if changes_scope:
                # A scope pause still matters to a deliberate one-result
                # review while cross-session recommendations are off.
                stamp = max(settings["since"], time.time_ns() // 1_000_000 + 1,
                            max(settings["resumed"].values(), default=0) if not key else settings["resumed"].get(key, 0))
                if key:
                    settings["resumed"][key] = stamp
                else:
                    settings["since"] = stamp
                    settings["resumed"] = {}
            saved = self.store(principal, actor, "access", access, decisions=settings, related="recommendations")
            return dict(access_state(saved, key), reviewRevision=settings["revision"] + 1,
                        recommendations=settings["enabled"])
        if action in ("state", "inspect"):
            exact(data)
        if key and (not access["enabled"] or key in access["paused"]):
            if action in {"select", "apply", "decline"}:
                raise HTTPException(409, CHANGED)
            return access_state(access, key)
        profile = self.profile(principal, actor)
        focus = None
        if action in ("state", "select"):
            decisions = None
        else:
            decisions = self.decisions(principal, actor)
        if reviewing:
            result = proposal(access, profile, decisions, key, data.pop("fingerprint", None),
                              principal.session_hash, action, data, path, legacy)
            if result is not None:
                if path and not result["handled"]:
                    result["pathVersion"] = digest([key, path])
                return result
            check()
            self.store(principal, actor, "choices", profile, ("access", access["revision"]), decisions)
            return {"handled": True}
        if action not in ("inspect", "state"):
            writable_fields = ("revision", "accessRevision")
            valid(all(k in data for k in writable_fields))
            writable(data, access, profile)
            if action == "select":
                exact(data, *writable_fields, "subject")
                if data["subject"] == "":
                    profile["assignments"].pop(key, None)
                else:
                    subject(profile, data["subject"])
                    profile["assignments"][key] = data["subject"]
            else:
                focus = journal(profile, decisions, action, data)
            check()
            profile = self.store(principal, actor, "choices", profile, ("access", access["revision"]), decisions)
        result = describe(access, profile, key, focus)
        if path:
            result.update(pathVersion=digest([key, path]), **practice_options(result["values"], path))
        if action == "state" and (path or recipient.reference.kind == "stage"):
            result["now"] = time.time_ns() // 1_000_000
            settings = self.recommendations(principal, actor)
            result["reviewSince"] = max(settings["since"], settings["resumed"].get(key, 0))
            if objective and (access["paused"] or settings["resumed"]):
                result["reviewAllowed"] = await older_results(
                    self.app, principal, recipient.reference.id, identifier, path["revision"],
                    objective, 0, result["now"], manual=True,
                    cutoff=session_limits(principal, proof["resolvedWorkspace"], access, settings))
                check()
        if key is None:
            result.update(decision_view(decisions, profile))
            settings = self.recommendations(principal, actor)
            result.update(reviewRevision=settings["revision"], recommendations=settings["enabled"])
        return result

    async def guidance(self, principal, recipient):
        """Keep the request snapshot local. Never add choices to persisted source options."""
        if recipient is None or recipient.reference.kind == "workspace":
            return "", lambda: None
        access = self.access(principal)
        if not access["enabled"]:
            return "", lambda: None
        actor = await self.owner(principal)
        self.app.state.study_context.check_actor(access, actor)
        key = await self.scope(principal, recipient)
        if key in access["paused"]:
            return "", lambda: None

        # Workers keep only the current owner and revision fence. They cannot
        # reconstruct a profile from the callback or consult it after a pause.
        vault, owner, consent = self.vault, principal.subject, access["revision"]

        def check_access():
            if vault.revision(owner, KIND, "access") != consent:
                raise HTTPException(409, CHANGED)

        check_access()
        profile = self.profile(principal, actor)
        values = effective(profile, profile["assignments"].get(key, ""))
        hints = teaching_cues(values)
        if not hints:
            return "", lambda: None

        expected = profile["revision"]

        def current():
            if vault.revisions(owner, KIND, ("access", "choices")) != (consent, expected):
                raise HTTPException(409, CHANGED)

        current()
        return ("\nWhen choosing evidence or a recall target, apply these preferences only if "
                "consistent with the current request, evidence and output constraints. "
                "Do not describe the preferences. " + hints), current


def register_learner_settings(app, write_dependency, json_body, enabled, still_current):
    service = TeachingSettings(app)
    app.state.teaching_settings = service

    @app.post("/gateway/study-context/teaching/{action}")
    async def teaching(action: str, request: Request, principal=Depends(write_dependency)):
        enabled(principal)
        if action == "changes":
            exact(await json_body(request))
            change_id = service.revision(principal)
            still_current(request, principal)
            return JSONResponse({"changeId": change_id}, headers={"Cache-Control": "no-store"})
        if action not in {"inspect", "state", "pause", "enable", "select", "save", "move",
                          "forget", "clear", "undo", "review", "apply", "decline",
                          "recommendations", "window", "method-choice", "compare", "recommend", "dismiss", "snooze"}:
            raise HTTPException(404, "Not found")
        data = await json_body(request)
        # A form opened before a local session change must not write into the
        # next session, even if both revision numbers happen to match.
        view = digest(["teaching-view", principal.subject, principal.session_hash])
        if isinstance(data, dict) and data.pop("viewId", view) != view:
            raise HTTPException(409, CHANGED)
        # A watched result and its change signal must describe the same
        # snapshot, even if a different device writes during native reads.
        reading = action in {"inspect", "state", "window", "review", "recommend"}
        watch = isinstance(data, dict) and "watchChanges" in data
        if watch:
            valid(reading and data.pop("watchChanges") is True)
        watched = service.revision(principal) if reading else None
        if action == "compare":
            from teaching_transfer import compare
            result = await compare(service, principal, data, lambda: still_current(request, principal))
        else:
            result = await service.edit(principal, action, data, lambda: still_current(request, principal))
        still_current(request, principal)
        if watched:
            if service.revision(principal) != watched:
                raise HTTPException(409, CHANGED)
            if watch:
                result = dict(result, changeId=watched)
        if action in ("inspect", "state"):
            result = dict(result, viewId=view)
        return JSONResponse(result, headers={"Cache-Control": "no-store"})
