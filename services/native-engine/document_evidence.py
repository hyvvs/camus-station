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


def read_page(db, job, scope, first, last, options):
    number = options["page"]
    if not first <= number <= last:
        raise Refused(416)
    parts = db.execute("SELECT body FROM passages WHERE rowid BETWEEN ? AND ? ORDER BY rowid",
                       (number * stride(job), (number+1) * stride(job)-1))
    text = "".join(row[0] for row in parts)
    row = db.execute("SELECT * FROM pages WHERE page=?", (number,)).fetchone()
    if not row or row["state"] != "ready" or not text or hashlib.sha256(text.encode()).hexdigest() != row["fingerprint"]:
        raise Refused(409)
    result = dict(page=number, pageIndex=number-1, text=text, label=row["label"],
                  heading=row["heading"], method=row["method"])
    if "citationId" in options:
        start, quote = options["start"], options["quote"]
        hit = citation(db, job, scope, first, last, number, start, quote)
        if hit["citationId"] != options["citationId"] or text[start:hit["end"]] != quote:
            raise Refused(409)
        result["citation"] = hit
    return result


def search(db, job, scope, first, last, query):
    # No user query syntax crosses the FTS boundary. Quotes request a phrase.
    words = list(dict.fromkeys(re.findall(r"[^\W_]+", query, re.UNICODE)))
    if not words or len(words) > 40:
        raise Refused(400)
    if query.startswith('"') and query.endswith('"'):
        match = '"' + " ".join(re.findall(r"[^\W_]+", query)) + '"'
    else:
        match = " OR ".join(f'"{term}"' for term in words)
    # Constrain the index cursor before ranking. Deduplicate pages so a single
    # repeated passage cannot consume the whole evidence budget.
    hits = []
    used = set()
    deadline = time.monotonic() + 4
    db.set_progress_handler(lambda: int(time.monotonic() > deadline), 5000)
    try:
        candidates = db.execute("""
            SELECT body, page, offset FROM passages
            WHERE passages MATCH ? AND rowid BETWEEN ? AND ?
            ORDER BY bm25(passages), rowid LIMIT 96
        """, (match, first * stride(job), (last+1) * stride(job)-1))
        for row in candidates:
            number = row["page"]
            if number in used:
                continue
            used.add(number)
            hits.append(citation(db, job, scope, first, last, number, row["offset"], row["body"]))
            if len(hits) == 8:
                break
        ready = db.execute("SELECT count(*) FROM pages WHERE state='ready' AND page BETWEEN ? AND ?",
                           (first, last)).fetchone()[0]
        return dict(hits=hits, retrieval="page-keywords",
                    coverage=dict(first=first, last=last, searchable=ready, complete=ready == last-first+1))
    except sqlite3.OperationalError:
        raise Refused(503) from None
    finally:
        db.set_progress_handler(None, 0)


def evidence(db, job, scope, action, options):
    first, last = bounds(job, options)
    if action == "search":
        return search(db, job, scope, first, last, options["query"].strip())
    return read_page(db, job, scope, first, last, options)
