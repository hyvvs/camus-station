"""Source-native locators for the private Knowledge page cache.

Use the same workspace-bound stores and grants as the native routers. Never
open a book via its generation-aware UI endpoint or write reader progress.
"""
from bisect import bisect_right
from dataclasses import dataclass
import hashlib
import json
import re
from typing import Callable

from document_evidence import digest, UNIT_STRIDE
import document_index as index
from document_worker import passages


@dataclass
class Source:
    unit: str
    total: int
    signature: str
    outline: list
    read: Callable
    locate: Callable

    def load(self, number):
        text = self.read(number)
        if not text.strip() or "\x00" in text or len(text.encode()) > 2 * 1024**2:
            raise index.Refused(409)
        return text

    def commit(self, db, number):
        address = self.locate(number)
        try:
            text = self.load(number)
            state = "ready"
        except index.Refused as error:
            if error.status != 409:
                raise
            text, state = "", "failed"
        with db:
            db.execute("UPDATE pages SET label=?,heading=?,method=?,state=?,fingerprint=? WHERE page=?",
                       (address["label"], address["heading"], self.unit, state,
                        hashlib.sha256(text.encode()).hexdigest(), number))
            db.executemany("INSERT INTO passages(rowid,body,page,offset) VALUES(?,?,?,?)",
                           ((number * UNIT_STRIDE + n, piece, number, offset)
                            for n, (piece, offset) in enumerate(passages(text))))
            db.execute("UPDATE job SET cursor=cursor+1")

    def confirm(self, db, number):
        row = db.execute("SELECT fingerprint FROM pages WHERE page=? AND state='ready'", (number,)).fetchone()
        if not row or hashlib.sha256(self.load(number).encode()).hexdigest() != row[0]:
            raise index.Refused(409)
        return self.locate(number)


def native_book(key, revision):
    from deeptutor.api.routers.book import _resolve_book_or_404
    from deeptutor.book.context import _payload_for_type

    engine = _resolve_book_or_404(key).engine
    book = engine.load_book(key)
    spine = engine.load_spine(key)
    if not book or book.id != key or book.revision != revision or not spine or spine.book_id != key:
        raise index.Refused(409)
    outline, ordered, seen = [], [], set()
    for chapter in spine.chapters:
        if chapter.page_ids:
            outline.append((len(ordered)+1, chapter.title[:400]))
        for page_id in chapter.page_ids:
            if not page_id or page_id in seen:
                raise index.Refused(409)
            seen.add(page_id)
            ordered.append((page_id, chapter.id, chapter.title[:400]))
    stale = set(book.stale_page_ids)
    signature = digest(["book", key, revision, spine.version, ordered, sorted(stale)])

    def locate(number):
        page, chapter, heading = ordered[number-1]
        return dict(pageId=page, chapterId=chapter, heading=heading, label=str(number))

    def read(number):
        page_id, chapter_id, _ = ordered[number-1]
        if page_id in stale:
            raise index.Refused(409)
        page = engine.load_page(key, page_id)
        if (not page or page.id != page_id or page.book_id != key or
                (page.chapter_id and page.chapter_id != chapter_id) or page.status.value != "ready"):
            raise index.Refused(409)
        # Reuse the native content projection, excluding private notes,
        # assessment solutions, generator prompts and executable payloads.
        pieces = []
        for block in page.blocks:
            kind = block.type.value
            if block.status.value != "ready" or kind not in {
                "text", "callout", "section", "code", "timeline", "figure", "animation", "interactive",
            }:
                continue
            body = _payload_for_type(kind, block.payload)
            if body:
                pieces.append(body)
        return "\n\n".join(pieces)

    return Source("book-page", len(ordered), signature, outline, read, locate)


def native_reading(key, revision):
    from deeptutor.api.routers.reading import _store, assert_learning_material
    from deeptutor.reading.models import ReadingError
    from deeptutor.reading.store import OUTLINE_NAME, _read_json

    assert_learning_material(key)
    store = _store()
    try:
        manifest = store.manifest(key)
    except ReadingError:
        raise index.Refused(404) from None
    if manifest.material_id != key or manifest.revision != revision or manifest.render_mode == "pdf":
        raise index.Refused(409)
    total = manifest.unit_count
    if not 0 < total <= index.PAGE_LIMIT:
        raise index.Refused(409)
    # store.outline() may upgrade an older EPUB in place. Read existing
    # native headings only, without invoking that migration or a full scan.
    saved = _read_json(store._dir(key) / OUTLINE_NAME)
    heads = {}
    for entry in saved if isinstance(saved, list) else []:
        if isinstance(entry, dict) and type(entry.get("locator")) is int and 1 <= entry["locator"] <= total:
            heads.setdefault(entry["locator"], str(entry.get("title") or "")[:400])
    refs = {r.locator:r for r in store.unit_references(key)} if manifest.unit in ("segment","chapter") else {}
    positions = sorted(heads)
    outline = [(n, heads[n]) for n in positions]
    signature = digest(["reading", key, revision, manifest.source_hash, manifest.unit, total, manifest.extractor])

    def locate(number):
        ref = refs.get(number)
        i = bisect_right(positions, number)-1
        heading = heads[positions[i]] if i >= 0 else ""
        label = str(number)
        if ref:
            heading = (ref.title or heading)[:400]
            stamp = re.search(r"(?:#|^)t=([0-9]+(?:\.[0-9]+)?)", ref.source_href or "")
            if stamp and manifest.unit == "segment":
                seconds = int(float(stamp[1]))
                label = f"{seconds//60}:{seconds%60:02d}"
        return dict(locator=number, label=label, heading=heading)

    def read(number):
        try:
            return store.unit_text(key, number)
        except ReadingError:
            raise index.Refused(409) from None

    return Source(manifest.unit, total, signature, outline, read, locate)


def from_spool(folder, job, pages, db):
    from contextlib import closing
    import sqlite3
    outline = dict(json.loads(job["outline"]))
    starts = sorted(outline)

    def locate(number):
        i = bisect_right(starts, number)-1
        return dict(label=str(number), heading=outline[starts[i]] if i >= 0 else "")

    path = folder / "source.units"
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as spool:
        def read(number):
            return spool.execute("SELECT body FROM units WHERE number=?", (number,)).fetchone()[0]

        source = Source(job["stamp"].split(":")[1], job["total"], job["sha"], [], read, locate)
        for number in pages:
            index.reserve(folder.parent, 16 * 1024**2)
            source.commit(db, number)


def prepare(root, folder, source):
    if not 1 <= source.total <= index.PAGE_LIMIT:
        raise index.Refused(409)
    with index.writer(root):
        index.reserve(root, 16*1024**2)
        folder.mkdir(mode=0o700, exist_ok=True)
        with index.database(folder, create=True) as db, db:
            if not db.execute("SELECT 1 FROM job").fetchone():
                db.execute("INSERT INTO job VALUES(1,?,?,0,0,?,?)",
                           (source.signature, source.total, "native", json.dumps(source.outline[:4096])))
                db.executemany("INSERT INTO pages(page,state) VALUES(?,'queued')",
                               ((i,) for i in range(1,source.total+1)))
            index.current(db, source.signature)


def operate_units(root, headers, action, value, validate):
    from deeptutor.reading.models import ReadingError
    from fastapi import HTTPException
    kind = headers["x-document-kind"]
    if kind not in {"book", "reading-material"}:
        raise index.Refused(400)
    try:
        load = native_book if kind == "book" else native_reading
        source = load(value["id"], value["revision"])
        parser = f"native-{kind}-2"
        folder = index.location(root, headers["x-source-id"], headers["x-version-id"], parser)
        options = value["options"]
        if action == "prepare":
            if options:
                raise index.Refused(400)
            prepare(root, folder, source)
            action = "status"
        validate(action, options)
        result = index.operate(root, folder, action, options, source)
        return {**result, "parser": parser, "unit": source.unit, "bindingKind": "manifest"}
    except (HTTPException, ReadingError, PermissionError, FileNotFoundError):
        raise index.Refused(404) from None
