"""Run with the native Reading packages and an isolated scratch volume."""
import asyncio
from contextlib import ExitStack, nullcontext
import hashlib
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
import wave

import document_index as index
from document_routes import validate
from document_units import operate_units

from deeptutor.reading.catalog_store import ReadingCatalogStore
from deeptutor.reading.models import Annotation, ReadingPosition
from deeptutor.reading.store import ReadingStore


def check_membership(root):
    store = ReadingStore(root)
    catalog = ReadingCatalogStore(root)
    key, other = "a"*64, "b"*64
    for target in [key, other]:
        material = store.ingest_units(target, filename="Optics", unit="chapter", units=["One", "Two"])
        catalog.register_manifest(material)
    note = store.save_annotation(key, Annotation(annotation_id="c"*32, locator=1, quote="One", note="Notes"))
    mark = store.add_bookmark(key, 2, "Read next")
    place = store.save_position(key, ReadingPosition(locator=2, percentage=.5))

    def originals():
        return {p: p.read_bytes() for mid in (key, other) for p in store._dir(mid).rglob("*") if p.is_file()}

    before = originals()
    a = catalog.create_workspace("Optics", [key, other]).workspace_id
    b = catalog.create_workspace("Optics", [other]).workspace_id
    catalog.add_material(b, key, make_active=True)
    catalog.add_material(b, key)
    assert len(catalog.collections_for_material(key)) == 2
    check_assignment(root, store, catalog, key, other, b)
    remaining = catalog.remove_material(a, key)
    assert [tab.material.material_id for tab in remaining.tabs] == [other]
    assert remaining.active_material_id != key
    assert catalog.collections_for_material(key) == [{"workspace_id": b, "title": "Optics"}]
    assert catalog.delete_workspace(b)
    del catalog, store
    store, catalog = ReadingStore(root), ReadingCatalogStore(root)
    assert not catalog.collections_for_material(key)
    assert catalog.collections_for_material(other) == [{"workspace_id": a, "title": "Optics"}]
    assert store.annotations(key) == [note] and store.bookmarks(key) == [mark] and store.position(key) == place
    assert store.unit_text(key, 2) == "Two" and originals() == before
    print("PASS native collection add, repeat, move, remove, delete, reopen and original state")


def single_writer():
    # Only for a single process owning this test's temporary directory.
    # Linux production workers still require real fcntl locks.
    stack = ExitStack()
    if os.name == "nt":
        stack.enter_context(patch.object(index, "lease", lambda *_: nullcontext()))
        stack.enter_context(patch.object(index, "writer", lambda *_: nullcontext()))
    return stack


def check_assignment(root, store, catalog, key, other, workspace):
    """Exercise native policy and membership with a mutable in-memory grant."""
    from deeptutor.api.routers import reading
    from deeptutor.multi_user import learning_access
    access = [key, other]
    cache = root / "collection-index"
    cache.mkdir()
    manifest = store.manifest(key)
    headers = {"x-document-kind": "reading-material", "x-source-id": "6"*64, "x-version-id": "7"*64}

    def run(action, **options):
        return operate_units(cache, headers, action,
                             dict(id=key, revision=manifest.revision, options=options), validate)

    def denied(action, **options):
        try:
            run(action, **options)
        except index.Refused as err:
            assert err.status == 404
        else:
            raise AssertionError("A withdrawn material was still accessible")

    user = SimpleNamespace(id="fixture", is_admin=False)
    grant = {"learning_policy": {"reading": {"material_ids": access}}}
    with single_writer(), patch.object(learning_access, "get_current_user", return_value=user), patch.object(
            learning_access, "load_grant", return_value=grant), patch.object(reading, "_store", return_value=store):
        collection = next(row for row in catalog.list_workspaces() if row.workspace_id == workspace)
        assert len(reading._workspace_payload(collection)["tabs"]) == 2
        job = run("prepare")
        sha = job["sha256"]
        args = dict(sha256=sha, cursor=job["cursor"])
        read = store.unit_text

        def withdraw(*a, **kw):
            value = read(*a, **kw)
            access.remove(key)
            return value

        with patch.object(store, "unit_text", side_effect=withdraw):
            denied("step", **args)
        payload = reading._workspace_payload(collection)
        assert [tab["material"]["material_id"] for tab in payload["tabs"]] == [other]
        assert payload["active_material_id"] is None
        denied("search", sha256=sha, query="Two")
        access.append(key)
        status = run("status", sha256=sha)
        assert status["searchable"] == 0 and status["cursor"] == job["cursor"]
        assert run("step", **args)["searchable"] == 2
        hit, = run("search", sha256=sha, query="Two")["hits"]
        proof = {k: hit[k] for k in ("citationId", "first", "last", "page", "start", "quote")}
        access.remove(key)
        denied("verify", sha256=sha, **proof)
        access.append(key)
        assert run("verify", sha256=sha, **proof)["text"] == "Two"
    print("PASS assignment withdrawal mid-read, hidden tab, stable cursor, citation refusal and restoration")


def check_deck(root):
    from pptx import Presentation
    from pptx.util import Inches
    from deeptutor.reading.extract import extract_material
    from deeptutor.api.routers import reading
    from document_word import install
    from document_worker import extract_units

    deck = Presentation()
    for title in ("Optics", "", "Third slide"):
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        if title:
            slide.shapes.add_textbox(Inches(1), Inches(1), Inches(3), Inches(1)).text = title
    table = slide.shapes.add_table(1, 2, Inches(1), Inches(2), Inches(4), Inches(1)).table
    table.cell(0, 0).text = "Prism"
    table.cell(0, 1).text = "Glass"
    slide.notes_slide.notes_text_frame.text = "PrivateNotes"
    path = root / "course.pptx"
    deck.save(path)
    data = path.read_bytes()
    old = ReadingStore(root / "legacy-slides")
    with patch.object(reading, "_store", return_value=old), patch(
            "deeptutor.reading.store.extract_material", extract_material):
        earlier = old.ingest(path)
    install()
    assert old.ingest(path) == earlier
    store = ReadingStore(root / "slides")
    saved = store.ingest(path)
    assert saved.unit_count == 3 and saved.unit == "slide", saved
    assert "Prism\tGlass" in store.unit_text(saved.material_id, 3)
    cache = root / "slide-index"
    cache.mkdir()
    with patch.object(reading, "_store", return_value=store), patch.object(reading, "assert_learning_material"):
        def run(action, **options):
            headers = {"x-document-kind":"reading-material","x-source-id":"2"*64,"x-version-id":"3"*64}
            return operate_units(cache, headers, action,
                                 dict(id=saved.material_id,revision=saved.revision,options=options), validate)
        sha = run("prepare")["sha256"]
        result = run("step", sha256=sha, cursor=0)
        assert result["total"] == 3 and result["searchable"] == 2 and result["failed"] == 1
        hits = run("search", sha256=sha, query="Prism")
        assert hits["hits"][0]["page"] == 3 and not hits["coverage"]["complete"]
        assert not run("search", sha256=sha, query="PrivateNotes")["hits"]
        assert not run("search", sha256=sha, query="Prism", last=2)["hits"]
    spool = root / "spool"
    spool.mkdir()
    (spool/"incoming").write_bytes(data)
    extract_units(spool, "pptx")
    from contextlib import closing
    import sqlite3
    with closing(sqlite3.connect(spool/"incoming.units")) as db:
        assert db.execute("SELECT body FROM units WHERE number=3").fetchone()[0] == store.unit_text(saved.material_id, 3)
    assert path.read_bytes() == data
    print("PASS blank slide, original number, table cells, bounded lookup, speaker note exclusion and legacy import")


async def check_recording(root):
    from deeptutor.reading.ingestion import ReadingIngestionService
    from deeptutor.api.routers import reading

    path = root / "lecture.wav"
    with wave.open(str(path), "wb") as audio:
        audio.setparams((1, 2, 8000, 0, "NONE", ""))
        audio.writeframes(bytes(8000*2*96))
    original = path.read_bytes()
    store = ReadingStore(root / "reading")
    catalog = ReadingCatalogStore(root / "reading")
    cache = root / "index"
    cache.mkdir()
    cues = [SimpleNamespace(timed=True, start_seconds=t, end_seconds=t+3, text=text)
            for t, text in [(0, "First topic"), (73, "Refraction in water")]]

    async def transcribe(data, **options):
        assert data and options["content_type"] == "audio/mpeg"
        return cues

    service = ReadingIngestionService(store, catalog, transcriber=transcribe)
    record = await service.queue_media(path)
    key = record.material_id
    def operate(action, **options):
        manifest = store.manifest(key)
        headers = {"x-document-kind": "reading-material", "x-source-id": hashlib.sha256(key.encode()).hexdigest(),
                   "x-version-id": hashlib.sha256(str(manifest.revision).encode()).hexdigest()}
        return operate_units(cache, headers, action, dict(id=key, revision=manifest.revision, options=options), validate)
    def unavailable():
        try:
            operate("prepare")
        except index.Refused as error:
            assert error.status == 409
        else:
            raise AssertionError("A placeholder must never be cited")

    with patch.object(reading, "_store", return_value=store), patch.object(reading, "assert_learning_material"):
        unavailable()
        await service.process_media(key)
        assert store.manifest(key).extractor == "configured-stt", store.manifest(key).extractor
        job = operate("prepare")
        args = dict(sha256=job["sha256"])
        assert operate("step", **args, cursor=0)["searchable"] == 2
        hit, = operate("search", **args, query="Refraction")["hits"]
        assert hit["location"]["label"] == "1:13"
        assert not operate("search", **args, query="Refraction", last=1)["hits"]
        proof = {k: hit[k] for k in ("citationId","first","last","page","start","quote")}
        assert operate("verify", **args, **proof)["text"] == "Refraction in water"
        assert store.raw_path(key).read_bytes() == path.read_bytes() == original
        cues.clear()
        await service.process_media(key)
        assert store.manifest(key).extractor == "media-no-speech"
        unavailable()
        assert store.raw_path(key).read_bytes() == original
    print("PASS local audio, timed transcript, scoped citation, pending and silent recording exclusion")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as scratch:
        check_membership(Path(scratch))
        with single_writer():
            asyncio.run(check_recording(Path(scratch)))
            check_deck(Path(scratch))
