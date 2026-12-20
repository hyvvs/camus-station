"""Bounded lexical evidence from native page checkpoints. No model dispatch."""
import hashlib
import json
import re
import sqlite3
import time

from document_index import Refused, bounds

STRIDE = 256  # At most 141 passages per page under the page/segment budgets.

# An EPUB chapter may be much longer than one page. Leave existing
# PDF row ids untouched. At 2 MiB and a minimum 700-character split
# this leaves headroom even for an unbroken chapter of ASCII text.
UNIT_STRIDE = 4096


def stride(job):
    return UNIT_STRIDE if job["stamp"] == "native" or job["stamp"].startswith("units:") else STRIDE


def digest(value):
    return hashlib.sha256(json.dumps(value, separators=(",", ":")).encode()).hexdigest()


def citation(db, job, scope, first, last, page, start, quote):
    meta = db.execute("SELECT * FROM pages WHERE page=?", (page,)).fetchone()
    if not meta or meta["state"] != "ready" or not first <= page <= last:
        raise Refused(409)
    end = start + len(quote)
    identity = digest([scope, job["sha"], first, last, page, meta["fingerprint"], start, end, quote])
    return dict(citationId=identity, page=page, pageIndex=page-1, label=meta["label"],
                heading=meta["heading"], method=meta["method"], first=first, last=last,
                start=start, end=end, quote=quote, pageSha256=meta["fingerprint"])


# Explicit references use the last component only. A parent title repeated
# in a nested heading is not a second destination. Never assign chapter
# numbers by position or confuse 4, 4.1 and 4.10.
REFERENCE = re.compile(r"\b(chapter|section|part|appendix)[ \t]+"
                       r"([1-9][0-9]{0,5}(?:\.[0-9]{1,5}){0,5}|[a-z])"
                       r"(?![\w/]|[.\u2013\u2014-][0-9])", re.I)


DIRECTED = re.compile(r"\b(?:see(?: also)?|refer to|in|compare(?: with)?|from|as in|turn to)\s+"
                      + REFERENCE.pattern, re.I)


def heading_key(value):
    return " ".join(folded(value).split())


def reference(match):
    if not match:
        return None
    kind, number = match.groups()
    if number.isalpha() and kind.lower() != "appendix":
        return None
    return kind.title() + " " + number.upper()


def outline_links(db, job, first, last, *, query=None, text=None, exclude=()):
    """Return bounded navigation targets only. Each click reopens a scoped original."""
    if query is None:
        requested = {}
        for match in DIRECTED.finditer(text):
            key = reference(match)
            if key:
                requested.setdefault(key, set())
                if len(requested) == 16:
                    break
        if not requested:
            return []
    else:
        needle = heading_key(query)
        if not needle:
            return []
    found = {}
    for number, path in json.loads(job["outline"]):
        if query is not None and not first <= number <= last:
            continue
        title = path.rsplit(" / ", 1)[-1].strip()
        match = REFERENCE.match(title)
        key = reference(match)
        if query is None:
            if key in requested:
                requested[key].add(number)
        else:
            names = [title]
            if key:
                names.extend([key, title[match.end():].lstrip(" .:–—-")])
            if any(needle == heading_key(v) for v in names):
                found.setdefault(number, title)
    if query is None:
        for key, pages in requested.items():
            if len(pages) == 1:
                found.setdefault(next(iter(pages)), key)
    links = []
    for number, label in found.items():
        if first <= number <= last and number not in exclude and db.execute(
                "SELECT 1 FROM pages WHERE page=? AND state='ready'", (number,)).fetchone():
            links.append(dict(page=number, label=label, kind="heading"))
            if len(links) == 4:
                break
    return links


def context_pages(db, job, number, first, last, text):
    # Return locators only. Fetching any text requires a fresh authorized read.
    adjacent = [row[0] for row in db.execute(
        "SELECT page FROM pages WHERE page IN (?,?) AND page BETWEEN ? AND ? AND state='ready' ORDER BY page",
        (number-1, number+1, first, last))]
    links = []
    if stride(job) == STRIDE:
        # Page mentions are navigation hints, never evidence for a claim.
        # Avoid guessing printed numbering when labels are missing or ambiguous.
        seen = set()
        for match in re.finditer(r"\b(?:page|p\.)\s*([1-9]\d{0,6})\b", text, re.I):
            label = match[1]
            if label in seen:
                continue
            seen.add(label)
            rows = db.execute("SELECT page FROM pages WHERE label=? AND page BETWEEN ? AND ? "
                              "AND state='ready' LIMIT 2", (label, first, last)).fetchall()
            target = rows[0][0] if len(rows) == 1 else None
            if not rows and first <= int(label) <= last:
                physical = db.execute("SELECT label FROM pages WHERE page=? AND state='ready'", (int(label),)).fetchone()
                if physical and not physical[0]:
                    target = int(label)
            if target and target != number and target not in adjacent:
                links.append(dict(page=target, label=label))
            if len(links) == 4 or len(seen) == 16:
                break
    if len(links) < 4:
        excluded = {number, *adjacent, *(link["page"] for link in links)}
        links.extend(outline_links(db, job, first, last, text=text, exclude=excluded)[:4-len(links)])
    return dict(adjacent=adjacent, mentions=links)


def checked_text(db, job, number):
    row = db.execute("SELECT * FROM pages WHERE page=?", (number,)).fetchone()
    if not row or row["state"] != "ready":
        raise Refused(409)
    base = number * stride(job)
    parts = db.execute("SELECT rowid, page, offset, body FROM passages WHERE rowid BETWEEN ? AND ? ORDER BY rowid",
                       (base, base + stride(job) - 1))
    bodies, end = [], 0
    for rid, page, offset, body in parts:
        if (rid != base + len(bodies) or page != number or offset != end
                or not isinstance(body, str) or not 0 < len(body) <= 1400):
            raise Refused(410)
        bodies.append(body)
        end += len(body)
    text = "".join(bodies)
    if not text or hashlib.sha256(text.encode()).hexdigest() != row["fingerprint"]:
        raise Refused(410)
    return row, text


def check_hits(db, job, hits):
    for hit in hits:
        _, text = checked_text(db, job, hit["page"])
        if text[hit["start"]:hit["end"]] != hit["quote"]:
            raise Refused(410)


def read_page(db, job, scope, first, last, options):
    number = options["page"]
    if not first <= number <= last:
        raise Refused(416)
    row, text = checked_text(db, job, number)
    result = dict(page=number, pageIndex=number-1, text=text, label=row["label"],
                  heading=row["heading"], method=row["method"],
                  **context_pages(db, job, number, first, last, text))
    if "citationId" in options:
        start, quote = options["start"], options["quote"]
        hit = citation(db, job, scope, first, last, number, start, quote)
        if hit["citationId"] != options["citationId"] or text[start:hit["end"]] != quote:
            raise Refused(409)
        result["citation"] = hit
    return result


def bands(job, first, last):
    """Window the requested range only, using outline boundaries when possible."""
    size = last - first + 1
    if size <= 8:
        return [first]
    chapters = sorted({first} | {n for n, _ in json.loads(job["outline"]) if first < n <= last})
    # Sparse or clipped outlines shouldn't bias retrieval towards front matter.
    if len(chapters) >= 8 and max(b-a for a, b in zip(chapters, chapters[1:]+[last+1])) <= size/3:
        return [chapters[i*len(chapters)//8] for i in range(8)]
    return [first + i*size//8 for i in range(8)]


def spread(ranked, starts):
    """Retain the best match, then one per region before filling by score."""
    from bisect import bisect_right
    regions, pages = set(), set()
    leaders, extras = [], []
    for item in ranked:
        number = item["page"]
        if number in pages:
            continue
        pages.add(number)
        group = bisect_right(starts, number)
        (extras if group in regions else leaders).append(item)
        regions.add(group)
    return (leaders + extras)[:8]


def across_boundary(db, match, low, high, deadline):
    # FTS rows never overlap so offsets can reconstruct a unit exactly.
    # Recover quoted phrases straddling a split without joining two pages.
    terms = re.findall(r"[^\W_]+", match)
    if len(terms) < 2:
        return
    phrase = re.compile(r"(?<![^\W_])" + r"[\W_]+".join(terms) + r"(?![^\W_])", re.I)
    rows = db.execute("""
        SELECT a.page, a.offset, a.body, b.body AS following
        FROM passages a JOIN passages b ON b.rowid=a.rowid+1 AND b.page=a.page
        WHERE a.body MATCH ? AND a.rowid BETWEEN ? AND ? ORDER BY a.rowid
    """, ('"' + terms[0] + '"', low, high-1))
    for row in rows:
        if time.monotonic() > deadline:
            raise Refused(503)
        body, cut = row["body"] + row["following"], len(row["body"])
        for found in phrase.finditer(body):
            if found.start() < cut < found.end() and found.end()-found.start() <= 1400:
                offset = max(0, found.end()-1400, found.start()-240)
                yield dict(page=row["page"], offset=row["offset"]+offset,
                           body=body[offset:offset+1400], score=0)
                break


# unicode61 treats an entire unspaced paragraph as one token and splits
# some scripts at vowel signs. Match a temporary view, never rewrite offsets.
SCRIPT = re.compile(r"[\u0590-\u0eff\u1000-\u109f\u1780-\u17ff\u3040-\u30ff"
                    r"\u3400-\u9fff\uac00-\ud7af\ufb1d-\ufeff\U00020000-\U000323af]")
OPTIONAL_MARKS = re.compile(r"[\u0591-\u05bd\u05bf\u05c1\u05c2\u05c4\u05c5\u05c7"
                            r"\u0640\u064b-\u0652\u0670]")


def folded(value):
    import unicodedata
    value = unicodedata.normalize("NFKC", value).casefold()
    return OPTIONAL_MARKS.sub("", value)


def terms(value):
    """Keep combining vowels with their base, including in a mixed query."""
    import unicodedata
    value = folded(value)
    return "".join(ch if ch.isalnum() or unicodedata.category(ch).startswith("M")
                   else " " for ch in value).split()


def script_rows(db, low, high, needles, deadline, *, reverse=False, limit=96):
    # Seek only inside the authorized interval. A small overlapping window
    # covers terms split across two chunks of the same original unit.
    order = "DESC" if reverse else "ASC"
    rows = db.execute("SELECT rowid, page, offset, body FROM passages "
                      f"WHERE rowid BETWEEN ? AND ? ORDER BY rowid {order}", (low, high))
    previous = None
    for row in rows:
        if time.monotonic() > deadline:
            raise Refused(503)
        parts = [(row["offset"],row["body"])]
        if previous is not None and previous["page"] == row["page"]:
            a,b = (row,previous) if reverse else (previous,row)
            if a["offset"] + len(a["body"]) == b["offset"]:
                cut = max(0,len(a["body"])-700)
                parts.append((a["offset"]+cut,a["body"][cut:]+b["body"][:700]))
        previous = row
        for offset,body in parts:
            view = " ".join(folded(body).split())
            found = sum(needle in view for needle in needles)
            if found:
                yield dict(rowid=row["rowid"],page=row["page"],offset=offset,body=body,score=-found)
                limit -= 1
                if not limit:
                    return
                break


def search(db, job, scope, first, last, query):
    # No user query syntax crosses the FTS boundary. Quotes request a phrase.
    complex_script = SCRIPT.search(query)
    words = list(dict.fromkeys(terms(query) if complex_script else re.findall(r"[^\W_]+", query)))
    if not words or len(words) > 40:
        raise Refused(400)
    quoted = query.startswith('"') and query.endswith('"')
    if quoted:
        match = '"' + " ".join(re.findall(r"[^\W_]+", query)) + '"'
    else:
        match = " OR ".join(f'"{term}"' for term in words)
    starts = bands(job, first, last)
    candidates = []
    deadline = time.monotonic() + 4
    db.set_progress_handler(lambda: int(time.monotonic() > deadline), 5000)
    try:
        for begin, end in zip(starts, starts[1:]+[last+1]):
            low, high = begin*stride(job), end*stride(job)-1
            if complex_script:
                needles = [" ".join(folded(query[1:-1]).split())] if quoted else words
                rows = script_rows(db, low, high, needles, deadline)
            else:
                rows = db.execute("""
                    SELECT body, page, offset, bm25(passages) AS score FROM passages
                    WHERE passages MATCH ? AND rowid BETWEEN ? AND ?
                    ORDER BY score, rowid LIMIT 96
                """, (match, low, high))
            used = set()
            for group in (rows, across_boundary(db, match, low, high, deadline) if quoted and not complex_script else ()):
                if len(used) >= 8:
                    break
                for row in group:
                    if row["page"] in used:
                        continue
                    candidates.append(row)
                    used.add(row["page"])
                    if len(used) == 8:
                        break
        ranked = sorted(candidates, key=lambda row: (row["score"], row["page"], row["offset"]))
        hits = [citation(db, job, scope, first, last, row["page"], row["offset"], row["body"])
                for row in spread(ranked, starts)]
        ready = db.execute("SELECT count(*) FROM pages WHERE state='ready' AND page BETWEEN ? AND ?",
                           (first, last)).fetchone()[0]
        # A heading match opens the original. It is never a quotation,
        # embedding, or model input, even when there are no body hits.
        contents = [] if quoted else outline_links(db, job, first, last, query=query)
        return dict(hits=hits, contents=contents, retrieval="page-keywords",
                    coverage=dict(first=first, last=last, searchable=ready, complete=ready == last-first+1))
    except sqlite3.OperationalError as error:
        if getattr(error, "sqlite_errorcode", None) == sqlite3.SQLITE_INTERRUPT:
            raise Refused(503) from None
        raise
    finally:
        db.set_progress_handler(None, 0)


def evidence(db, job, scope, action, options):
    first, last = bounds(job, options)
    if action in {"search", "overview"}:
        from document_overview import overview
        retrieve = overview if action == "overview" else search
        result = retrieve(db, job, scope, first, last, options["query"].strip())
        if action == "search":  # overview already reopens each original to restore sentence boundaries
            check_hits(db, job, result["hits"])
        return result
    return read_page(db, job, scope, first, last, options)
