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
        page.blocks = [Block(type=BlockType.TEXT, status=BlockStatus.READY, payload={"body": f"Mass example{n}"}),
                       Block(type=BlockType.TEXT, status=BlockStatus.HIDDEN, payload={"body":"private"})]
        pages[page.id] = page
    missing = pages.pop(page.id)
    engine = SimpleNamespace(load_page=lambda key, pid: pages.get(pid), load_book=lambda key: book,
                             load_spine=lambda key: spine)
    with patch("deeptutor.api.routers.book._resolve_book_or_404", return_value=SimpleNamespace(engine=engine)):
        run = session(book.id, book.revision, "book")
        sha, proof = check(run, "example3", "pageId")
        assert run("status")["failed"] == 1
        assert run("search", sha256=sha, query="private")["hits"] == []
        pages[page.id] = missing
        assert run("retry", sha256=sha, cursor=run("status")["cursor"])["searchable"] == 3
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
        # A long EPUB chapter overlaps the next unit with a PDF-sized stride.
        m = store.ingest_units("8"*64, filename="Long chapter", unit="chapter", units=[
            "seed " * 92000 + "endofchapter", "nextchapter"])
        run = session(m.material_id, m.revision)
        sha, proof = check(run, "endofchapter", "locator")
        assert proof["start"] > 400000
        assert not run("search", sha256=sha, first=2, query="endofchapter")["hits"]
        assert run("page", sha256=sha, page=2)["text"] == "nextchapter"
        grant.side_effect = PermissionError()
        refused(404, lambda: run("status"))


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
        assert prepare()["cursor"] == result["cursor"]
        print("Original worker", ext, flush=True)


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
        m = store.ingest_units("4"*64, filename="Essay", units=[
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
            assert [h["page"] for h in result["hits"]] == [2]
            assert result["hits"][0]["quote"] == "locomotive"
            assert run("search", sha256=sha, query="train")["hits"] == []
            selection["model_id"] = "other"
            refused(412, lambda: run("semantic", query="train", **args))
            assert run("semantic-info", sha256=sha)["embedded"] == 0
            print("Offline embedding transport, range, failures, replay, rotation and model isolation passed")
        server.shutdown()


if __name__ == "__main__":
    samples()
    book_test()
    reader_test()
    original_test()
    semantic_test()
    print("Native evidence checks passed")
