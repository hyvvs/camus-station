"""Read-only, bounded section digests over an already authorized edition."""
from bisect import bisect_right
import json
import re
import sqlite3
import time

from document_evidence import ChapterQuery, SCRIPT, checked_text, citation, folded, script_rows, stride, terms
from document_index import Refused

# Navigation words are not topic terms. An empty topic requests an overview
# of the selected range. A missing explicit topic never broadens the query.
FRAME = frozenset("""
a about across all an and any are argument arguments as at be between book books by can
central chapter chapters change changed changes compare comparison conclusions contrast
contradict contradictions contradictory counterexample counterexamples did do does document
each early earlier end entire evidence evolve evolves evolved explain file find for from
give has have how i in include including is it its key later main me of on or over overview
passages please points provide reasoning section sections show source sources start summaries
summarize summarise summary tell text that the their themes these this through throughout
to what where which whole work works would you ideas idea development differ differences
point theme conclusion there claims writer author s evolution progression takeaways
changing beginning first last final conflict conflicts conflicting views view
both agree disagree agreement disagreement differ differs difference versus vs
comparisons comparing contrasts conflicting editions edition authors texts
""".split())
REVISION = frozenset("""
however instead contrary except despite unlike correction corrections corrected revised
retract retracted refutes refuted contradicts contradicted counterexample nevertheless
whereas mistaken erroneous disproved overturned withdrew rejected superseded caveat
not never incorrect false invalid disproves retraction retracts erratum
""".split())
MARKERS = frozenset("argue argues conclusion conclude concludes therefore thus result results shows found".split())
WORD = re.compile(r"[^\W_]+")
SPLIT = re.compile(r"(?<=[.!?])\s+|(?<=[。！？।؟])\s*|\n\s*\n")


def regions(job, first, last):
    outline = sorted({first} | {n for n, _ in json.loads(job["outline"]) if first < n <= last})
    # Subdivide long unbroken chapters as well. No section ever widens scope.
    cuts = list(outline)
    if len(cuts) > 8:
        cuts = [cuts[i*len(cuts)//8] for i in range(8)]
    while len(cuts) < 8:
        size, start = max((b-a, a) for a, b in zip(cuts, cuts[1:] + [last+1]))
        if size < 2:
            break
        cuts.append(start + size//2)
        cuts.sort()
    return cuts, (outline if len(outline) > 1 else cuts) + [last+1]


def windows(db, low, high, topic, deadline, *, compare=False):
    if any(SCRIPT.search(term) for term in topic):
        for reverse in (False, True):
            yield from script_rows(db, low, high, topic, deadline, reverse=reverse, limit=256)
        return
    # Seek from BOTH ends. When a repeated claim saturates those windows,
    # use a separate indexed query to look inside for revisions.
    query = " OR ".join(f'"{w}"' for w in sorted(topic))
    markers = " OR ".join(f'"{w}"' for w in sorted(REVISION))
    targeted = f"({query}) AND ({markers})" if query else markers
    if compare:
        # A book may mention one term on every page. Seek co-occurring
        # concepts inside saturated regions before sampling their ends.
        families = sorted(concepts(topic))
        if 2 <= len(families) <= 8:
            combined = " AND ".join(alternatives(FAMILIES.get(k, [k])) for k in families)
            yield from db.execute("SELECT rowid, page, offset, body FROM passages WHERE "
                                  "rowid BETWEEN ? AND ? AND passages MATCH ? ORDER BY rowid LIMIT 96",
                                  (low, high, combined))
    for order, terms, limit in (("ASC", query, 256), ("DESC", query, 256), ("DESC", targeted, 64)):
        sql = "SELECT rowid, page, offset, body FROM passages WHERE rowid BETWEEN ? AND ?"
        params = [low, high]
        if terms:
            sql += " AND passages MATCH ?"
            params.append(terms)
        yield from db.execute(sql + f" ORDER BY rowid {order} LIMIT ?", params + [limit])


def sentences(row, topic):
    body = row["body"]
    offset = 0
    for piece in SPLIT.split(body):
        begin = body.index(piece, offset)
        offset = begin + len(piece)
        text = piece.strip()
        words = set(WORD.findall(text.casefold()))
        shared = len(topic & words)
        if any(SCRIPT.search(term) for term in topic):
            view = folded(text)
            shared = sum(term in view for term in topic)
        if not words or (topic and not shared):
            continue
        pivot = bool(words & REVISION)
        score = (shared, bool(words & MARKERS), 38 <= len(text) <= 480,
                 min(len(words), 28), len(text) < 650)
        yield score, pivot, row["page"], row["offset"] + begin + len(piece)-len(piece.lstrip()), text


def changed_number(first_values, text):
    # A different value in the same statement merits inspection, not an
    # inference of disagreement. Compare only topic-matched sentences.
    key = " ".join(text.casefold().split())
    # Page furniture and citations often vary only in a locator. Retain the
    # noun so the same numerical claim can still be compared across chapters.
    key = re.sub(r"\b(chapter|section|page|table|figure|fig\.|p\.|vol\.)\s+\d+(?:\.\d+)*\b",
                 r"\1 @", key)
    pattern = re.sub(r"\b\d+(?:[.,]\d+)?\b", "#", key)
    if pattern != key:
        if pattern in first_values:
            return first_values[pattern] != key
        if len(first_values) < 128:
            first_values[pattern] = key
    return False


# A small, auditable vocabulary for additional retrieval, never a verdict.
# Each pair represents directions on one axis. Do not mix axes, infer the
# scope of a negation, or discard a unit because it uses unfamiliar language.
AXES = tuple((frozenset(a.split()), frozenset(b.split())) for a, b in (
    ("higher more greater increased increases increase rose grew improved improves boosted raised rising gains",
     "lower fewer less smaller declined decreased decreases decrease dropped fell reduced reduces cut lowered falling"),
    ("faster sooner earlier accelerated hastened quicker",
     "slower later delayed slowed postponed"),
    ("allowed permits permitted enabled authorized legal",
     "prohibited bans banned forbids forbidden barred illegal"),
))
VOCABULARY = (
    "survival survive survived surviving survivors", "deaths died dying mortality fatalities",
    "cost costs price prices expense expenses", "output yield yields production",
    "error errors mistakes", "speed velocity", "temperature temperatures",
    "growth grow grew growing", "risk risks likelihood probability", "rainfall precipitation rain",
    "students learners pupils", "trees seedlings seedling saplings sapling",
    "children child kids", "vehicles cars automobiles",
)
ALIASES = {word: group.split()[0] for group in VOCABULARY for word in group.split()}
FAMILIES = {group.split()[0]: group.split() for group in VOCABULARY}
DIRECTIONS = frozenset().union(*(side for axis in AXES for side in axis))
NOISE = FRAME | MARKERS | REVISION | DIRECTIONS | frozenset("""
after among around before concluded during effect effects experiment follow following had have
if improvement into its measure measured measurements observed other report reported results
same study studies than those trial under was were when while with without year years
""".split())


def concepts(words):
    return {ALIASES.get(w, w) for w in words - NOISE if len(w) >= 3 and not w.isnumeric()}


def opposing(words):
    if words & {"not", "never", "no", "neither", "without", "cannot"}:
        return None
    directions = [other for axis in AXES for side, other in (axis, axis[::-1]) if words & side]
    return directions[0] if len(directions) == 1 else None


def alternatives(terms):
    return "(" + " OR ".join(f'"{w}"' for w in sorted(terms)) + ")"


def contrast_pair(db, job, first, last, topic, picked, inspected, deadline):
    """Look beyond the usual windows, but only from a real topic hit."""
    requested = concepts(topic)
    if not requested:
        return
    attempted = set()
    for seed in picked:
        words = set(WORD.findall(seed[4].casefold()))
        opposite = opposing(words)
        anchors = concepts(words)
        focus = anchors & requested
        if not opposite or len(anchors) < 2 or not focus:
            continue
        key = opposite, frozenset(focus)
        if key in attempted:
            continue
        attempted.add(key)
        # One topic concept must recur, possibly in different words. Use
        # exact FTS tokens and the same rowid interval as the original query.
        terms = {w for k in focus for w in FAMILIES.get(k, [k])}
        query = alternatives(terms) + " AND " + alternatives(opposite)
        sql = ("SELECT page, offset, body FROM passages WHERE rowid BETWEEN ? AND ? "
               "AND passages MATCH ? ORDER BY rowid DESC LIMIT 96")
        best = None
        for row in db.execute(sql, (first*stride(job), (last+1)*stride(job)-1, query)):
            if time.monotonic() > deadline:
                raise Refused(503)
            if not first <= row["page"] <= last:
                raise Refused(410)
            inspected.add(row["page"])
            for score, _, page, offset, text in sentences(row, terms):
                other = set(WORD.findall(text.casefold()))
                shared = anchors & concepts(other)
                if (len(shared) < 2 or not shared & focus or not other & opposite
                        or not opposing(other)):
                    continue
                rank = (len(shared & focus), len(shared), abs(page-seed[2]), score)
                if best is None or rank > best[0]:
                    best = rank, (score, True, page, offset, text)
        if best:
            return seed, best[1]
        if len(attempted) >= 3:
            return


def collect(db, job, first, last, topic, deadline, available, plan, compare, original):
    anchors = concepts(original) if compare and original != topic else set()
    cuts, sections = regions(job, first, last)
    if available:
        # Indexing can be prioritized anywhere. Spread the same eight search
        # windows over ready pages, retaining the original outline for display.
        count = min(len(available), 8)
        cuts = [first] + [available[i * len(available) // count] for i in range(1, count)]
    inspected, leaders = set(), []
    first_values = {}
    for start, stop in zip(cuts, cuts[1:]+[last+1]):
        seen = set()
        best = {True: {}, False: {}}
        def candidates():
            for lo,hi,_,rest in plan.focus:
                if max(lo,start) < min(hi+1,stop):
                    yield from windows(db,max(lo,start)*stride(job),min(hi+1,stop)*stride(job)-1,rest,deadline)
            yield from windows(db, start*stride(job), stop*stride(job)-1, topic, deadline, compare=compare)

        for row in candidates():
            if time.monotonic() > deadline:
                raise Refused(503)
            if row["rowid"] in seen:
                continue
            seen.add(row["rowid"])
            if not start <= row["page"] < stop:
                raise Refused(410)
            inspected.add(row["page"])
            for candidate in sentences(row, topic):
                score, pivot, page, offset, text = candidate
                if len(anchors) >= 2:
                    words = set(WORD.findall(text.casefold()))
                    # An alias alone is weak. Require two distinct concepts
                    # for a passage containing none of the original terms.
                    if not words & original and len(concepts(words) & anchors) < 2:
                        continue
                weight = plan.weight(page,text)
                if weight:
                    score = (score[0]+weight, *score[1:])
                    candidate = score, pivot, page, offset, text
                # Retain ordinary and contrasting sentences independently,
                # even within the same passage of a one-unit chapter.
                if topic and not pivot and changed_number(first_values, text):
                    pivot = True
                    candidate = score, pivot, page, offset, text
                direction = 1 if pivot or (start == cuts[-1] and len(cuts)>1) else -1
                rank = (score, direction*page, direction*offset)
                bucket = best[pivot]
                key = " ".join(text.casefold().split())
                if key not in bucket or rank > bucket[key][0]:
                    bucket[key] = rank, candidate
                    if len(bucket) > 8:
                        del bucket[min(bucket, key=lambda k: bucket[k][0])]
        # Give each section a fresh choice when headings or boilerplate
        # would otherwise use up several places with the same sentence.
        for bucket in best.values():
            if bucket:
                used = {" ".join(c[4].casefold().split()) for c in leaders}
                def relevance(key):
                    rank, (score, *_) = bucket[key]
                    return score[0], key not in used, rank
                key = max(bucket, key=relevance)
                leaders.append(bucket[key][1])

    # Reserve an anchor, a potential correction and a distant passage before
    # filling remaining slots by range coverage. No vote by repetition.
    picked = []
    remaining = list(leaders)
    while remaining and len(picked) < 8:
        def priority(row):
            score, pivot, page, offset, _ = row
            if not picked:
                return not pivot, score, -page, -offset
            distance = min(abs(page-p[2]) for p in picked)
            return len(picked) == 1 and pivot, score[0], distance, score, page
        choice = max(remaining, key=priority)
        picked.append(choice)
        remaining = [row for row in remaining if row[4].casefold().split() != choice[4].casefold().split()]
    pair = contrast_pair(db, job, first, last, topic, picked, inspected, deadline)
    if pair:
        # Keep both originals visible even when the model selects just one.
        # Preserve the same eight-slot cap and reserve an explicit revision.
        selected = [(score, True, page, offset, text) for score, _, page, offset, text in pair]
        keys = {" ".join(row[4].casefold().split()) for row in selected}
        rest = [row for row in picked if " ".join(row[4].casefold().split()) not in keys]
        picked = (selected + rest)[:8]
    return picked, sections, len(inspected)


def original_span(body, offset, text):
    # A passage boundary can split "does not" from the predicate. Restore
    # context within this one verified unit, never across page boundaries.
    end = offset+len(text)
    if body[offset:end] != text:
        raise Refused(410)
    low = max(0, end-1400)
    begin = max((m.end() for m in SPLIT.finditer(body, low, offset)), default=low)
    while begin < offset and body[begin].isspace():
        begin += 1
    boundary = SPLIT.search(body, end)
    finish = min(begin+1400, boundary.start() if boundary else len(body))
    return begin, body[begin:finish].rstrip()


COMPARISON = re.compile(
    r"\b(?:compar(?:e|ing|isons?)|contrasts?|contradict\w*|conflict\w*|differ(?:s|ences?)?|"
    r"(?:dis)?agree(?:s|ment)?|versus|vs|(?:across|both) (?:these |the )?(?:books|sources|works|editions))\b", re.I)


def comparison_terms(topic):
    # Seek the same concept in each original independently, even if this
    # edition contains no literal seed. No text from another source is used.
    expanded = set(topic)
    for key in sorted(concepts(topic)):
        family = FAMILIES.get(key, ())
        if len(expanded) + len(family) <= 80:
            expanded.update(family)
    return expanded


def overview(db, job, scope, first, last, query):
    plan = ChapterQuery(job,first,last,query)
    topic = set(terms(plan.body) if SCRIPT.search(plan.body) else WORD.findall(plan.body.casefold())) - FRAME
    if len(topic) > 40:
        raise Refused(400)
    compare = bool(COMPARISON.search(query) and not SCRIPT.search(query))
    expanded = comparison_terms(topic) if compare else topic
    # A single broad synonym ("learners" for "students") can retrieve an
    # unrelated finding. Prefer a literal anchor and its checked opposing
    # claim. Use a single synonym family only when this range has no seed.
    primary = expanded if len(concepts(topic)) >= 2 else topic
    deadline = time.monotonic() + 4
    db.set_progress_handler(lambda: int(time.monotonic() > deadline), 5000)
    try:
        ready = db.execute("SELECT count(*) FROM pages WHERE state='ready' AND page BETWEEN ? AND ?",
                           (first, last)).fetchone()[0]
        available, gaps = [], []
        if ready < last-first+1:
            next_page = first
            for (page,) in db.execute("SELECT page FROM pages WHERE state='ready' AND page BETWEEN ? AND ? "
                                      "ORDER BY page", (first, last)):
                if page > next_page and len(gaps) < 4:
                    gaps.append([next_page, page-1])
                available.append(page)
                next_page = page+1
            if next_page <= last and len(gaps) < 4:
                gaps.append([next_page, last])
        groups, sampled = [], 0
        for lo,hi in plan.ranges:
            pages = [n for n in available if lo <= n <= hi]
            picked, boundaries, count = collect(db,job,lo,hi,primary,deadline,pages,plan,compare,topic)
            if not picked and primary != expanded:
                picked, boundaries, count = collect(db,job,lo,hi,expanded,deadline,pages,plan,compare,topic)
            groups.append([(row,boundaries) for row in picked])
            sampled += count
        # Round-robin across explicitly requested chapters without
        # increasing the eight passage allowance or widening any citation.
        selected = [(row,edges) for rank in range(8) for group in groups
                    for row,edges in group[rank:rank+1]]
        hits, seen = [], set()
        for (_, pivot, page, offset, text), sections in selected[:8]:
            _, body = checked_text(db, job, page)
            offset, text = original_span(body, offset, text)
            if (page, offset) in seen:
                continue
            seen.add((page, offset))
            hit = citation(db, job, scope, first, last, page, offset, text)
            i = bisect_right(sections, page)
            hit["section"] = dict(first=sections[i-1], last=sections[i]-1, review=pivot)
            hits.append(hit)
        return dict(hits=hits, retrieval="section-extracts",
                    coverage=dict(first=first, last=last, searchable=ready, sampled=sampled, gaps=gaps,
                                  complete=ready == last-first+1))
    except sqlite3.OperationalError as error:
        if getattr(error, "sqlite_errorcode", None) == sqlite3.SQLITE_INTERRUPT:
            raise Refused(503) from None
        raise
    finally:
        db.set_progress_handler(None, 0)
