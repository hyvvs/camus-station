"""Read the current native path for a private review. Never copy free text."""
import math
import re
import unicodedata

from fastapi import HTTPException

from material_resolution import digest, metadata, segment


# Only complete, unambiguous requests can become exercise controls.
# A preference key alone can also mean "stop using this approach".
REQUESTS = {
    "approach": {
        "question": ("start with a question", "ask me a question first", "先提问"),
        "example": ("start with an example", "use examples first", "先举例"),
        "principle": ("start with the rule", "start with a principle", "先讲原理"),
    },
    "support": {
        "worked": ("show me a worked example", "use worked examples", "先给出完整例题"),
        "hint": ("give me a hint first", "start with a hint", "先给提示"),
    },
    "pace": {
        "step": ("one step at a time", "go step by step", "一步一步来"),
        "concise": ("keep it concise", "give me a brief overview", "简明扼要"),
    },
    "challenge": {
        "foundation": ("start with the basics", "focus on fundamentals", "从基础开始"),
        "transfer": ("apply it to a new case", "use a new example", "举一反三"),
    },
}
EXACT = {phrase: (field, value) for field, values in REQUESTS.items()
         for value, phrases in values.items() for phrase in phrases}


def path_choices(profile):
    requested = {}
    unmatched = False
    rows = profile.get("teaching_preferences") or {}
    if not isinstance(rows, dict):
        raise HTTPException(502, "Learning path settings are unavailable.")
    items = [profile.get("preferences", "")]
    items.extend(v.get("text") if isinstance(v, dict) else None for v in rows.values())
    for item in items:
        if not isinstance(item, str):
            unmatched = True
            continue
        text = unicodedata.normalize("NFKC", item).strip().casefold().rstrip(".。")
        if not text:
            continue
        if text not in EXACT:
            unmatched = True
            continue
        field, value = EXACT[text]
        requested.setdefault(field, set()).add(value)
    # probe_first is the native default even if the learner never chose it.
    # teach_first constrains sequencing, without specifying example vs rule.
    explain = profile.get("teaching_strategy") == "teach_first"
    if explain and requested.get("approach") == {"question"}:
        requested.pop("approach")
        unmatched = True
    values = {k:next(iter(v)) for k,v in requested.items() if len(v)==1}
    return dict(values=values, explain=explain, unresolved=unmatched or len(values)!=len(requested))


def path_scope(workspace, path):
    if (not isinstance(path, str) or not path.strip() or len(path) > 512 or ".." in path or
            re.search(r"[\\/:\x00-\x1f]", path)):
        raise HTTPException(400, "Choose an existing learning path.")
    return digest(["mastery-path", workspace, path])


async def read_path(app, principal, workspace, path):
    async with app.state.material_resolution.tutor_client(principal) as client:
        value = await metadata(client, "/api/mastery-paths/topics/" + segment(path),
                               params={"dt_workspace":workspace})
    profile = value.get("learner_profile")
    revision = value.get("path_revision")
    if (value.get("path_id") != path or type(revision) is not int or revision < 0 or
            (profile is not None and not isinstance(profile, dict))):
        raise HTTPException(409, "The learning path changed. Reopen this objective.")
    return dict(revision=revision, **path_choices(profile or {}))


def practice_options(values, path):
    if not path:
        return {}
    options = dict(path["values"])
    conflict = any(k in values and values[k] != v for k,v in options.items())
    if path["explain"] and "approach" not in options:
        if values.get("approach") == "question":
            conflict = True
        if values.get("approach") not in {"example", "principle"}:
            options["approach"] = "principle"
    return dict(pathPractice={**values, **options}, conflict=conflict,
                unresolved=path["unresolved"])


def evidence_window(progress, objective, since, now):
    """Match native report positions without exposing answers, ids or other objectives."""
    def rows(name):
        items = progress.get(name)
        if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
            return []
        return [r for r in items if r.get("knowledge_point_id") == objective]

    def stamp(t):
        return type(t) in (float, int) and 0 < t <= now / 1000 and math.isfinite(t)

    def label(value):
        return isinstance(value, str) and value.strip()

    attempts = rows("quiz_attempts")
    events = rows("learning_evidence")
    if len(events) <= 20 or len(events) != len(attempts) or len(events) > 4096:
        return None
    questions, seen, old = {}, set(), set()
    for event in events:
        q, uid = event.get("question_id"), event.get("evidence_id")
        if not label(q) or q in questions or (uid and (not label(uid) or uid in seen)):
            return None
        seen.add(uid)
        questions[q] = event
    groups, eligible = {}, []
    for i, attempt in enumerate(attempts):
        q = attempt.get("question_id")
        event = questions.pop(q, None) if label(q) else None
        if not event:
            return None
        at, assessed, session = attempt.get("timestamp"), event.get("timestamp"), event.get("session_id")
        if not stamp(at) or not stamp(assessed):
            return None
        if max(at, assessed) * 1000 <= since:
            if label(session):
                old.add(session)
            continue
        if not label(session) or min(at, assessed) * 1000 <= since:
            return None
        result = event.get("result")
        if (event.get("source") != "mastery_path" or event.get("assessment_type") not in ("quiz", "review")
                or event.get("voided") or attempt.get("voided") or result not in ("correct","incorrect","partial")
                or attempt.get("is_correct") is not (result == "correct")
                or attempt.get("result") not in (None, result)):
            return None
        context = event.get("visual_context", {})
        if not isinstance(context, dict):
            return None
        hints = (event.get("hints_used"), context.get("hints_used", 0))
        known = all(type(h) is int and h >= 0 for h in hints)
        eligible.append((session, dict(index=i, at=at, assessed=assessed, result=result,
                                        hints=max(hints) if known else None)))
    selected = []
    for session, fact in eligible:
        if session not in old:
            selected.append(dict(fact, group=groups.setdefault(session, len(groups))))
    return dict(count=len(attempts), entries=selected)


async def older_results(app, principal, workspace, path, version, objective, since, now):
    async with app.state.material_resolution.tutor_client(principal) as client:
        value = await metadata(client, "/api/mastery-paths/progress/" + segment(path),
                               params={"dt_workspace":workspace})
    if value.get("book_id") != path or value.get("version") != version:
        raise HTTPException(409, "The learning path changed. Reopen this objective.")
    return evidence_window(value, objective, since, now)
