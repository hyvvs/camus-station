"""Run in the offline native candidate only. No account or remote provider."""
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import hashlib
import zipfile

import document_units as units
import document_index as index
from document_routes import validate
from deeptutor.reading.store import ReadingStore
from deeptutor.reading.models import UnitReference
from deeptutor.book.models import Book, BookStatus, Page, PageStatus, Block, BlockType, BlockStatus, Spine, Chapter

root = Path("/tmp/synthetic-knowledge")
root.mkdir()
index.RESERVE = 1024**2
store = ReadingStore(Path("/tmp/synthetic-reader"))


def refused(status, call):
    try:
        call()
    except index.Refused as error:
        assert error.status == status, error.status
    else:
        raise AssertionError("Expected refusal")


def session(key, revision, kind="reading-material"):
    headers = {"x-document-kind": kind, "x-source-id": hashlib.sha256(key.encode()).hexdigest(),
               "x-version-id": hashlib.sha256(str(revision).encode()).hexdigest()}

    def run(action, **options):
        return units.operate_units(root, headers, action, dict(id=key, revision=revision, options=options), validate)
    return run


def check(run, query, expected, page=1):
    job = run("prepare")
    sha = job["sha256"]
    assert run("prepare") == job
    while job["pending"]:
        job = run("step", sha256=sha, cursor=job["cursor"])
    hits = run("search", sha256=sha, query=query)["hits"]
    hit = next(h for h in hits if h["page"] == page)
    assert hit["location"][expected]
    proof = dict(sha256=sha, page=page, start=hit["start"], quote=hit["quote"], citationId=hit["citationId"])
    assert run("verify", **proof)["citation"]["quote"] == hit["quote"]
    refused(409, lambda: run("verify", **{**proof, "quote": "changed"}))
    assert run("prepare")["cursor"] == job["cursor"]
    return sha, proof


def book_test():
    book = Book(id="bk_"+"1"*32, title="Physics", status=BookStatus.READY)
    spine = Spine(book_id=book.id, chapters=[])
    pages = {}
    for n in (3, 1, 2):
        chapter = Chapter(title=f"Part {n}", order=n, page_ids=["pg_"+str(n)*32])
        spine.chapters.append(chapter)
        page = Page(id=chapter.page_ids[0], book_id=book.id, chapter_id=chapter.id, title="Test",
                    status=PageStatus.READY, order=n)
        page.blocks = [Block(type=BlockType.TEXT, status=BlockStatus.READY, payload={"body": f"Mass example{n}" + (" See Part 2." if n == 3 else "")}),
                       Block(type=BlockType.TEXT, status=BlockStatus.HIDDEN, payload={"body":"private"})]
        page.blocks.append(Block(type=BlockType.CODE, status=BlockStatus.READY,
                                 payload={"code":"print(0)\n"*300 + "finalsymbol" + "\n" + "x "*665 + "prism\nrefraction " + "y "*280}))
        pages[page.id] = page
    missing = pages.pop(page.id)
    engine = SimpleNamespace(load_page=lambda key, pid: pages.get(pid), load_book=lambda key: book,
                             load_spine=lambda key: spine)
    with patch("deeptutor.api.routers.book._resolve_book_or_404", return_value=SimpleNamespace(engine=engine)):
        run = session(book.id, book.revision, "book")
        sha, proof = check(run, "example3", "pageId")
        assert run("search", sha256=sha, query="finalsymbol")["hits"]
        crossing = run("search", sha256=sha, query='"prism refraction"')["hits"][0]
        assert "prism\nrefraction" in crossing["quote"]
        args = {k:crossing[k] for k in ("citationId","page","start","quote","first","last")}
        assert run("verify", sha256=sha, **args)["citation"]["quote"] == crossing["quote"]
        assert run("status")["failed"] == 1
        assert run("search", sha256=sha, query="private")["hits"] == []
        assert not run("page",sha256=sha,page=1)["mentions"]
        assert not run("search",sha256=sha,query="Part 2")["contents"]
        pages[page.id] = missing
        assert run("retry", sha256=sha, cursor=run("status")["cursor"])["searchable"] == 3
        target = dict(page=3, label="Part 2", kind="heading")
        assert run("page",sha256=sha,page=1)["mentions"] == [target]
        assert run("search",sha256=sha,query="Part 2")["contents"] == [target]
        reopened = run("page",sha256=sha,page=target["page"])
        assert reopened["location"]["pageId"] == missing.id and "example2" in reopened["text"]
        pages[spine.chapters[0].page_ids[0]].blocks[0].payload["body"] = "Different edition"
        refused(409, lambda: run("verify", **proof))
        book.revision += 1
        refused(409, lambda: run("status"))


def reader_test():
    with patch("deeptutor.api.routers.reading._store", return_value=store), patch(
            "deeptutor.api.routers.reading.assert_learning_material") as grant:
        for path in sorted(Path("/tmp/samples").iterdir()):
            m = store.ingest(path)
            run = session(m.material_id, m.revision)
            check(run, "diffusion", "locator")
            print(path.suffix, m.unit, m.unit_count, flush=True)
        m = store.ingest_units("3"*64, filename="Interview", unit="segment", units=["One", "Two"],
                               unit_refs=[UnitReference(locator=2, source_href="#t=71.5")])
        run = session(m.material_id, m.revision)
        sha, _ = check(run, "Two", "locator", 2)
        assert run("page", sha256=sha, page=2)["location"]["label"] == "1:11"
        assert run("page", sha256=sha, page=2)["location"]["startSeconds"] == 71.5
        for stamp in ("#t=71.5oops", "#t=-1", "#t=1:60", "#t=30,29", "#t="+"9"*400, "https://x/#t=2"):
            assert units.cue_start(stamp) is None
        assert units.cue_start("#t=0") == 0
        for n, (extractor, cue) in enumerate(units.CUES.items(), 1):
            m = store.ingest_units(str(n+10)*32, filename=extractor, unit="segment",
                units=["Before", "Prism caption", "After"], extractor=extractor, render_mode="video",
                raw_data=b"recording" if extractor=="configured-stt" else None,
                unit_refs=[UnitReference(locator=2, source_href="#t=npt:01:02:03.125,3725")])
            run = session(m.material_id, m.revision)
            sha, proof = check(run, "Prism", "locator", 2)
            loc = run("verify", **proof)["location"]
            assert loc == dict(locator=2, label="62:03", heading="Prism caption", cue=cue, startSeconds=3723.125, endSeconds=3725),loc
            from deeptutor.reading.export import export_material
            from deeptutor.reading.models import Annotation
            from study_trace import locator
            note = locator(dict(item=dict(name="Interview"),page=dict(page=2,location=loc),
                                edition=sha,start=proof["start"]),"a"*24)
            store.save_annotation(m.material_id, Annotation(annotation_id="a"*32,locator=2,kind="citation",
                                  quote=proof["quote"],note=note))
            saved = export_material(store,m.material_id,fmt="markdown").data.decode()
            assert "## Segment 2" in saved and note in saved and "3723.125 seconds" in saved, saved
            assert "1:02:03.125 to 1:02:05" in saved, saved
            assert run("verify", **proof)["location"] == loc
            assert run("page",sha256=sha,page=2,first=2,last=2)["adjacent"] == []
            assert "startSeconds" not in run("page",sha256=sha,page=3)["location"]
        for n, extractor in enumerate(("youtube-no-captions","bilibili-no-subtitles","media-no-speech","media-pending")):
            m = store.ingest_units(str(n+21)*32, filename=extractor, unit="segment", units=["Placeholder"],
                                   render_mode="video", extractor=extractor,
                                   raw_data=b"recording" if extractor.startswith("media-") else None)
            refused(409, lambda: session(m.material_id, m.revision)("prepare"))
        print("Verified captions, subtitles, markers, timed speech, missing and malformed cues passed")
        # Words separated only by script, vowel marks, bidirectional runs
        # and a search term crossing a storage chunk boundary.
        for n, (phrase, query, expected) in enumerate((
            ("試料を保存。屈折率を測定した。", "屈折率", "屈折率を測定した。"),
            ("يركز الضَّوْء على السطح", "الضوء", "الضَّوْء"),
            ("העדשה שוברת אור 2024", "שוברת אור", "שוברת אור"),
            ("दूरबीन और प्रकाश की गति।", "प्रकाश", "प्रकाश"),
            ("กฎการหักเหของแสง", "หักเห", "หักเห"),
            ("質"*1398+"光学実験結果。", "光学実験", "光学実験"),
        )):
            m = store.ingest_units(str(n+61)*32,filename="Text",unit="section",
                                   units=["Prelude", phrase,"Postscript"],extractor="text")
            run = session(m.material_id, m.revision)
            sha, proof = check(run, '"'+query+'"', "locator", 2)
            assert expected in proof["quote"], proof
            assert not run("search",sha256=sha,query=query,first=1,last=1)["hits"]
            hits = run("overview",sha256=sha,query=query,first=2,last=2)["hits"]
            assert hits and expected in hits[0]["quote"], (query,hits)
            assert run("page",sha256=sha,page=2)["text"]==phrase
        print("Multilingual literal and section search, range isolation and exact original offsets passed")
        # A long single chapter can hold dissent many passage boundaries away.
        opening, closing = "The radius measures 51 km.", "The radius measures 63 km."
        chapter = opening + " " + ("Telescope observations. " * 4000) + closing
        m = store.ingest_units("8a"*32, filename="Measurement", unit="chapter", units=[chapter])
        run = session(m.material_id, m.revision)
        sha, _ = check(run,"radius","locator")
        hits = run("overview",sha256=sha,query="Summarize the radius")["hits"]
        assert [h["quote"] for h in hits] == [opening,closing], [h["quote"] for h in hits]
        assert hits[1]["section"]["review"] and hits[1]["start"]==chapter.index(closing)
        print("Single chapter with distant unmarked measurement change passed")
        # Force a known split and demonstrate that only a single unit
        # can supply both sides of the quotation. Include a Unicode prefix.
        from document_worker import passages
        body = "🌈 " + "x "*665 + "prism\nrefraction " + "y "*280
        unit_chunks = list(passages(body))
        assert unit_chunks[0][0].endswith("prism\n") and unit_chunks[1][0].startswith("refraction")
        m = store.ingest_units("9"*64, filename="Optics", unit="chapter", units=[
            body, "A prism", "refraction occurs"])
        run = session(m.material_id, m.revision)
        sha, proof = check(run, '"prism refraction"', "locator")
        assert proof["start"] > 0 and "prism\nrefraction" in proof["quote"]
        assert not run("search", sha256=sha, first=2, query='"prism refraction"')["hits"]
        # A long EPUB chapter overlaps the next unit with a PDF-sized stride.
        m = store.ingest_units("8"*64, filename="Long chapter", unit="chapter", units=[
            "seed " * 92000 + "endofchapter", "nextchapter"])
        run = session(m.material_id, m.revision)
        sha, proof = check(run, "endofchapter", "locator")
        assert proof["start"] > 400000
        assert not run("search", sha256=sha, first=2, query="endofchapter")["hits"]
        assert run("page", sha256=sha, first=2, page=2)["adjacent"] == []
        assert run("page", sha256=sha, page=2)["text"] == "nextchapter"
        grant.side_effect = PermissionError()
        refused(404, lambda: run("status"))


def annotated_publication():
    """Pass an explicit learner copy through the native PDF and notes exporters."""
    import pymupdf
    from deeptutor.reading.models import Annotation
    from deeptutor.reading.export import export_material
    from study_trace import locator
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((50,64),"Field measurements")
        page = pdf.new_page()
        page.insert_text((55,75),"Corrected result on the second page.")
        page.set_rotation(90)
        raw = pdf.tobytes()
    sha = hashlib.sha256(raw).hexdigest()
    material = store.ingest_units(sha,filename="Measurements.pdf",unit="page",
        units=["Field measurements","Corrected result on the second page."],
        mime="application/pdf", render_mode="pdf", raw_data=raw)
    assert export_material(store,sha).data == raw
    note = locator(dict(item=dict(name="Measurements"),page=dict(page=2),
                        edition=sha,start=0),"b"*24)
    mark = store.save_annotation(sha,Annotation(annotation_id="7"*32,kind="note",locator=2,
                                 quote="Corrected result",note=note,material_revision=material.revision))
    with pymupdf.open(stream=export_material(store,sha).data,filetype="pdf") as restored:
        assert restored.page_count == 2 and restored[1].rotation == 90
        assert not list(restored[0].annots())
        second = restored[1]
        assert [a.info["content"] for a in second.annots()] == [note]
        assert "Corrected result" in second.get_text()
    assert note in export_material(store,sha,fmt="markdown").data.decode()
    assert store.raw_path(sha).read_bytes() == raw and store.annotations(sha) == [mark]
    print("Explicit citation note on rotated PDF and Markdown preserved original bytes")


def edition_test():
    from deeptutor.reading.models import Annotation, ReadingPosition
    key = "c"*64
    def edition(name):
        return store.ingest_units(key, filename="Optics", unit="chapter", units=[name, "Kept quote"])

    def snapshot():
        return {p: p.read_bytes() for p in store._dir(key).rglob("*") if p.is_file()}

    first = edition("Earlier edition")
    mark = store.save_annotation(key, Annotation(annotation_id="a"*32, locator=2, note="private", quote="Kept quote"))
    place = store.save_position(key, ReadingPosition(locator=2, percentage=.5))
    bookmark = store.add_bookmark(key, 2, "Read again")
    with patch("deeptutor.api.routers.reading._store", return_value=store) as opened, patch(
            "deeptutor.api.routers.reading.assert_learning_material"):
        old = session(key, first.revision)
        before = snapshot()
        sha, proof = check(old, "Kept", "locator", 2)
        assert before == snapshot()
        second = edition("Later edition")
        assert second.revision == first.revision + 1 and second.source_hash == first.source_hash
        before = snapshot()
        reopened = ReadingStore(Path("/tmp/synthetic-reader"))
        opened.return_value = reopened
        refused(409, lambda: old("verify", **proof))
        refused(409, lambda: old("step", sha256=sha, cursor=0))
        refused(409, lambda: old("status"))
        new = session(key, second.revision)
        new_sha, new_proof = check(new, "Kept", "locator", 2)
        assert new_sha != sha and new_proof["citationId"] != proof["citationId"]
        refused(409, lambda: new("verify", **{**proof, "sha256": new_sha}))
        assert new("search", sha256=new_sha, query="Later")["hits"]
        for query in ("private", "Earlier"):
            assert not new("search", sha256=new_sha, query=query)["hits"]
        assert reopened.revision_unit_text(key, first.revision, 1) == "Earlier edition"
        note, = reopened.annotations(key)
        assert (note.annotation_id, note.note, note.quote) == (mark.annotation_id, mark.note, mark.quote)
        assert reopened.position(key) == place and reopened.bookmarks(key) == [bookmark]
        assert before == snapshot()

        # Refresh after a page is read, before its checkpoint commits.
        third = edition("Third edition")
        run = session(key, third.revision)
        started = run("prepare")
        read = reopened.unit_text
        def replace(*args):
            value = read(*args)
            edition("Fourth edition")
            return value
        with patch.object(reopened, "unit_text", side_effect=replace):
            refused(409, lambda: run("step", sha256=started["sha256"], cursor=0))
        folder = index.location(root, hashlib.sha256(key.encode()).hexdigest(),
                                hashlib.sha256(str(third.revision).encode()).hexdigest(), started["parser"])
        assert index.operate(root, folder, "status", {})["cursor"] == 0
        check(session(key, third.revision+1), "Fourth", "locator")
    print("Same-ID editions, unchanged passages, saved learner state and mid-read replacement passed", flush=True)


def notes_and_lessons():
    from deeptutor.services.notebook import NotebookManager
    from document_evidence import digest

    manager = NotebookManager(base_dir="/tmp/notebooks")
    with patch("deeptutor.services.notebook.service.get_notebook_manager", return_value=manager):
        notebook = manager.create_notebook(name="Lab notes")
        key = notebook["id"]
        record = manager.add_record([key], "chat", "Trial", "private", "Refraction through glass",
                                    summary="private", metadata={"secret":"private"})["record"]
        path = manager._get_notebook_file(key)
        original = path.read_bytes()
        meta = manager.list_notebooks()[0]
        run = session(key, digest([key,meta["updated_at"],1]), "notebook")
        sha, proof = check(run, "refraction", "recordId")
        assert run("verify", **proof)["location"]["recordId"] == record["id"]
        assert not run("search", sha256=sha, query="private")["hits"]
        assert original == path.read_bytes()
        manager.add_record([key], "reading", "Second", "new", "Second note")
        refused(409, lambda: run("verify", **proof))

    headers = {"x-document-kind":"stage", "x-source-id":"e"*64, "x-version-id":"8"*64}
    ids = ["opening","experiment","conclusion"]
    def lesson(action, scenes=None, **options):
        return units.operate_units(root, headers, action, dict(id="lab", revision="f"*64,
                                   ids=ids, scenes=scenes or [], options=options), validate)
    sha = lesson("prepare")["sha256"]
    args = dict(sha256=sha, first=2, last=2)
    assert lesson("step",cursor=0, **args) == {"requestUnits":[2]}
    scene = dict(id=ids[1], heading="Example", body="The rainbow experiment")
    assert lesson("step",[scene],cursor=0, **args)["searchable"] == 1
    summary, = lesson("overview",query="Summarize the rainbow", **args)["hits"]
    assert summary["location"]==dict(sceneId=ids[1]) and summary["quote"]==scene["body"]
    hit = lesson("search",query="rainbow", **args)["hits"][0]
    assert hit["citationId"] == summary["citationId"]
    assert hit["location"]["sceneId"] == ids[1] and hit["heading"] == "Example"
    args.update({k:hit[k] for k in ["page","start","quote","citationId"]})
    assert lesson("verify", **args) == {"requestUnits":[2]}
    assert lesson("verify",[scene], **args)["text"] == scene["body"]
    refused(409,lambda: lesson("verify",[{**scene,"body":"edited"}], **args))
    print("Read-only notes, edit invalidation, scoped lesson slices and scene recheck passed",flush=True)


def word_structure():
    from docx import Document
    from docx.oxml import parse_xml
    from document_word import install
    from deeptutor.reading.extract import extract_material
    install()
    file = Path("/tmp/structured.docx")
    doc = Document()
    doc.add_heading("Physics", 1)
    doc.add_paragraph("Introduction")
    doc.add_heading("Pressure", 2)
    p = doc.add_paragraph("Hydrostatics")
    w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    p.add_run()._r.append(parse_xml(f'<w:footnoteReference xmlns:w="{w}" w:id="7"/>'))
    p._p.append(parse_xml('<m:oMath xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">'
                          '<m:r><m:t>P=F/A</m:t></m:r></m:oMath>'))
    table = doc.add_table(rows=2,cols=2)
    for i, cells in enumerate([("Depth","Pressure"),("ten","twice")]):
        for j, value in enumerate(cells):
            table.cell(i,j).text = value
    doc.add_paragraph("Figure 2. Pressure chamber", style="Caption")
    doc.save(file)
    # A missing footnote part must retain the full original extraction.
    from document_word import extract
    assert extract(file) == extract_material(file)
    with zipfile.ZipFile(file, "a") as out:
        out.writestr("word/footnotes.xml",
            f'<w:footnotes xmlns:w="{w}">'
            '<w:footnote w:id="7"><w:p><w:r><w:t>Barometer calibration</w:t></w:r></w:p></w:footnote>'
            '<w:footnote w:id="8"><w:p><w:r><w:t>Unreferenced</w:t></w:r></w:p></w:footnote></w:footnotes>')
    data = file.read_bytes()
    legacy = ReadingStore(Path("/tmp/legacy-reader"))
    with patch("deeptutor.reading.store.extract_material", extract_material):
        old = legacy.ingest(file)
    original = legacy.unit_text(old.material_id, 1)
    assert legacy.ingest(file) == old
    # The default text-only Word import keeps just the units. Exercise an
    # installation with retained originals too, using only fixture bytes.
    from deeptutor.reading.store import RAW_DIR
    from deeptutor.reading.models import ReadingError
    def refresh(reader, manifest):
        key = manifest.material_id
        raw = reader._dir(key) / RAW_DIR
        if not raw.exists():
            try:
                reader.refresh_document(key)
            except ReadingError:
                assert reader.manifest(key) == manifest
            else:
                raise AssertionError("Refuse to replace an absent original")
            raw.mkdir()
            (raw / file.name).write_bytes(data)
        return reader.refresh_document(key)

    refreshed = refresh(legacy, old)
    assert refreshed.extractor == old.extractor and refreshed.unit_count == old.unit_count
    assert legacy.unit_text(old.material_id, 1) == original
    m = store.ingest(file)
    assert m.unit_count == 2, store.unit_text(m.material_id, 1)
    with patch("deeptutor.api.routers.reading._store",return_value=store), patch(
            "deeptutor.api.routers.reading.assert_learning_material"):
        run = session(m.material_id, m.revision)
        sha, proof = check(run, "Barometer", "locator", 2)
        result = run("verify", **proof)
        assert result["heading"] == "Physics / Pressure", result
        assert "Depth\tPressure\nten\ttwice" in result["text"] and "P=F/A" in result["text"]
        assert "Figure 2." in result["text"] and "Unreferenced" not in result["text"]
        assert not run("search", sha256=sha, first=1, last=1, query="Barometer")["hits"]
        assert store.ingest(file).revision == m.revision and file.read_bytes() == data
        latest = refresh(store, m)
        assert latest.unit_count == 2 and latest.extractor == m.extractor
        assert store.unit_text(m.material_id, 2) == result["text"]
        refused(409, lambda: run("verify", **proof))
    print("Structured Word, exact table rows, equation, caption and referenced footnote passed",flush=True)


def samples():
    folder = Path("/tmp/samples")
    folder.mkdir()
    for ext in ["md", "txt", "csv", "tex", "py"]:
        (folder/f"study.{ext}").write_text(f"Diffusion in {ext}")
    from docx import Document
    from pptx import Presentation
    from openpyxl import Workbook
    doc = Document()
    doc.add_heading("Processes", 1)
    doc.add_paragraph("Diffusion in liquids.")
    doc.add_table(rows=1,cols=2).cell(0,1).text = "TabularMarker"
    doc.add_paragraph("Figure 1. Diffusion gradient", style="Caption")
    doc.save(folder / "study.docx")
    slides = Presentation()
    slides.slides.add_slide(slides.slide_layouts[0]).shapes.title.text = "Diffusion on slides"
    slides.save(folder / "study.pptx")
    sheet = Workbook()
    sheet.active.append(["Diffusion", "Rate", 42])
    sheet.save(folder / "study.xlsx")
    with zipfile.ZipFile(folder/"study.epub", "w") as archive:
        archive.writestr("mimetype", "application/epub+zip")
        archive.writestr("META-INF/container.xml", '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="package.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        archive.writestr("package.opf", '<package xmlns="http://www.idpf.org/2007/opf" version="3.0"><metadata/><manifest><item id="a" href="a.xhtml" media-type="application/xhtml+xml"/><item id="b" href="b.xhtml" media-type="application/xhtml+xml"/></manifest><spine><itemref idref="a"/><itemref idref="b"/></spine></package>')
        for name in "ab":
            archive.writestr(name+".xhtml", f'<html xmlns="http://www.w3.org/1999/xhtml"><body><h1>Chapter {name}</h1><p>Diffusion example {name}</p></body></html>')

def original_test():
    for path in sorted(Path("/tmp/samples").iterdir()):
        ext = path.suffix[1:]
        unit = {"epub": "chapter", "pptx": "slide"}.get(ext, "section")
        content = path.read_bytes()
        sha = hashlib.sha256(content).hexdigest()
        folder = root / sha
        folder.mkdir()

        def prepare():
            with index.writer(root) as lock:
                (folder/"incoming").write_bytes(content)
                return index.prepare_units(lock, folder, sha, ext, unit)

        assert prepare()["pending"] > 0
        stopped = index.operate(root, folder, "cancel", dict(sha256=sha, cursor=0))
        assert stopped["needsOriginal"]
        job = prepare()
        result = index.operate(root, folder, "resume", dict(sha256=sha, cursor=job["cursor"]))
        assert result["state"] == "ready" and not (folder/"source.units").exists()
        hit = index.operate(root, folder, "search", dict(sha256=sha, query="diffusion"))["hits"][0]
        assert hit["method"] == unit and "diffusion" in hit["quote"].lower()
        if ext == "docx":
            assert "TabularMarker" in hit["quote"] and "Figure 1" in hit["quote"]
        assert prepare()["cursor"] == result["cursor"]
        print("Original worker", ext, flush=True)


def recovery_test():
    from document_worker import heading_paths
    entries=[{"locator":n,"level":level,"title":name} for n,level,name in
             [(1,1,"Physics"),(1,2,"Light"),(3,3,"Prisms"),(4,2,"Waves")]]
    assert heading_paths(entries, 4) == {1:"Physics / Light",3:"Physics / Light / Prisms",4:"Physics / Waves"}
    content = Path("/tmp/samples/study.docx").read_bytes()
    sha = hashlib.sha256(content).hexdigest()
    folder = root / sha
    before = index.storage(root, folder)
    assert before["cacheBytes"] > 0
    with index.lease(folder):
        refused(429, lambda: index.storage(root, folder, before["cacheToken"]))
    with patch.object(index, "CACHE_BUDGET", 1):
        refused(507, lambda: index.reserve(root, 1))
        assert index.operate(root, folder,"search",dict(sha256=sha,query="gradient"))["hits"]
    # Reopen databases that still parse after an incomplete restore.
    with index.database(folder) as db, db:
        db.execute("UPDATE passages SET body='tampered' WHERE page=1")
    refused(410, lambda: index.operate(root, folder, "search", dict(sha256=sha, query="tampered")))
    refused(410, lambda: index.operate(root, folder, "page", dict(sha256=sha, page=1)))
    with index.database(folder) as db, db:
        db.execute("DELETE FROM pages WHERE page=1")
    refused(410, lambda: index.operate(root, folder, "status", {}))
    refused(410, lambda: index.operate(root, folder, "step", dict(sha256=sha, cursor=1)))
    # A damaged derivative has a new review identity. A stale request
    # cannot remove the replacement. No learner file is part of this fixture.
    (folder/"pages.sqlite").write_bytes(b"synthetic-damage")
    refused(409, lambda: index.storage(root, folder, before["cacheToken"]))
    current = index.storage(root, folder)
    unrelated = folder/"unrelated"
    unrelated.write_bytes(b"preserve")
    index.storage(root, folder, current["cacheToken"])
    assert unrelated.read_bytes() == b"preserve"
    assert index.operate(root, folder, "status", {})["state"] == "unprepared"
    with index.writer(root) as lock:
        (folder/"incoming").write_bytes(content)
        index.prepare_units(lock,folder,sha,"docx","section")
    assert index.operate(root, folder,"step",dict(sha256=sha,cursor=0))["state"] == "ready"
    assert Path("/tmp/samples/study.docx").read_bytes() == content
    print("Structured paths, quota pressure, busy and stale cleanup, damaged cache rebuild passed",flush=True)


def semantic_test():
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from threading import Thread
    import json
    from deeptutor.services.embedding import EmbeddingConfig
    from deeptutor.services.rag import embedding_binding as native

    calls = []
    fault = []
    selection = {"profile_id": "test", "model_id": "model"}
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            assert self.path == "/v1/embeddings", self.path
            texts = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["input"]
            calls.append(texts)
            assert all("outside" not in text for text in texts)
            if "rotate" in fault:
                config.api_key = "synthetic-rotated"

            def sample(text):
                if "invalid" in fault:
                    return [0, 0, 0]
                return [1, 0, 0] if "locomotive" in text or "train" in text else [0, 1, 0]

            data = [{"index": n, "embedding": sample(text), "object": "embedding"} for n, text in enumerate(texts)]
            payload = json.dumps(dict(object="list", data=data, model="test", usage={"total_tokens": 2})).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/v1/embeddings"
        config = EmbeddingConfig(model="test", api_key="synthetic", base_url=url, effective_url=url,
                                 binding="openai", dim=3, batch_size=12)
        from deeptutor.reading.models import OutlineEntry
        m = store.ingest_units("4"*64, filename="Essay", outline=[
            OutlineEntry(1,"Chapter 1: Train"), OutlineEntry(2,"Chapter 2: Train")], units=[
            "outside", "locomotive", *["topic "+str(i) for i in range(14)], "outside"])
        with patch("deeptutor.api.routers.reading._store", return_value=store), patch(
                "deeptutor.api.routers.reading.assert_learning_material"), patch.object(
                native, "load_catalog", return_value={}), patch.object(
                native, "default_selection", return_value=None) as selected, patch.object(
                native, "get_embedding_config", return_value=config):
            run = session(m.material_id, m.revision)
            sha, _ = check(run, "locomotive", "locator", 2)
            args = dict(sha256=sha, first=2, last=16)
            refused(424, lambda: run("semantic-info", **args))
            selected.return_value = selection
            with index.writer(root):
                info = run("semantic-info", **args)
            assert info["passages"] == 15 and not calls
            args.update(profile=info["profile"])
            step = lambda: run("vectors", nextPassage=info["nextPassage"], **args)
            fault.append("rotate")
            refused(412, step)
            refused(412, step)
            assert len(calls) == 1
            fault[:] = ["invalid"]
            args["profile"] = run("semantic-info", sha256=sha, first=2, last=16)["profile"]
            refused(502, step)
            fault.clear()
            first = step()
            count = len(calls)
            assert first["embedded"] == 12 and first == step() and len(calls) == count
            assert run("semantic-info", sha256=sha)["embedded"] == 12
            info = first
            assert step()["embedded"] == 15
            result = run("semantic", query="train", **args)
            assert result["contents"] == [dict(page=2,label="Chapter 2: Train",kind="heading")]
            assert [h["page"] for h in result["hits"]] == [2]
            assert result["hits"][0]["quote"] == "locomotive"
            assert run("search", sha256=sha, query="train")["hits"] == []
            count = len(calls)
            assert not run("semantic", query="train Chapter 1", **args)["hits"] and len(calls) == count
            scoped = run("semantic", query="train Chapter 2", **args)
            assert [hit["page"] for hit in scoped["hits"]] == [2]
            count = len(calls)
            quoted = run("semantic", query='"train"', **args)
            assert not quoted["hits"] and not quoted["contents"] and len(calls)==count
            selection["model_id"] = "other"
            refused(412, lambda: run("semantic", query="train", **args))
            assert run("semantic-info", sha256=sha)["embedded"] == 0
            info = run("semantic-info", sha256=sha, first=2, last=16)
            args["profile"] = info["profile"]
            folder = index.location(root, hashlib.sha256(m.material_id.encode()).hexdigest(),
                                    hashlib.sha256(str(m.revision).encode()).hexdigest(), info["parser"])
            with index.database(folder) as db, db:
                db.execute("UPDATE passages SET body='altered' WHERE page=2")
            count = len(calls)
            refused(410, step)
            assert len(calls) == count
            print("Offline embedding transport, range, failures, replay, rotation and model isolation passed")
        server.shutdown()


async def connected_test():
    from fastapi import HTTPException
    import os
    from deeptutor.capabilities.marginnote4.store import MarginNoteStore
    from deeptutor.multi_user import knowledge_access as access
    from deeptutor.tools import rag_tool
    from connected_knowledge import connected, PIPELINES

    ref = "account:kb:science"
    resource = SimpleNamespace(id=ref, name="science", assigned=True, read_only=True, base_dir=root)
    vault = root/"vault"
    vault.mkdir()
    (vault/"entry.md").write_text("---\nhidden: ignore\n---\nLight travels in waves.", encoding="utf-8")
    (root/"elsewhere.md").write_text("Light outside the vault")
    (vault/"other.md").symlink_to(root/"elsewhere.md")
    entry = dict(type="obsidian", vault_path=str(vault))
    manager = SimpleNamespace(_load_config=lambda: dict(knowledge_bases=dict(science=entry)))

    async def lookup():
        info = await connected(dict(ref=ref))
        return await connected(dict(ref=ref, revision=info["revision"], query="light"))

    async def denied(status, fn):
        try:
            await fn()
        except HTTPException as error:
            assert error.status_code == status, error
        else:
            raise AssertionError("Expected connected-source refusal")

    with patch.dict(os.environ, GATEWAY_INTERNAL_SECRET="x"*40), \
            patch.object(access, "resolve_kb", return_value=resource) as current, \
            patch.object(access, "resolve_for_rag", return_value=resource), \
            patch.object(access, "manager_for_resource", return_value=manager), \
            patch.object(rag_tool, "rag_search") as search:
        hit, = (await lookup())["hits"]
        assert hit["text"] == "Light travels in waves." and hit["title"] == "entry"
        entry.clear()
        db = root/"mn4.db"
        mn = MarginNoteStore(db)
        with mn._connect() as con:
            con.execute("INSERT INTO mn4_objects (object_id,device_id,object_type,content) VALUES ('one','dev','note','Light in water')")
        entry.update(type="marginnote4", db_path=str(db))
        assert "Light in water" in (await lookup())["hits"][0]["text"]
        entry.clear()
        entry.update(type="subagent")
        await denied(403, lookup)
        search.assert_not_called()
        for kind, providers in PIPELINES.items():
            for provider in providers:
                entry.update(type=kind, rag_provider=provider, api_key="fixture-private")
                search.return_value = dict(provider=provider, answer="fixture-private",
                    sources=[dict(file_path="fixture-private", content="Light bends.", title="https://fixture-private")])
                reply = await lookup()
                assert "fixture-private" not in repr(reply) and reply["hits"][0]["text"] == "Light bends."
                search.assert_called_with("light", "science", provider=provider, kb_base_dir=str(root), rewrite=False, top_k=8)
        search.return_value["sources"] = [dict(title="Link only")]
        assert (await lookup())["referencesOnly"]

        async def change(*args, **kwargs):
            entry.update(api_key="updated")
            return search.return_value

        search.side_effect = change
        await denied(409, lookup)
        current.return_value = None
        await denied(403, lookup)
    print("Connected vault, paired notes, pinned provider contracts and revoked access passed")


if __name__ == "__main__":
    import asyncio
    asyncio.run(connected_test())
    notes_and_lessons()
    word_structure()
    samples()
    book_test()
    reader_test()
    annotated_publication()
    edition_test()
    original_test()
    recovery_test()
    semantic_test()
    print("Native evidence checks passed")
