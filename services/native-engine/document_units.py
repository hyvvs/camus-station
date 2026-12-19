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
from document_worker import heading_paths, passages


@dataclass
class Source:
    unit: str
    total: int
    signature: str
    outline: list
    read: Callable
    locate: Callable
    check_revision: Callable | None = None

    def recheck(self):
        if self.check_revision is not None:
            self.check_revision()

    def require(self, numbers):
        pass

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
        # A source may be replaced during a slice. Leave this unit queued
        # on edition conflict, including when a missing unit looked failed.
        self.recheck()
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
        self.recheck()
        return self.locate(number)


def native_notebook(key, revision):
    from deeptutor.services.notebook import notebook_manager
    from deeptutor.services.notebook.service import NotebookCorruptedError
    from deeptutor.services.llm import clean_thinking_tags

    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", key):
        raise index.Refused(404)
    try:
        # The normal convenience getter can persist a summary cleanup.
        notebook = notebook_manager._load_notebook(key, read_only=True)
    except NotebookCorruptedError:
        raise index.Refused(409) from None
    if not notebook or notebook.get("id") != key:
        raise index.Refused(404)
    rows = notebook.get("records")
    if (not isinstance(rows, list) or not 1 <= len(rows) <= index.PAGE_LIMIT or
            digest([key, notebook.get("updated_at"), len(rows)]) != revision):
        raise index.Refused(409)
    notes = []
    seen = set()
    for row in rows:
        record = row.get("id") if isinstance(row, dict) else None
        if not isinstance(record, str) or not record or record in seen:
            raise index.Refused(409)
        seen.add(record)
        # Preserve what's saved as the note, excluding generated summaries,
        # request metadata, hidden thinking and unrelated conversation history.
        title = str(row.get("title") or "")[:400]
        body = row.get("output")
        body = clean_thinking_tags(body) if isinstance(body, str) else ""
        notes.append((record, title, body, row.get("type")))

    def locate(number):
        record, title, _, kind = notes[number-1]
        return dict(recordId=record, heading=title, label=str(number), recordType=kind)

    return Source("note", len(notes), digest(["notebook", key, revision, notes]),
                  [(n, row[1]) for n, row in enumerate(notes, 1)],
                  lambda n: notes[n-1][2], locate)


class RequestUnits(Exception):
    """Tell the trusted gateway which scene numbers are needed for this slice."""


class Lesson(Source):
    def __init__(self, value, action):
        self.ids = value["ids"]
        self.action = action
        self.scenes = {s["id"]:s for s in value.get("scenes", [])}
        super().__init__("scene", len(self.ids), value["revision"], [], self.body, self.address)

    def require(self, numbers):
        if any(self.ids[n-1] not in self.scenes for n in numbers):
            raise RequestUnits(numbers)

    def address(self, number):
        sid = self.ids[number-1]
        return dict(sceneId=sid, heading=self.scenes.get(sid, {}).get("heading", ""), label=str(number))

    def body(self, number):
        return self.scenes[self.ids[number-1]]["body"]

    def confirm(self, db, number):
        # The manifest covers every ordered scene revision. For exact
        # quotations and embedding, also re-read the projected original.
        if self.action in {"search", "overview", "semantic"}:
            return dict(sceneId=self.ids[number-1])
        self.require([number])
        return super().confirm(db, number)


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
            if kind == "code":
                # The native conversational preview clips code to 1,200
                # characters. Keep the full literal example for exact lookup.
                body = _payload_for_type(kind, {**block.payload, "code": ""})
                code = block.payload.get("code")
                if isinstance(code, str) and code.strip():
                    body = "\n".join(filter(None, (body, code)))
            else:
                body = _payload_for_type(kind, block.payload)
            if body:
                pieces.append("\n".join(filter(None, (block.title, body))))
        return "\n\n".join(pieces)

    def recheck():
        latest = engine.load_book(key)
        if (not latest or latest.id != key or latest.revision != revision or
                set(latest.stale_page_ids) != stale):
            raise index.Refused(409)

    return Source("book-page", len(ordered), signature, outline, read, locate, recheck)


def cue_range(value):
    """Parse native media fragments only. Never return a supplied URL."""
    if not isinstance(value, str) or len(value) > 80:
        return None
    clock = r"(?:(?:\d{1,5}:)?[0-5]?\d:[0-5]\d|\d{1,9})(?:\.\d{1,6})?"
    found = re.fullmatch(rf"#?t=(?:npt:)?({clock})(?:,({clock}))?", value, re.ASCII)
    if not found:
        return None

    def seconds(stamp):
        parts = stamp.split(":")
        return sum(int(p)*60**n for n, p in enumerate(reversed(parts[:-1]), 1)) + float(parts[-1])

    start = seconds(found[1])
    end = seconds(found[2]) if found[2] is not None else None
    if end is not None and end <= start:
        return None
    return start, end


def cue_start(value):
    interval = cue_range(value)
    return interval[0] if interval else None


CUES = {"configured-stt": "transcript", "youtube-captions": "captions",
        "bilibili-subtitles": "subtitles", "bilibili-chapters-only": "marker"}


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
    # Native placeholders remain playable in Reading but cannot serve
    # as transcript evidence, including via an older saved selection.
    if manifest.extractor in {"media-pending", "media-no-speech", "youtube-no-captions", "bilibili-no-subtitles"}:
        raise index.Refused(409)
    total = manifest.unit_count
    if not 0 < total <= index.PAGE_LIMIT:
        raise index.Refused(409)
    # store.outline() may upgrade an older EPUB in place. Read existing
    # native headings only, without invoking that migration or a full scan.
    saved = _read_json(store._dir(key) / OUTLINE_NAME)
    heads = heading_paths(saved if isinstance(saved, list) else [], total)
    refs = {r.locator:r for r in store.unit_references(key)} if manifest.unit == "chapter" else {}
    if manifest.unit == "segment":
        # Ambiguous references must not choose an arbitrary playback time.
        refs = {}
        for ref in store.unit_references(key):
            refs[ref.locator] = None if ref.locator in refs else ref
    positions = sorted(heads)
    outline = [(n, heads[n]) for n in positions]
    signature = digest(["reading", key, revision, manifest.source_hash, manifest.unit, total, manifest.extractor])

    def locate(number):
        ref = refs.get(number)
        i = bisect_right(positions, number)-1
        heading = heads[positions[i]] if i >= 0 else ""
        label = str(number)
        if ref:
            if ref.title and ref.title not in heading:
                heading = " / ".join(filter(None, (heading, ref.title)))[-400:]
        location = dict(locator=number, label=label, heading=heading)
        if manifest.unit == "segment":
            location["cue"] = CUES.get(manifest.extractor, "segment")
            interval = cue_range(ref.source_href) if ref else None
            if interval:
                start, end = interval
                if end is not None:
                    location["endSeconds"] = end
                seconds = int(start)
                location.update(startSeconds=start, label=f"{seconds//60}:{seconds%60:02d}")
        return location

    def read(number):
        assert_learning_material(key)
        try:
            return store.unit_text(key, number)
        except ReadingError:
            raise index.Refused(409) from None

    def recheck():
        # Assignment is independent of the edition. Check it again before
        # committing a passage, dispatching embeddings or returning evidence.
        assert_learning_material(key)
        # A refreshed web snapshot can keep both its ID and source hash.
        if store.manifest(key) != manifest:
            raise index.Refused(409)

    return Source(manifest.unit, total, signature, outline, read, locate, recheck)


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
            row = spool.execute("SELECT body FROM units WHERE number=?", (number,)).fetchone()
            if not row or not isinstance(row[0], str):
                raise index.Refused(410)
            return row[0]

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


def parser_for(kind):
    if kind not in {"book", "reading-material", "notebook", "stage"}:
        raise index.Refused(400)
    return f"native-{kind}-" + {"book":"3", "reading-material":"3", "stage":"2", "notebook":"1"}[kind]


def operate_units(root, headers, action, value, validate):
    from deeptutor.reading.models import ReadingError
    from fastapi import HTTPException
    kind = headers["x-document-kind"]
    parser = parser_for(kind)
    try:
        loaders = {"notebook": native_notebook, "book": native_book, "reading-material": native_reading}
        source = Lesson(value, action) if kind == "stage" else loaders[kind](value["id"], value["revision"])
        folder = index.location(root, headers["x-source-id"], headers["x-version-id"], parser)
        options = value["options"]
        if action == "prepare":
            if options:
                raise index.Refused(400)
            prepare(root, folder, source)
            action = "status"
        validate(action, options)
        result = index.operate(root, folder, action, options, source)
        source.recheck()
        return {**result, "parser": parser, "unit": source.unit, "bindingKind": "manifest"}
    except RequestUnits as needed:
        return {"requestUnits": needed.args[0]}
    except (HTTPException, ReadingError, PermissionError, FileNotFoundError):
        raise index.Refused(404) from None
