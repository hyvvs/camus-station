"""Read the current native path for a private review. Never copy free text."""
import math
import re
import unicodedata

from fastapi import HTTPException

from material_resolution import digest, metadata, segment
from teaching_events import admitted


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
    result = dict(revision=revision, **path_choices(profile or {}))
    # A reassignment can be saved separately from the grade aggregate.
    # Invalidate outstanding reviews even when the path revision stayed put.
    sources = value.get("sources")
    if sources:
        if not isinstance(sources, list) or not all(isinstance(row, dict) for row in sources):
            raise HTTPException(409, "The learning path changed. Reopen this objective.")
        bindings = []
        for row in sources:
            meta = row.get("metadata")
            origin = meta.get("content_workspace_id") if isinstance(meta, dict) else None
            bindings.append([origin, row.get("id"), row.get("kind"), row.get("source_id"),
                             row.get("available"), row.get("created_at")])
        result["bindings"] = digest(bindings)
    return result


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


def evidence_window(progress, objective, since, now, *, grouped=False, compact=False):
    """Match native report positions without exposing answers, ids or other objectives."""
    def rows(name):
        items = progress.get(name)
        if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
            return []
        return items if grouped else [r for r in items if r.get("knowledge_point_id") == objective]

    def stamp(t):
        return type(t) in (float, int) and 0 < t <= now / 1000 and math.isfinite(t)

    def label(value):
        return isinstance(value, str) and value.strip()

    attempts = rows("quiz_attempts")
    events = rows("learning_evidence")
    if (not grouped and not compact and len(events) <= 20) or len(events) != len(attempts) or len(events) > 4096:
        return None
    questions, seen, old = {}, set(), set()
    for event in events:
        q, uid = event.get("question_id"), event.get("evidence_id")
        if not label(q) or q in questions or (uid not in (None, "") and (not label(uid) or uid in seen)):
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
        # The compact native attempt view omits visual hints. Carry only the
        # effective count into an expanded review, never the visual context.
        visual = attempt.get("visual_context", {})
        hints = (event.get("hints_used"), context.get("hints_used", 0),
                 visual.get("hints_used", 0) if isinstance(visual, dict) else None)
        known = all(type(h) is int and h >= 0 for h in hints)
        fact = dict(index=i, at=at, assessed=assessed, result=result,
                    hints=max(hints) if known else None)
        if event.get("error_type") not in (None, "", attempt.get("error_type")):
            fact["disputed"] = True
        eligible.append((session, fact))
    selected = []
    for session, fact in eligible:
        if session not in old:
            selected.append(dict(fact, group=groups.setdefault(session, len(groups))))
    return dict(count=len(attempts), entries=selected)


# The native mastery schema supplies these codes. Never classify learner
# text or free-form notes, and count each difficulty once per session.
DIFFICULTIES = ("application", "structural", "deviation", "metacognitive")


def assessment_groups(rows, window):
    events = {e["question_id"]: e for e in rows["learning_evidence"]}
    sessions = {}
    for entry in window["entries"]:
        attempt = rows["quiz_attempts"][entry["index"]]
        event = events[attempt["question_id"]]
        start, end = sorted([entry["at"], entry["assessed"]])
        group = sessions.setdefault(event["session_id"], dict(
            start=start, end=end, independent=True, miss=False, difficulties=set()))
        group["start"] = min(group["start"], start)
        group["end"] = max(group["end"], end)
        correct = entry["result"] == "correct"
        group["miss"] |= not correct
        group["independent"] &= correct and attempt.get("independent") is True and entry["hints"] == 0
        category = attempt.get("error_type")
        if not correct and category in DIFFICULTIES and not entry.get("disputed"):
            group["difficulties"].add(category)
    return sessions


def difficulty_progress(groups):
    """Return only closed counts for a single ordered, eligible interval."""
    if len(groups) < 2 or not any(g["miss"] for g in groups):
        return {}
    counts = {code: sum(code in g["difficulties"] for g in groups) for code in DIFFICULTIES}
    run = 0
    for g in reversed(groups):
        if not g["independent"]:
            break
        run += 1
    return {"progress": {
        "recurring": {k:n for k,n in counts.items() if n >= 2},
        "independentRun": run,
        "setback": groups[-1]["miss"] and any(g["independent"] for g in groups[:-1]),
    }}


def linked_results(progress, objective, since, now, *, links=None):
    """Compare only direct curriculum edges. Related performance is not proof of method."""
    from graphlib import CycleError, TopologicalSorter

    points = {}
    modules = progress.get("modules")
    if not isinstance(modules, list):
        return None
    for module in modules:
        rows = module.get("knowledge_points") if isinstance(module, dict) else None
        if not isinstance(rows, list):
            return None
        for row in rows:
            key = row.get("id") if isinstance(row, dict) else None
            if not isinstance(key, str) or not key.strip() or key in points:
                return None
            points[key] = row
    if objective not in points:
        return None
    edges = {}
    for key, row in points.items():
        parents = row.get("prerequisite_ids", [])
        if (not isinstance(parents, list) or
                any(not isinstance(p, str) or p not in points for p in parents) or
                len(set(parents)) != len(parents)):
            return None
        edges[key] = parents
    try:
        TopologicalSorter(edges).prepare()
    except CycleError:
        return None
    pairs = [(p, objective) for p in edges[objective]]
    pairs.extend((objective, k) for k, parents in edges.items() if objective in parents)
    if not pairs:
        return []
    # Partition once. Never infer a relationship from text or from a shared ID.
    scoped = {key: {"quiz_attempts": [], "learning_evidence": []} for pair in pairs for key in pair}
    shared = set()
    seen_sessions = {}
    seen_events = set()
    for field in ("quiz_attempts", "learning_evidence"):
        rows = progress.get(field)
        if not isinstance(rows, list):
            return None
        seen = set()
        for row in rows:
            key = row.get("knowledge_point_id") if isinstance(row, dict) else None
            if not isinstance(key, str):
                return None
            if key not in scoped:
                if field == "learning_evidence" and isinstance(row.get("session_id"), str):
                    shared.add(row["session_id"])
                continue
            q = row.get("question_id")
            if not isinstance(q, str) or q in seen:
                return None
            seen.add(q)
            if field == "learning_evidence":
                uid = row.get("evidence_id")
                if uid and (not isinstance(uid, str) or uid in seen_events):
                    return None
                if uid:
                    seen_events.add(uid)
                session = row.get("session_id")
                if not isinstance(session, str) or not session.strip():
                    return None
                if seen_sessions.setdefault(session, key) != key:
                    shared.add(session)
            scoped[key][field].append(row)

    def sessions(data):
        # A session spanning objectives cannot be an independent later check.
        if any(event["session_id"] in shared for event in data["learning_evidence"]):
            return []
        window = evidence_window(data, None, since, now, grouped=True)
        if window is None:
            return []
        groups = assessment_groups(data, window)
        ordered = sorted(groups.values(), key=lambda g: g["start"])
        if any(a["end"] >= b["start"] for a, b in zip(ordered, ordered[1:])):
            return []
        return ordered

    history = {key: sessions(data) for key, data in scoped.items()}
    result = []
    for source, target in pairs:
        related = target if source == objective else source
        title = points[related].get("name")
        if not isinstance(title, str) or not title.strip():
            return None
        row = dict(name=title[:160], prerequisite=target == objective)
        before, after = history[source], history[target]
        starts = None
        if before and after:
            # Use the most recent prerequisite check. A setback or hint on
            # that check prevents an older success from carrying the claim.
            baseline = before[-1]
            later = [g for g in after if g["start"] > baseline["end"]]
            if baseline["independent"] and later:
                starts = baseline["start"], later[0]["start"]
                row.update(difficulty_progress(later))
                row.update(independent=sum(g["independent"] for g in later),
                           misses=sum(g["miss"] for g in later), checks=len(later),
                           days=int((later[-1]["start"] - baseline["end"]) // 86400),
                           latest="miss" if later[-1]["miss"] else
                           "independent" if later[-1]["independent"] else "uncertain")
        if links is not None:
            links.append((points[source], points[target], row, starts))
        result.append(row)
    return result


async def older_results(app, principal, workspace, path, version, objective, since, now, *,
                        cutoff, linked=False, methods=False, decision_scope=None, manual=False):
    async with app.state.material_resolution.tutor_client(principal) as client:
        value = await metadata(client, "/api/mastery-paths/progress/" + segment(path),
                               params={"dt_workspace":workspace})
    if value.get("book_id") != path or value.get("version") != version:
        raise HTTPException(409, "The learning path changed. Reopen this objective.")
    projection = admitted(value, cutoff, objective)
    if projection is None:
        return False if manual else None
    value, indexes, total, count, changed = projection
    if manual:
        # Manual reviews bind to the complete displayed result. Never
        # substitute a different set of answers behind an explicit choice.
        return not changed
    if methods:
        from teaching_methods import method_results
        return method_results(value, objective, since, now)
    if linked:
        from teaching_transfer import attach_books
        links = []
        result = linked_results(value, objective, since, now, links=links)
        if links and decision_scope:
            from teaching_transfer import later_baseline
            # Keep the optional method tied to the selected objective. Do not
            # open another objective's feedback for a reverse link.
            rows = [r for source,_,r,_ in links if source["id"] == objective and r.get("latest")]
            if rows:
                baseline = later_baseline(value, objective, since, now, *decision_scope)
                if "method" in baseline:
                    for row in rows:
                        row["method"] = baseline["method"]
                        row["report"] = baseline["report"]
        if links and any(point.get("topic_source_ids") for a,b,_,_ in links for point in (a,b)):
            await attach_books(app, principal, workspace, path, version, links)
        return result
    if count <= 20 and not changed:
        # Keep the original local review identity (including prior dismissals).
        return {"local": True}
    result = evidence_window(value, objective, since, now, compact=True)
    if changed and result is not None:
        for entry in result["entries"]:
            entry["index"] = indexes[entry["index"]]
        result.update(count=count, attempts=total, scoped=True)
    return result
