"""Compare a learner report with subsequent assessments on one objective."""
import math
import unicodedata
from collections import Counter

from material_resolution import digest
from teaching_path import evidence_window


# Labels only. Never classify the actual text of a conversation, a preference,
# or a quotation. An unfamiliar or tentative report still ends a prior period.
LABELS = {
    "example": ("example", "examples", "concrete example", "举例", "例子", "具体例子"),
    "worked": ("worked example", "worked examples", "完整例题", "例题讲解"),
    "analogy": ("analogy", "analogies", "类比", "比喻"),
    "question": ("guiding question", "socratic questioning", "引导式提问", "苏格拉底式提问"),
    "principle": ("formal explanation", "first principles", "principle first", "原理讲解", "先讲原理"),
    "hint": ("hint", "hints", "提示"),
    "step": ("step by step", "step-by-step", "分步讲解", "一步一步来"),
}
CODES = {label: code for code, labels in LABELS.items() for label in labels}
DAY = 86400


def label(value):
    return isinstance(value, str) and value.strip()


def dated(value, now):
    return type(value) in (float, int) and 0 < value <= now / 1000 and math.isfinite(value)


def checks(progress, objective, since, now):
    """Collapse a session once. Repeating a question cannot add another vote."""
    rows = {}
    shared = set()
    sessions = {}
    for field in ("quiz_attempts", "learning_evidence"):
        data = progress.get(field)
        if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
            return None
        rows[field] = [r for r in data if r.get("knowledge_point_id") == objective]
        if len(rows[field]) > 4096:
            return None
        for key in ("question_id", "evidence_id"):
            ids = Counter(r[key] for r in data if label(r.get(key)))
            if any(ids[r[key]] != 1 for r in rows[field] if label(r.get(key))):
                return None
    for event in progress["learning_evidence"]:
        sid = event.get("session_id")
        if label(sid) and event.get("knowledge_point_id") != objective:
            shared.add(sid)
    # A native void keeps its attempt for audit and removes the event.
    # An event that still claims the voided grade blocks the comparison.
    rows["quiz_attempts"] = [r for r in rows["quiz_attempts"] if r.get("voided") is not True]
    window = evidence_window(rows, None, since, now, grouped=True)
    if window is None:
        return None
    events = {e["question_id"]: e for e in rows["learning_evidence"]}
    for entry in window["entries"]:
        attempt = rows["quiz_attempts"][entry["index"]]
        sid = events[attempt["question_id"]]["session_id"]
        start, end = sorted([entry["at"], entry["assessed"]])
        group = sessions.setdefault(sid, dict(start=start, end=end, independent=True, miss=False))
        group["start"] = min(group["start"], start)
        group["end"] = max(group["end"], end)
        group["miss"] |= entry["result"] != "correct"
        context = attempt.get("visual_context", {})
        hints = context.get("hints_used", 0) if isinstance(context, dict) else None
        group["independent"] &= (attempt.get("independent") is True and entry["hints"] == 0
                                 and type(hints) is int and hints == 0)
    ordered = sorted(sessions.values(), key=lambda g: g["start"])
    if any(a["end"] >= b["start"] for a, b in zip(ordered, ordered[1:])):
        return None
    return {sid: g for sid, g in sessions.items() if sid not in shared}


def method_results(progress, objective, since, now, *, at_check=None):
    """Internal rows. Only the closed summary may be returned to the owner."""
    profile = progress.get("learner_profile")
    if profile is None:
        return []
    if not isinstance(profile, dict):
        return None
    notes = profile.get("teaching_observations", {})
    if not isinstance(notes, dict) or len(notes) > 12:
        return None
    modules = progress.get("modules")
    if not isinstance(modules, list):
        return None
    points = [kp.get("id") for module in modules
              if isinstance(module, dict) and isinstance(module.get("knowledge_points"), list)
              for kp in module["knowledge_points"] if isinstance(kp, dict)]
    if points.count(objective) != 1:
        return None
    reports, teaching, prior = [], set(), set()
    for key, note in notes.items():
        if not isinstance(note, dict):
            return None
        sid = note.get("session_id")
        if label(sid):
            teaching.add(sid)
        if not label(note.get("knowledge_point_id")):
            return None
        if note.get("knowledge_point_id") != objective:
            continue
        stamp = note.get("updated_at")
        if not dated(stamp, now):
            return None
        if stamp * 1000 <= since:
            if label(sid):
                prior.add(sid)
            continue
        reports.append((stamp, key, note))
    if not reports:
        return []
    history = checks(progress, objective, since, now)
    if history is None:
        return None
    for event in progress["learning_evidence"]:
        if not label(event.get("session_id")):
            continue
        if event.get("knowledge_point_id") != objective:
            # A teaching session spanning objectives cannot anchor an isolated period.
            prior.add(event["session_id"])
        elif event["timestamp"] * 1000 <= since:
            prior.add(event["session_id"])
    reports.sort()
    counts = Counter(n["session_id"] for _, _, n in reports if label(n.get("session_id")))
    boundaries = Counter(t for t, _, _ in reports)
    rows = []
    for i, (stamp, key, note) in enumerate(reports):
        sid = note.get("session_id")
        strategy = note.get("strategy")
        if (not label(strategy) or note.get("basis") != "learner_report" or
                note.get("outcome") not in ("helped", "not_helped", "unknown") or
                not label(note.get("evidence")) or not label(note.get("turn_id")) or
                not label(sid) or sid in prior or counts[sid] != 1 or boundaries[stamp] != 1):
            continue
        method = CODES.get(unicodedata.normalize("NFKC", strategy).strip().casefold().rstrip(".。"))
        if not method:
            continue
        # The report can be a correction. Never backdate it or bridge a
        # different, unrecognized, or explicitly excluded teaching report.
        stop = reports[i+1][0] if i+1 < len(reports) else math.inf
        start = max(stamp, history.get(sid, {}).get("end", stamp))
        later = sorted((g for session, g in history.items() if session not in teaching
                        and start < g["start"] and g["end"] < stop), key=lambda g:g["start"])
        if at_check is not None and not any(g["end"] == at_check for g in later):
            continue
        summary = dict(method=method, report=note["outcome"], age=int((now / 1000 - stamp) // DAY),
                       checks=len(later), independent=0, misses=0, delayed=0, delayedMisses=0)
        for group in later:
            gap = int((group["start"] - start) // DAY)
            summary["days"] = gap
            if group["miss"]:
                summary["misses"] += 1
                summary["delayedMisses"] += int(gap >= 1)
                summary["latest"] = "miss"
            elif group["independent"]:
                summary["independent"] += 1
                summary["delayed"] += int(gap >= 1)
                summary["latest"] = "independent"
            else:
                summary["latest"] = "uncertain"
        if later:
            summary["stale"] = now / 1000 - later[-1]["end"] >= 30 * DAY
        rows.append((digest([objective, key, note]), summary))
    return rows
