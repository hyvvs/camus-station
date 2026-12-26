"""Opt-in semantic ranking of native Knowledge evidence, scoped before embedding.

The page job remains authoritative. Its disposable vectors cannot be used to
read text independently or change the learner's configured KB backend.
"""
import asyncio
from bisect import bisect_right
from array import array
import hashlib
import hmac
import math
import os
import time

from document_evidence import ChapterQuery, stride, citation, digest, search, spread, checked_text, check_hits
from document_index import Refused, bounds, reserve, writer

# Short-lived confirmation for one provider configuration, including credentials.
# Only the non-secret native vector-space identity is stored in the derivative.
_CONFIRM = os.urandom(32)
BATCH = 12


def binding():
    from deeptutor.services.rag import embedding_binding as native
    try:
        catalog = native.load_catalog()
        selected = native.default_selection(catalog)
        if not selected:
            raise Refused(424)
        config = native.get_embedding_config(selected, catalog=catalog)
        fields = native.binding_fields(selected, config)
        signature = digest([selected, fields["embedding_signature"], config.effective_url or config.base_url])
        token = hmac.new(_CONFIRM, (signature + repr(config)).encode(), hashlib.sha256).hexdigest()
        return config, signature, token
    except Exception:
        raise Refused(424) from None


def vector(values):
    norm = math.hypot(*values)
    if not 0 < norm < math.inf or len(values) > 32768:
        raise ValueError()
    return array("f", (value / norm for value in values))


def embed(config, texts, role, token):
    from deeptutor.services.embedding import get_embedding_client
    from deeptutor.services.embedding.validation import validate_embedding_batch

    async def request():
        client = get_embedding_client(config)
        return await asyncio.wait_for(client.embed(texts, input_type=role), timeout=40)

    if binding()[2] != token:
        raise Refused(412)
    try:
        rows = validate_embedding_batch(asyncio.run(request()), expected_count=len(texts),
                                        binding=config.binding, model=config.model)
        if config.dim and any(len(row) != config.dim for row in rows):
            raise ValueError()
        result = [vector(row) for row in rows]
    except Exception:
        raise Refused(502) from None
    if binding()[2] != token:
        raise Refused(412)
    return result


def pending(db, key, low, high):
    return db.execute("""
        SELECT p.rowid AS id, p.page, p.body FROM passages p
        LEFT JOIN vectors v ON v.space=? AND v.id=p.rowid
        WHERE p.rowid BETWEEN ? AND ? AND v.id IS NULL
        ORDER BY p.rowid LIMIT ?
    """, (key, low, high, BATCH)).fetchall()


def checkpoint(db, job, folder, config, key, token, low, high, options, source):
    import fcntl
    # Avoid duplicate paid requests without locking other readers or the
    # global page writer across a network call.
    with (folder / ".embedding").open("a+b") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Refused(429) from None
        rows = pending(db, key, low, high)
        if not rows or rows[0]["id"] != options["nextPassage"]:
            return
        # Use the range-bound row ID to choose the authorized units.
        numbers = sorted({row["id"] // stride(job) for row in rows})
        if source:
            source.require(numbers)
        for number in numbers:
            checked_text(db, job, number)
            if source:
                source.confirm(db, number)
        reserve(folder.parent, 8 * 1024**2)
        values = embed(config, [r["body"] for r in rows], "search_document", token)
        if source:
            source.recheck()
        with writer(folder.parent), db:
            reserve(folder.parent, 8 * 1024**2)
            prior = db.execute("SELECT length(data) FROM vectors WHERE space=? LIMIT 1", (key,)).fetchone()
            if prior and prior[0] != len(values[0])*4:
                raise Refused(502)
            db.executemany("INSERT INTO vectors VALUES(?,?,?)",
                           ((key, r["id"], v.tobytes()) for r, v in zip(rows, values, strict=True)))


def ranked(db, job, scope, first, last, key, query, plan):
    # Ordered scan keeps one candidate per page and a bounded top list.
    # Perform the range cut in SQL before any similarity calculation.
    import numpy as np
    deadline = time.monotonic() + 8
    # Exclude unrequested chapters before similarity scoring.
    intervals = " OR ".join("id BETWEEN ? AND ?" for _ in plan.ranges)
    params = [v for lo,hi in plan.ranges for v in (lo*stride(job), (hi+1)*stride(job)-1)]
    rows = db.execute(f"SELECT id,data FROM vectors WHERE space=? AND ({intervals}) ORDER BY id",
                      (key, *params))
    starts = plan.bands(job, first, last)
    leaders, top = {}, {}
    while batch := rows.fetchmany(128):
        if time.monotonic() > deadline:
            raise Refused(503)
        if any(len(row["data"]) != len(query)*4 for row in batch):
            raise Refused(502)
        matrix = np.frombuffer(b"".join(row["data"] for row in batch), dtype=np.float32).reshape(len(batch), -1)
        scores = np.einsum("ij,j->i", matrix, np.asarray(query))
        for row, score in zip(batch, scores, strict=True):
            pid = row["id"]
            number = pid // stride(job)
            if score > 0 and any(lo <= number <= hi for lo,hi,_,_ in plan.focus):
                score *= 1.1
            if math.isfinite(score) and score > top.get(number, (0,))[0]:
                top[number] = (float(score), pid)
                group = bisect_right(starts, number)
                if group not in leaders or score > leaders[group][1][0]:
                    leaders[group] = number, top[number]
        top = dict(sorted(top.items(), key=lambda item: -item[1][0])[:16])
    top.update(leaders.values())
    for number, (_, pid) in sorted(top.items(), key=lambda item: -item[1][0]):
        row = db.execute("SELECT body,offset FROM passages WHERE rowid=?", (pid,)).fetchone()
        if not row:
            raise Refused(410)
        yield citation(db, job, scope, first, last, number, row["offset"], row["body"])


def combine(terms, similar, starts):
    # Reciprocal rank fusion. Reward agreement on the same passage, then
    # keep distinct pages. Quotes remain exact and are never synthesized.
    ranks, evidence = {}, {}
    for group in (terms, similar):
        for i, hit in enumerate(group):
            cid = hit["citationId"]
            ranks[cid] = ranks.get(cid, 0) + 1/(30+i)
            evidence[cid] = hit
    pages = {}
    for cid in sorted(ranks, key=ranks.get, reverse=True):
        hit = evidence[cid]
        pages.setdefault(hit["page"], hit)
    return spread(pages.values(), starts)


def semantic(db, job, folder, action, options, source):
    first, last = bounds(job, options)
    low, high = first * stride(job), (last+1) * stride(job) - 1
    config, key, token = binding()
    if action != "semantic-info" and not hmac.compare_digest(token, options["profile"]):
        raise Refused(412)
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='vectors'").fetchone():
        # Opening a comparison probes both sources concurrently. The probe
        # must not compete for a writer lock or create any derivative.
        if action == "semantic-info":
            total = db.execute("SELECT count(*) FROM passages WHERE rowid BETWEEN ? AND ?", (low, high)).fetchone()[0]
            first_row = db.execute("SELECT rowid FROM passages WHERE rowid BETWEEN ? AND ? ORDER BY rowid LIMIT 1",
                                   (low, high)).fetchone()
            return dict(profile=token, model=config.model, embedded=0, passages=total,
                        nextPassage=first_row[0] if first_row else None)
        if action == "semantic":
            raise Refused(412)
        with writer(folder.parent), db:
            reserve(folder.parent, 1024**2)
            db.execute("CREATE TABLE IF NOT EXISTS vectors(space TEXT, id INTEGER, data BLOB, "
                       "PRIMARY KEY(space,id)) WITHOUT ROWID")
    if action == "vectors":
        if job["stopped"]:
            raise Refused(409)
        checkpoint(db, job, folder, config, key, token, low, high, options, source)
    total = db.execute("SELECT count(*) FROM passages WHERE rowid BETWEEN ? AND ?", (low, high)).fetchone()[0]
    done = db.execute("SELECT count(*) FROM vectors WHERE space=? AND id BETWEEN ? AND ?",
                      (key, low, high)).fetchone()[0]
    missing = pending(db, key, low, high) if total != done else []
    result = dict(profile=token, model=config.model, embedded=done, passages=total,
                  nextPassage=missing[0]["id"] if missing else None)
    if action == "semantic":
        if not done:
            raise Refused(412)
        text = options["query"].strip()
        plan = ChapterQuery(job,first,last,text)
        lexical = search(db, job, folder.name, first, last, text, plan)
        exact = text.startswith('"') and text.endswith('"')
        if exact or not plan.ranges:
            hits = lexical["hits"]
        else:
            query, = embed(config, [text], "search_query", token)
            similar = ranked(db, job, folder.name, first, last, key, query, plan)
            hits = combine(lexical["hits"], similar, plan.bands(job, first, last))
        check_hits(db, job, hits)
        if source:
            for hit in hits:
                hit["location"] = source.confirm(db, hit["page"])
        result.update(hits=hits, contents=lexical["contents"], coverage=lexical["coverage"],
                      retrieval="page-keywords" if exact else "hybrid")
    return result
