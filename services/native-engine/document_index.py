"""Private, disposable page derivatives for the native Knowledge service.

Each directory belongs to a single captured grant and version. Original native
records, the configured semantic index, and the context vault are never edited.
"""
from contextlib import contextmanager, closing
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import time

MAX_BYTES = 256 * 1024**2
RESERVE = 2 * 1024**3
CACHE_BUDGET = 1536 * 1024**2
PAGE_LIMIT = 100_000
SLICE = 12
TEXT_LIMIT = 96 * 1024
HEX = re.compile("[0-9a-f]{64}")
WORKER = Path(__file__).with_name("document_worker.py")


class Refused(Exception):
    def __init__(self, status):
        self.status = status


def reserve(root, extra):
    # Shared writer lock covers the length check, download and page commits.
    if shutil.disk_usage(root).free < RESERVE + extra:
        raise Refused(507)
    used = sum(p.stat().st_size for p in root.glob("*/*") if p.is_file())
    if used + extra > CACHE_BUDGET:
        raise Refused(507)


@contextmanager
def writer(root):
    # Released by the kernel on crash. Readers use read-only snapshots.
    import fcntl
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (root / ".writer").open("a+b") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Refused(429) from None
        # A killed prepare can leave an incomplete download. Expire only
        # our private working copies. A later resume re-fetches the original.
        cutoff = time.time() - 24 * 3600
        for child in root.iterdir():
            if not HEX.fullmatch(child.name) or child.is_symlink() or not child.is_dir():
                continue
            (child / "incoming").unlink(missing_ok=True)
            (child / "incoming.units").unlink(missing_ok=True)
            for path in child.glob("extract.*"):
                if path.is_file():
                    path.unlink()
            for spool in (child / "source.pdf", child / "source.units"):
                if spool.exists() and spool.stat().st_mtime < cutoff:
                    spool.unlink()
        yield lock


def location(root, source, version, parser):
    if not HEX.fullmatch(source) or not HEX.fullmatch(version):
        raise Refused(400)
    key = hashlib.sha256(f"{source}:{version}:{parser}".encode()).hexdigest()
    return root / key


@contextmanager
def database(folder, create=False):
    uri = (folder / "pages.sqlite").as_uri() + ("?mode=rwc" if create else "?mode=rw")
    with closing(sqlite3.connect(uri, uri=True, timeout=3)) as db:
        db.row_factory = sqlite3.Row
        if create:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS job (
                    id INTEGER PRIMARY KEY CHECK(id=1), sha TEXT, total INTEGER,
                    cursor INTEGER, stopped INTEGER, stamp TEXT, outline TEXT
                );
                CREATE TABLE IF NOT EXISTS pages (
                    page INTEGER PRIMARY KEY, label TEXT, heading TEXT, method TEXT,
                    state TEXT, fingerprint TEXT
                );
                CREATE INDEX IF NOT EXISTS by_state ON pages(state,page);
                CREATE VIRTUAL TABLE IF NOT EXISTS passages USING fts5(
                    body, page UNINDEXED, offset UNINDEXED, tokenize='unicode61'
                );
            """)
        yield db


def stamp(path):
    stat = path.stat()
    return f"{stat.st_ino}:{stat.st_size}:{stat.st_mtime_ns}"


# Only files generated inside this exact derivative partition are eligible.
CACHE_FILES = ("pages.sqlite", "pages.sqlite-journal", "pages.sqlite-wal",
               "pages.sqlite-shm", "source.units", "source.pdf", ".embedding")


@contextmanager
def lease(folder, exclusive=False):
    """Keep cleanup out of active readers, including in-flight embeddings."""
    import fcntl
    handle = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(handle, (fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH) | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Refused(429) from None
        yield
    finally:
        os.close(handle)


def review_cache(folder):
    files = []
    for name in CACHE_FILES:
        path = folder / name
        if path.is_symlink():
            raise Refused(409)
        if path.is_file():
            files.append((name, stamp(path), path.stat().st_size))
    token = hashlib.sha256(json.dumps([folder.name, files]).encode()).hexdigest()
    return dict(cacheBytes=sum(size for _,_,size in files), cacheToken=token)


def storage(root, folder, token=None):
    if folder.parent != root or not HEX.fullmatch(folder.name) or folder.is_symlink():
        raise Refused(409)
    if not folder.exists():
        return dict(cacheBytes=0)
    if token is None:
        with lease(folder):
            return review_cache(folder)
    with writer(root), lease(folder, exclusive=True):
        if review_cache(folder)["cacheToken"] != token:
            raise Refused(409)
        for name in CACHE_FILES:
            (folder / name).unlink(missing_ok=True)
        return dict(cacheBytes=0, state="unprepared")


def run_worker(lock, folder, action, pages=()):
    try:
        # No shell, service credentials or inherited request bodies in the child.
        env = {k: os.environ[k] for k in ("PATH", "TESSDATA_PREFIX", "LANG", "LD_LIBRARY_PATH") if k in os.environ}
        if action == "extract":
            env.update(PYTHONPATH="/app", OPENBLAS_NUM_THREADS="1")
        result = subprocess.run(
            [sys.executable, "-B", str(WORKER), str(folder), action, *map(str, pages)],
            env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            pass_fds=(lock.fileno(),), timeout=35,
        )
        if result.returncode:
            raise Refused(422 if action in {"inspect","extract"} else 503)
        return json.loads(result.stdout)
    except (subprocess.TimeoutExpired, ValueError):
        raise Refused(503) from None


def current(db, expected):
    row = db.execute("SELECT * FROM job").fetchone()
    if not row:
        raise Refused(409)
    total = row["total"]
    # Unique page numbers plus count and endpoints prove continuity even
    # when a truncated restore leaves a syntactically valid SQLite file.
    if (not isinstance(total, int) or not 1 <= total <= PAGE_LIMIT
            or not isinstance(row["sha"], str) or not HEX.fullmatch(row["sha"])
            or not isinstance(row["cursor"], int) or row["cursor"] < 0
            or row["stopped"] not in (0, 1) or not isinstance(row["stamp"], str)
            or db.execute("SELECT count(*) FROM pages").fetchone()[0] != total
            or db.execute("SELECT min(page) FROM pages").fetchone()[0] != 1
            or db.execute("SELECT max(page) FROM pages").fetchone()[0] != total):
        raise Refused(410)
    if expected and row["sha"] != expected:
        # Same native metadata but different original. Do not mix editions.
        raise Refused(409)
    return row


def prepare(lock, folder, sha):
    # Only a completely written, hash-checked download may replace a spool.
    incoming = folder / "incoming"
    # Inspect before creating persistent state. Invalid originals cannot
    # leave an empty job that blocks a later status or retry.
    fresh = not (folder / "pages.sqlite").exists()
    if fresh:
        total, outline = run_worker(lock, folder, "inspect")
    with database(folder, create=True) as db:
        saved = db.execute("SELECT * FROM job").fetchone()
        if saved and saved["sha"] != sha:
            raise Refused(409)
        if not saved:
            if not fresh:
                total, outline = run_worker(lock, folder, "inspect")
            if not 1 <= total <= PAGE_LIMIT:
                raise Refused(413)
        spool = folder / "source.pdf"
        if not saved or needs_spool(db, saved):
            incoming.replace(spool)
            with db:
                if not saved:
                    db.execute("INSERT INTO job VALUES(1,?,?,0,0,?,?)",
                               (sha, total, stamp(spool), json.dumps(outline)))
                    db.executemany("INSERT INTO pages(page,state) VALUES(?,'queued')",
                                   ((i,) for i in range(1, total+1)))
                else:
                    db.execute("UPDATE job SET stamp=?", (stamp(spool),))
        job = current(db, sha)
        return {**coverage(db, folder, job), "chapters": chapters(job)}


def prepare_units(lock, folder, sha, ext, unit):
    fresh = not (folder / "pages.sqlite").exists()
    if not fresh:
        with database(folder) as db:
            saved = db.execute("SELECT * FROM job").fetchone()
            if saved:
                current(db, sha)
                if not needs_spool(db, saved):
                    return {**coverage(db, folder, saved), "chapters": chapters(saved)}
    # Budget the uncompressed text and SQLite overhead independently of
    # the archive size. The worker has separate address and CPU limits.
    reserve(folder.parent, 96 * 1024**2)
    incoming = folder / "incoming.units"
    incoming.unlink(missing_ok=True)
    try:
        total, outline = run_worker(lock, folder, "extract", [ext])
        with database(folder, create=True) as db, db:
            old = db.execute("SELECT * FROM job").fetchone()
            if old and (old["sha"] != sha or old["total"] != total or old["outline"] != json.dumps(outline)):
                raise Refused(409)
            spool = folder / "source.units"
            incoming.replace(spool)
            identity = "units:" + unit + ":" + stamp(spool)
            if old:
                db.execute("UPDATE job SET stamp=?", (identity,))
            else:
                db.execute("INSERT INTO job VALUES(1,?,?,0,0,?,?)",
                           (sha, total, identity, json.dumps(outline)))
                db.executemany("INSERT INTO pages(page,state) VALUES(?,'queued')",
                               ((i,) for i in range(1, total+1)))
            job = current(db, sha)
            return {**coverage(db, folder, job), "chapters": chapters(job)}
    finally:
        incoming.unlink(missing_ok=True)


def spool_path(folder, job):
    return folder / ("source.units" if job["stamp"].startswith("units:") else "source.pdf")


def matching_spool(path, job):
    expected = job["stamp"]
    if expected.startswith("units:"):
        expected = expected.split(":", 2)[2]
    return stamp(path) == expected


def needs_spool(db, job):
    return db.execute("SELECT count(*) FROM pages WHERE state='ready'").fetchone()[0] != job["total"]


def chapters(job):
    # A range stops before the next outline entry, even when the response
    # list is bounded. Never infer additional pages for a clipped outline.
    outline = dict(json.loads(job["outline"]))
    numbers = sorted(outline)
    return [{"first": page, "last": numbers[i+1]-1 if i+1 < len(numbers) else job["total"],
             "heading": outline[page]} for i, page in enumerate(numbers[:256])]


def coverage(db, folder, job):
    counts = dict(db.execute("SELECT state,count(*) FROM pages GROUP BY state"))
    if counts.keys() - {"ready", "queued", "needs_ocr", "failed"}:
        raise Refused(410)
    seen = job['total'] - counts.get('queued', 0)
    ready = counts.get("ready", 0)
    total = job["total"]
    if ready == total:
        state = "ready"
    elif job["stopped"]:
        state = "canceled"
    elif ready:
        state = "partial"
    elif seen == total:
        state = "failed"
    else:
        state = "indexing" if seen else "queued"
    gaps = [dict(row) for row in db.execute(
        "SELECT page,state FROM pages WHERE state IN ('needs_ocr','failed') ORDER BY page LIMIT 32")]
    spool = spool_path(folder, job)
    try:
        missing = job["stamp"] != "native" and ready < total and not matching_spool(spool, job)
    except FileNotFoundError:
        missing = ready < total
    return dict(state=state, cursor=job["cursor"], sha256=job["sha"], total=total,
                searchable=ready, pending=total-seen, failed=counts.get("failed", 0),
                needsOcr=counts.get("needs_ocr", 0), issues=gaps,
                nextPage=next_page(db, 1, total),
                needsOriginal=missing)


def next_page(db, first, last):
    row = db.execute("SELECT page FROM pages WHERE state='queued' AND page BETWEEN ? AND ? "
                     "ORDER BY page LIMIT 1", (first, last)).fetchone()
    return row[0] if row else None


def bounds(job, options):
    first, last = options.get("first", 1), options.get("last", job["total"])
    if first < 1 or last < first or last > job["total"]:
        raise Refused(416)
    return first, last


def advance(lock, folder, db, job, action, options, source=None):
    # A retried HTTP delivery with the previous cursor cannot do more work.
    if options["cursor"] != job["cursor"]:
        return
    if action == "cancel":
        with db:
            db.execute("UPDATE job SET stopped=1, cursor=cursor+1 WHERE stopped=0")
        spool_path(folder, job).unlink(missing_ok=True)
        return
    if job["stopped"] and action != "resume":
        raise Refused(409)
    first, last = bounds(job, options)
    retry = action == "retry"
    condition = "state IN ('failed','needs_ocr')" if retry else "state='queued'"
    pages = [row[0] for row in db.execute(
        f"SELECT page FROM pages WHERE {condition} AND page BETWEEN ? AND ? ORDER BY page LIMIT ?",
        (first, last, 1 if retry else SLICE))]
    if pages and source:
        source.require(pages)
        for number in pages:
            reserve(folder.parent, 16 * 1024**2)
            source.commit(db, number)
    elif pages:
        spool = spool_path(folder, job)
        if not spool.exists() or not matching_spool(spool, job):
            raise Refused(409)
        if job["stamp"].startswith("units:"):
            from document_units import from_spool
            from_spool(folder, job, pages, db)
        else:
            reserve(folder.parent, 16 * 1024**2)
            run_worker(lock, folder, "retry" if retry else "index", pages)
    if action == "resume" and job["stopped"]:
        with db:
            db.execute("UPDATE job SET stopped=0, cursor=cursor+1")
    if next_page(db, 1, job["total"]) is None:
        spool_path(folder, job).unlink(missing_ok=True)


def operate(root, folder, action, options, source=None):
    if not (folder / "pages.sqlite").is_file():
        if action == "status":
            return {"state": "unprepared"}
        raise Refused(409)
    with lease(folder), database(folder) as db:
        expected = options.get("sha256")
        if source:
            if expected and expected != source.signature:
                raise Refused(409)
            expected = source.signature
        if action in {"step", "cancel", "resume", "retry"}:
            with writer(root) as lock:
                job = current(db, expected)
                advance(lock, folder, db, job, action, options, source)
        if action in {"semantic-info", "vectors", "semantic"}:
            from document_semantic import semantic
            job = current(db, expected)
            details = semantic(db, job, folder, action, options, source)
            return {**coverage(db, folder, current(db, expected)), **details}
        with db:
            db.execute("BEGIN")
            if action == "status" and not db.execute("SELECT 1 FROM job").fetchone():
                return {"state": "unprepared"}
            job = current(db, expected)
            result = coverage(db, folder, job)
            if action in {"status", "step", "retry", "resume", "cancel"}:
                result["chapters"] = chapters(job)
            if action in {"search", "overview", "page", "verify"}:
                from document_evidence import evidence
                result.update(evidence(db, job, folder.name, action, options))
                if source:
                    for hit in result.get("hits", [result]):
                        hit["location"] = source.confirm(db, hit["page"])
            return result
