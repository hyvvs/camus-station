"""Read-only admission of native events to private learning comparisons."""
from collections import defaultdict
import math

from material_resolution import digest


# These producers add retention evidence, not a corresponding Mastery attempt.
# In particular, a book check may be self-reported. Preserve native scheduling
# and review but never infer independent work from a foreign grade or a click.
LINKED = frozenset({"book", "immersive_reading", "deep_question", "partner_chat", "import"})


def session_limits(principal, workspace, access, settings):
    paused = set(access["paused"])
    resumed = settings["resumed"]

    def cutoff(session):
        reference = dict(engine="tutor", kind="conversation", id=session)
        key = digest(["teaching", principal.subject, reference, workspace])
        return math.inf if key in paused else resumed.get(key, 0)
    return cutoff


def admitted(progress, cutoff, objective=None):
    """Remove whole withheld sessions before comparing, retaining native positions.

    A feedback correction or delayed grade must not revive the original session.
    Keep a withheld report as a boundary so an earlier method cannot take credit
    for later work. No changes to the caller's progress or persistent objects.
    """
    attempts, events = progress.get("quiz_attempts"), progress.get("learning_evidence")
    if not all(isinstance(rows, list) and all(isinstance(r, dict) for r in rows)
               for rows in (attempts, events)):
        return None
    blocked, linked, used = set(), set(), set()
    limits = {}
    questions = defaultdict(list)
    by_id = {}
    profile = progress.get("learner_profile")
    notes = profile.get("teaching_observations") if isinstance(profile, dict) else None

    def observe(row, stamp):
        sid = row.get("session_id")
        if isinstance(sid, str) and sid.strip():
            if sid not in limits:
                limits[sid] = cutoff(sid)
            limit = limits[sid]
            if limit and (type(stamp) not in (int, float) or not math.isfinite(stamp)
                          or stamp * 1000 <= limit):
                blocked.add(sid)

    if isinstance(notes, dict):
        for note in notes.values():
            if isinstance(note, dict):
                observe(note, note.get("updated_at"))
    for i, row in enumerate(events):
        identity, q = row.get("evidence_id"), row.get("question_id")
        if identity:
            if not isinstance(identity, str) or identity in by_id:
                return None
            by_id[identity] = i
        source = row.get("source")
        if isinstance(source, str) and source in LINKED:
            if (not isinstance(identity, str) or not identity.strip() or
                    not isinstance(q, str) or not q.strip()):
                return None
            linked.add(i)
        elif isinstance(q, str) and q.strip():
            questions[q].append(i)
        observe(row, row.get("timestamp"))
    for row in attempts:
        q = row.get("question_id")
        if isinstance(q, str) and q in questions:
            if len(questions[q]) != 1 or q in used:
                return None
            used.add(q)
            event = events[questions[q][0]]
            if row.get("knowledge_point_id") != event.get("knowledge_point_id"):
                return None
            observe(event, row.get("timestamp"))

    def withheld(row):
        return isinstance(row.get("session_id"), str) and row["session_id"] in blocked

    kept, indexes = [], []
    total = 0
    for row in attempts:
        local = row.get("knowledge_point_id") == objective
        q = row.get("question_id")
        if not (isinstance(q, str) and q in questions and withheld(events[questions[q][0]])):
            kept.append(row)
            if local:
                indexes.append(total)
        total += local
    evidence = [r for i, r in enumerate(events) if i not in linked and not withheld(r)]
    selected = dict(progress, quiz_attempts=kept, learning_evidence=evidence)
    if blocked and isinstance(notes, dict):
        reports = {key: (dict(row, basis=None) if isinstance(row, dict) and withheld(row) else row)
                   for key, row in notes.items()}
        selected["learner_profile"] = dict(profile, teaching_observations=reports)
    count = sum(r.get("knowledge_point_id") == objective for r in events)
    changed = total != len(indexes) or count != sum(r.get("knowledge_point_id") == objective for r in evidence)
    return selected, indexes, total, count, changed
