"""Short-lived native PDF worker. One process owns the PDF for one slice."""
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

from document_index import database, PAGE_LIMIT, TEXT_LIMIT
from document_evidence import STRIDE


def headings(pdf):
    if pdf.xref_length() > 2_000_000:
        raise ValueError()
    outline = []
    stack = []
    try:
        for depth, title, page in pdf.get_toc(simple=True):
            if 1 <= page <= pdf.page_count and 1 <= depth <= 12:
                stack[depth-1:] = [title.strip()[:160]]
                outline.append((page, " / ".join(stack)[-400:]))
            if len(outline) == 4096:
                break
    except (ValueError, RuntimeError):
        return []
    return sorted(outline, key=lambda x: x[0])


def passages(text):
    start = 0
    while start < len(text):
        end = min(len(text), start+1400)
        if end < len(text):
            for boundary in ("\n\n", "\n", ". ", " "):
                cut = text.rfind(boundary, start+700, end)
                if cut >= 0:
                    end = cut + len(boundary)
                    break
        yield text[start:end], start
        start = end


def extract(page, retry):
    # Same physical order, label and text fallback as native source_pages.
    label = (page.get_label() or "")[:128]
    text = page.get_text(sort=True).strip()
    method = "native_pdf"
    if not text and retry and os.getenv("TESSDATA_PREFIX"):
        area = page.rect.width * page.rect.height
        if 0 < area <= 3_000_000:
            ocr = page.get_textpage_ocr(language="eng", dpi=144, full=True,
                                        tessdata=os.environ["TESSDATA_PREFIX"])
            text = page.get_text(textpage=ocr, sort=True).strip()
            method = "ocr"
    if len(text.encode()) > TEXT_LIMIT or "\x00" in text:
        raise ValueError()
    return label, text, method


def index(folder, pdf, pages, retry):
    start = time.monotonic()
    with database(folder) as db:
        outline = json.loads(db.execute("SELECT outline FROM job").fetchone()[0])
        for number in pages:
            if time.monotonic()-start > 12:
                break
            heading = next((title for page, title in reversed(outline) if page <= number), "")
            try:
                label, text, method = extract(pdf[number-1], retry)
                state = "ready" if text else "needs_ocr"
            except (RuntimeError, ValueError, OverflowError, OSError):
                state, label, text, method = "failed", "", "", ""
            with db:
                db.execute("UPDATE pages SET label=?,heading=?,method=?,state=?,fingerprint=? WHERE page=?",
                           (label, heading, method, state, hashlib.sha256(text.encode()).hexdigest(), number))
                db.executemany("INSERT INTO passages(rowid,body,page,offset) VALUES(?,?,?,?)",
                               ((number * STRIDE + n, chunk, number, offset)
                                for n, (chunk, offset) in enumerate(passages(text))))
                db.execute("UPDATE job SET cursor=cursor+1")


def heading_paths(entries, count):
    # Keep nested EPUB/Markdown ancestry, even if several headings start
    # at the same locator. Do not treat generated first lines as ancestors.
    tree, paths = {}, {}
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        page = entry.get("locator")
        if type(page) is not int or not 1 <= page <= count:
            continue
        title = str(entry.get("title") or "").strip()[:400]
        if not title:
            continue
        if entry.get("synthesised"):
            paths.setdefault(page, title)
            continue
        level = entry.get("level")
        level = level if type(level) is int and 1 <= level <= 12 else 1
        tree = {n:part for n,part in tree.items() if n < level}
        tree[level] = title
        paths[page] = " / ".join(tree.values())[-400:]
    return paths


def extract_units(folder, ext):
    """Use Reading's parser without adding the file to another collection."""
    import sqlite3
    from contextlib import closing
    from deeptutor.reading.extract import extract_material
    from deeptutor.utils.document_extractor import SUPPORTED_DOC_EXTENSIONS
    if "."+ext not in SUPPORTED_DOC_EXTENSIONS or ext == "pdf":
        raise ValueError()
    path = folder / ("extract."+ext)
    # No extra copy of a potentially large source. Only parser-owned files
    # exist in this grant-specific directory.
    os.link(folder/"incoming", path)
    try:
        result = extract_material(path)
        if not 1 <= len(result.units) <= PAGE_LIMIT:
            raise ValueError()
        if sum(len(text.encode()) for text in result.units) > 48 * 1024**2:
            raise ValueError()
        outline = sorted(heading_paths((entry.to_dict() for entry in result.outline[:4096]),
                                       len(result.units)).items())
        with closing(sqlite3.connect(folder/"incoming.units")) as db, db:
            db.execute("CREATE TABLE units (number INTEGER PRIMARY KEY, body TEXT)")
            db.executemany("INSERT INTO units VALUES(?,?)", enumerate(result.units, 1))
        print(json.dumps([len(result.units), outline]))
    finally:
        path.unlink(missing_ok=True)


def main():
    resource.setrlimit(resource.RLIMIT_AS, (768 * 1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_CPU, (25, 30))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    import pymupdf
    folder, action = Path(sys.argv[1]), sys.argv[2]
    if action == "extract":
        return extract_units(folder, sys.argv[3])
    inspect = action == "inspect"
    with pymupdf.open(folder / ("incoming" if inspect else "source.pdf"), filetype="pdf") as pdf:
        if not pdf.is_pdf or pdf.needs_pass or not 1 <= pdf.page_count <= PAGE_LIMIT:
            raise ValueError()
        if inspect:
            print(json.dumps([pdf.page_count, headings(pdf)]))
        else:
            index(folder, pdf, map(int, sys.argv[3:]), action == "retry")
            print("true")


if __name__ == "__main__":
    main()
