"""Read-only, bounded section digests over an already authorized edition."""
from bisect import bisect_right
import json
import re
import sqlite3
import time

from document_evidence import ChapterQuery, SCRIPT, checked_text, citation, folded, script_rows, stride, terms
from document_evidence import DIRECTED, _MARK, footnotes, local_span, outline_links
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
    key = re.sub(r"\b(chapter|section|appendix|page|table|figure|fig\.|p\.|volume|vol\.)\s+\d+(?:\.\d+)*\b",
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


# Build the same small concept sets from the question in each edition.
# A phrase counts as one concept, never as independent evidence for each
# of its words. Only positions in the question plan leave this process.
BROAD_SUMMARY = re.compile(r"\b(?:summari[sz]e|summar(?:y|ies)|overview)\b",re.I)
METHODS = (
    ("retrieval practice", "active recall", "practice testing", "self testing", "testing effect"),
    ("spaced practice", "distributed practice", "spaced repetition", "spacing effect"),
    ("massed practice", "cramming"),
    ("worked examples", "solved examples", "worked solutions"),
    ("drip irrigation", "trickle irrigation"),
)
OUTCOMES = (
    "memory retention retain retains retained remember remembers remembered remembering",
    "comprehension understanding understand understood",
    "performance achievement attainment",
    "scores score grades marks",
    "adults adult",
)
OUTCOMES = tuple(tuple(words.split()) for words in OUTCOMES)
GENERIC = set("their them might through help helps helped using used research paper different "
              "results author explanation explain participants group people topic discuss "
              "studied paper compare connection link links practice example examples also".split())


class QueryTopics:
    def __init__(self, body, topic):
        text = self.normal(body)
        fields, remaining = [], concepts(topic) - GENERIC
        for group in METHODS:
            if any(f" {phrase} " in text for phrase in group):
                fields.append(group)
                for phrase in group:
                    remaining -= concepts(set(phrase.split()))
        self.methods = len(fields)
        for group in OUTCOMES:
            if remaining.intersection(group):
                fields.append(group)
                remaining.difference_update(group)
        for word in sorted(remaining):
            fields.append(tuple(FAMILIES.get(word, (word,))))
        self.fields = fields if 2 <= len(fields) <= 8 and any(len(g)>1 for g in fields) else []
        self.probe = ""
        if self.fields:
            # Search for a concept together with another, so a very
            # frequent subject cannot bury a distant paraphrase.
            main = max(self.fields, key=len) if not self.methods else fields[0]
            others = {term for group in fields if group != main for term in group}
            self.probe = alternatives(main)+" AND "+alternatives(others)

    @staticmethod
    def normal(text):
        return " "+" ".join(WORD.findall(text.casefold()))+" "

    def positions(self, quote):
        text = self.normal(quote)
        slots = [i for i,group in enumerate(self.fields) if any(f" {term} " in text for term in group)]
        if len(slots) < 2 or (self.methods and slots[0] >= self.methods):
            return []
        return slots

    def rows(self, db, low, high):
        return db.execute("SELECT rowid, page, offset, body FROM passages WHERE "
                          "rowid BETWEEN ? AND ? AND passages MATCH ? ORDER BY rowid LIMIT 48",
                          (low, high, self.probe))


def collect(db, job, first, last, topic, deadline, available, plan, compare, original, topics):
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
            if topics and topics.probe:
                yield from topics.rows(db,start*stride(job),stop*stride(job)-1)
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
            probe = topics and topics.probe
            for candidate in sentences(row, set() if probe else topic):
                score, pivot, page, offset, text = candidate
                slots = topics.positions(text) if probe else []
                if probe:
                    literal = topic.intersection(WORD.findall(text.casefold()))
                    if not slots and not literal:
                        continue
                    score = (len(literal)+2*len(slots), *score[1:])
                    candidate = score, pivot, page, offset, text
                if len(anchors) >= 2 and not slots:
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
    return picked, sections, inspected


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


EXPLAIN = re.compile(
    r"\b(?:explain|why|explanations?|connect(?:s|ing)?|relationship between|examples? of|"
    r"how (?:did|does|do|is|are) [^?]{1,140} (?:work|relate|related|cause|lead|affect|happen))\b", re.I)
PROMPT_WORDS = frozenset("why explanation explanations connect connects connecting relationship "
                         "example examples relate related happen".split())
POINTER = re.compile(r"^(?:see(?: also)?|refer to|turn to|compare(?: with)?)\s+"
                     r"(?:chapter|section|part|appendix)\s+", re.I)
CUE = re.compile(r"\b(?:because|therefore|thus|due to|as a result|for (?:example|instance)|"
                 r"this (?:means|explains|happens|occurs)|however|unless|by contrast|instead)\b", re.I)


def include_markers(body, start, text):
    # A typesetter may put markers just after the full stop. Include
    # only a trailing marker run, never the beginning of a definition.
    end = start+len(text)
    following = body[end:]
    extra = re.match(r"(?:[ \t]+(?:"+_MARK.pattern+r")){1,4}(?=[ \t]*(?:\n|$))",following)
    if extra and len(text)+extra.end()<=1400:
        return text+extra[0]
    return text


def include_pointer(body, start, text):
    # Include a short standalone direction verbatim, not the next paragraph.
    end = start+len(text)
    following = body[end:end+180].lstrip(" \t\n")
    if POINTER.match(following):
        stop = SPLIT.search(following)
        addition = following[:stop.start()] if stop else following
        finish = end + len(body[end:end+180]) - len(following) + len(addition)
        if finish-start <= 1400 and addition.endswith((".", "!", "?")):
            return body[start:finish]
    return text


def nearby_sentences(body, begin, end, reverse=False):
    # Do not silently clip a qualification at the edge of a search window.
    low, high = (max(begin, end-2400), end) if reverse else (begin, min(end, begin+2400))
    boundaries = list(SPLIT.finditer(body, low, high))
    starts = [low] + [m.end() for m in boundaries]
    stops = [m.start() for m in boundaries] + [high]
    pairs = list(zip(starts, stops))
    for a,b in (reversed(pairs) if reverse else pairs):
        if (a == low and low != begin) or (b == high and high != end):
            continue
        text = body[a:b].strip()
        if text:
            yield body.index(text,a,b), text


def link_passages(db, job, scope, first, last, plan, hits, sampled, deadline):
    """One hop from a search hit. No recursive expansion or extra model slots."""
    # Each requested range keeps its first hit even if another chapter
    # supplies enough examples to fill all eight slots.
    required = {h["citationId"] for h in hits if h["section"]["review"]}
    for a,b in plan.ranges:
        leader = next((h for h in hits if a <= h["page"] <= b), None)
        if leader:
            required.add(leader["citationId"])
    parents, additions = set(), []
    for anchor in hits[:4]:
        if "connection" in anchor:
            continue
        page, quote = anchor["page"], anchor["quote"]
        lo, hi = next(bounds for bounds in plan.ranges if bounds[0] <= page <= bounds[1])
        lo, hi = local_span(job, page, lo, hi)
        _, body = checked_text(db, job, page)
        targets = []
        # A casual mention of something "in chapter X" is a navigation
        # option, not a reason to include it automatically as evidence.
        pointers = " ".join(m[0] for m in DIRECTED.finditer(quote) if POINTER.match(m[0]))
        for link in outline_links(db, job, first, last, text=pointers, exclude={page}):
            n = link["page"]
            if any(a <= n <= b for a,b in plan.ranges):
                targets.append((n, "reference", False))
        for reverse, edge in ((False,anchor["end"]), (True,anchor["start"])):
            n = page
            if not (body[:edge] if reverse else body[edge:]).strip():
                n += -1 if reverse else 1
            if lo <= n <= hi:
                targets.append((n, "context", reverse))
        terms = concepts(set(WORD.findall(quote.casefold()))) - {"see","also","refer","turn","because"}
        for n, kind, reverse in targets:
            if time.monotonic() > deadline:
                raise Refused(503)
            if not db.execute("SELECT 1 FROM pages WHERE page=? AND state='ready'", (n,)).fetchone():
                continue
            original = body if n == page else checked_text(db,job,n)[1]
            sampled.add(n)
            start = anchor["end"] if n == page and not reverse else 0
            end = anchor["start"] if n == page and reverse else len(original)
            for offset, text in nearby_sentences(original,start,end,reverse):
                words = set(WORD.findall(text.casefold()))
                shared = terms & concepts(words)
                marked = CUE.search(text) or (reverse and CUE.search(quote))
                anaphora = re.match(r"^(?:this|these|it|they|therefore|thus)\b", text, re.I)
                follows = kind=="context" and not reverse and marked and anaphora
                if (kind == "context" and not marked) or not (shared or follows):
                    if kind == "context":
                        break  # Only the immediate neighbor can supply context.
                    continue
                if len(text) > 1400 or len(words) < 3:
                    break
                existing = next((h for h in hits+additions if h["page"] == n and
                                 h["start"] < offset+len(text) and offset < h["end"]), None)
                if existing:
                    if (existing["citationId"] in parents or "connection" in existing or
                            existing["quote"] != text):
                        break
                    target = existing
                else:
                    if len(required | parents | {anchor["citationId"]}) + len(additions) >= 8:
                        break
                    target = citation(db,job,scope,first,last,n,offset,text)
                    bounds = next(b for b in plan.ranges if b[0] <= n <= b[1])
                    a,b = local_span(job,n,*bounds)
                    target["section"] = dict(first=a,last=b,review=bool(words & REVISION))
                    additions.append(target)
                target["connection"] = dict(anchor=anchor["citationId"],kind=kind)
                parents.add(anchor["citationId"])
                break
    # Retain revisions and original rank, placing related passages beside
    # their anchors for small lesson budgets. Drop orphaned links below.
    rows = hits + additions
    ordered = []
    for h in hits:
        if "connection" not in h:
            ordered.append(h)
            ordered.extend(r for r in rows if r.get("connection",{}).get("anchor")==h["citationId"])
    kept = sorted(ordered,key=lambda h:(h["citationId"] not in required, not h["section"]["review"]))[:8]
    ids = {h["citationId"] for h in kept}
    for h in kept:
        if h.get("connection",{}).get("anchor") not in ids:
            h.pop("connection",None)
    return kept


def attach_notes(db,job,scope,first,last,hits):
    """Keep an annotated claim and its notes together inside eight slots."""
    bundles, notes = [], {}
    for hit in hits:
        refs = []
        if _MARK.search(hit["quote"]):
            _, body = checked_text(db,job,hit["page"])
            spans,missing = footnotes(body,hit["start"],hit["quote"])
            if missing:
                hit["unresolvedNotes"] = missing
            for start,end in spans:
                key = (hit["page"],start)
                if key not in notes:
                    note = citation(db,job,scope,first,last,hit["page"],start,body[start:end])
                    note.update(footnote=True,section=dict(hit["section"],review=False))
                    notes[key] = note
                refs.append(notes[key])
            if refs:
                hit["notes"] = [ref["citationId"] for ref in refs]
        bundles.append((hit,refs))
    if not notes:
        return hits,0
    kept, seen, omitted = [], set(), 0
    # When a note matched the query on its own, replace that fragment
    # with the complete definition and its own exact citation only once.
    # Preserve a direct multi-concept answer even when a run of incidental
    # numbers fills all remaining review slots. Keep revisions ahead of
    # other candidates, including less relevant mentions of a single term.
    leader = next((h for h,_ in bundles if h.get("topics")),None)
    for hit,refs in sorted(bundles,key=lambda pair: (
            pair[0] is not leader, not pair[0]["section"]["review"])):
        if any(n["page"]==hit["page"] and n["start"] <= hit["start"] < n["end"] for n in notes.values()):
            continue
        extra = [n for n in refs if n["citationId"] not in seen]
        if len(kept)+1+len(extra)>8:
            omitted += 1
            continue
        kept.extend([hit,*extra])
        seen.update(r["citationId"] for r in [hit,*extra])
    for hit in kept:
        if hit.get("connection",{}).get("anchor") not in seen:
            hit.pop("connection",None)
    return kept,omitted


def overview(db, job, scope, first, last, query):
    plan = ChapterQuery(job,first,last,query)
    topic = set(terms(plan.body) if SCRIPT.search(plan.body) else WORD.findall(plan.body.casefold())) - FRAME
    explain = bool(EXPLAIN.search(query)) and not (query.startswith('"') and query.endswith('"'))
    if explain:
        topic -= PROMPT_WORDS
    if topic - {"footnote","footnotes","exception","exceptions","limitations"}:
        topic -= {"footnote","footnotes","exception","exceptions","limitations"}
    if len(topic) > 40:
        raise Refused(400)
    compare = bool(COMPARISON.search(query) and not SCRIPT.search(query))
    topics = (QueryTopics(plan.body,topic) if not SCRIPT.search(query) and
              (explain or compare or not BROAD_SUMMARY.search(query)) and not query.startswith('"') else None)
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
        groups, sampled = [], set()
        for lo,hi in plan.ranges:
            pages = [n for n in available if lo <= n <= hi]
            picked, boundaries, count = collect(db,job,lo,hi,primary,deadline,pages,plan,compare,topic,topics)
            if not picked and primary != expanded:
                sampled.update(count)
                picked, boundaries, count = collect(db,job,lo,hi,expanded,deadline,pages,plan,compare,topic,topics)
            groups.append([(row,boundaries) for row in picked])
            sampled.update(count)
        # Round-robin across explicitly requested chapters without
        # increasing the eight passage allowance or widening any citation.
        selected = [(row,edges) for rank in range(8) for group in groups
                    for row,edges in group[rank:rank+1]]
        hits, seen = [], set()
        for (_, pivot, page, offset, text), sections in selected[:8]:
            _, body = checked_text(db, job, page)
            offset, text = original_span(body, offset, text)
            text = include_markers(body,offset,text)
            if explain:
                text = include_pointer(body,offset,text)
                if any(h["page"] == page and h["start"] <= offset < h["end"] for h in hits):
                    continue
            if (page, offset) in seen:
                continue
            seen.add((page, offset))
            hit = citation(db, job, scope, first, last, page, offset, text)
            i = bisect_right(sections, page)
            hit["section"] = dict(first=sections[i-1], last=sections[i]-1, review=pivot)
            hits.append(hit)
        if explain and hits:
            hits = link_passages(db,job,scope,first,last,plan,hits,sampled,deadline)
        if topics and topics.probe:
            for hit in hits:
                if slots := topics.positions(hit["quote"]):
                    hit["topics"] = slots
        hits,omitted = attach_notes(db,job,scope,first,last,hits)
        return dict(hits=hits, retrieval="section-extracts",
                    coverage=dict(first=first, last=last, searchable=ready, sampled=len(sampled), gaps=gaps,
                                  **({"omittedBundles":omitted} if omitted else {}),
                                  complete=ready == last-first+1))
    except sqlite3.OperationalError as error:
        if getattr(error, "sqlite_errorcode", None) == sqlite3.SQLITE_INTERRUPT:
            raise Refused(503) from None
        raise
    finally:
        db.set_progress_handler(None, 0)
