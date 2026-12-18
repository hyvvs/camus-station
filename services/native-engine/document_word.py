"""Add structure to new Word and presentation imports when it agrees with native Reading.

Use the same safe XML reader, equation renderer and section budgets. The
original result is authoritative if native media anchors or text would move.
"""
from dataclasses import replace
from pathlib import Path
import re
from zipfile import ZipFile

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
LIMIT = 8 * 1024**2
EXTRACTOR = "docx-structured-1"
SLIDES = "pptx-physical-1"


def member(archive, path):
    from deeptutor.utils.document_images import _parse_xml
    info = archive.getinfo(path)
    if info.file_size > LIMIT:
        raise ValueError()
    return _parse_xml(archive.read(info))


def notes(archive, kind, requested):
    from deeptutor.utils.document_images import render_docx_text
    if not requested:
        return {}
    entries = member(archive, "word/" + kind + "s.xml")
    result = {}
    for entry in entries.findall(W+kind):
        key = entry.get(W+"id")
        if key not in requested or entry.get(W+"type", "normal") != "normal":
            continue
        if key in result:
            raise ValueError()
        # Do not expose hidden fields or deleted revisions from a note.
        if any(node.tag in {W+"del", W+"vanish", W+"webHidden", W+"moveFrom"}
               for node in entry.iter()):
            continue
        content = [render_docx_text(p).strip() for p in entry.iter(W+"p")]
        result[key] = " ".join(filter(None, content))
    return result


def structured(path, base):
    from deeptutor.reading.extract import split_into_sections
    from deeptutor.reading.models import OutlineEntry
    from deeptutor.utils.document_images import render_docx_text
    if base.extractor != "docx" or base.media or base.unit_refs or base.outline:
        return base
    with ZipFile(path) as archive:
        root = member(archive, "word/document.xml")
        body = root.find(W+"body")
        if body is None:
            return base
        # Reject nested layout constructs rather than guessing at their order.
        if body.find(".//"+W+"drawing") is not None or body.find(".//"+W+"tbl//"+W+"tbl") is not None:
            return base
        if sum(1 for _ in root.iter()) > 120_000:
            return base
        raw = [render_docx_text(p).strip() for p in body.iter(W+"p")]
        if split_into_sections("\n\n".join(filter(None, raw))) != base.units:
            return base
        sources = {}
        for kind in ("footnote", "endnote"):
            keys = {ref.get(W+"id") for ref in body.iter(W+kind+"Reference")}
            sources[kind] = notes(archive, kind, keys)

    seen = set()
    def paragraph(p):
        words = [render_docx_text(p).strip()]
        for kind, entries in sources.items():
            for node in p.iter(W+kind+"Reference"):
                key = node.get(W+"id", "")
                if entries.get(key) and re.fullmatch(r"[0-9]{1,10}", key):
                    words.append(f" [{kind} {key}]")
                    if (kind, key) not in seen:
                        seen.add((kind, key))
                        pending[kind, key] = entries[key]
        return "".join(words)

    sections, headings, blocks, original, pending = [], [], [], [], {}
    def flush():
        blocks.extend(f"[{kind} {key}] {value}" for (kind,key),value in pending.items())
        sections.extend(split_into_sections("\n\n".join(blocks)))
        pending.clear()
        blocks.clear()

    for item in body:
        if item.tag == W+"p":
            text = render_docx_text(item).strip()
            original.append(text)
            style = item.find(W+"pPr/"+W+"pStyle")
            heading = re.fullmatch(r"Heading\s*([1-9])", style.get(W+"val", ""), re.I) if style is not None else None
            if heading and text:
                flush()
                headings.append(OutlineEntry(locator=len(sections)+1, title=text[:400], level=int(heading[1])))
            value = paragraph(item)
            if value:
                blocks.append(value)
        elif item.tag == W+"tbl":
            rows = []
            for row in item.findall(W+"tr"):
                cells = []
                for cell in row.findall(W+"tc"):
                    paragraphs = cell.findall(W+"p")
                    original.extend(render_docx_text(p).strip() for p in paragraphs)
                    cells.append(" ".join(filter(None, (paragraph(p) for p in paragraphs))))
                if any(cells):
                    rows.append("\t".join(cells))
            if rows:
                blocks.append("\n".join(rows))
    flush()
    if ([x for x in raw if x] != [x for x in original if x] or not sections or
            len(sections) > 100_000 or sum(len(s.encode()) for s in sections) > LIMIT):
        return base
    if tuple(sections) == base.units and not headings:
        return base
    return replace(base, units=tuple(sections), outline=tuple(headings), extractor=EXTRACTOR)


def physical_slides(path, base):
    """Retain physical slide numbers across blank slides in new decks."""
    from deeptutor.reading.extract import _media_for_units, reading_image_budget
    from deeptutor.utils.document_images import extract_pptx_rich, ordered_pptx_slide_members

    if base.extractor != "pptx" or base.unit != "slide" or base.outline or base.unit_refs:
        return base
    with ZipFile(path) as archive:
        total = len(ordered_pptx_slide_members(archive))
    if not len(base.units) < total <= 100_000 or Path(path).stat().st_size > 32*1024**2:
        return base
    rich = extract_pptx_rich(Path(path).read_bytes(), budget=reading_image_budget())
    units = tuple(slide.strip() for slide in rich.slides)
    if len(units) != total or tuple(part for part in units if part) != base.units:
        return base
    media = _media_for_units(units, rich.collection.images)
    if [(m.name, m.data) for m in media] != [(m.name, m.data) for m in base.media]:
        return base
    # Empty positions remain gaps. Never invent text for a blank slide.
    return replace(base, units=units, media=media, extractor=SLIDES)


def extract(path, *, data=None):
    from deeptutor.reading.extract import extract_material
    base = extract_material(path, data=data)
    try:
        suffix = Path(path).suffix.lower()
        if suffix == ".pptx":
            return physical_slides(path, base)
        return structured(path, base) if suffix == ".docx" else base
    except Exception:
        # Supplemental structure must never turn a valid native import into
        # a failure (e.g. a missing or malformed footnotes part).
        return base


def install():
    # The pinned store resolves this binding only after checking for an
    # existing import. Never rebuild a saved document or shift annotations.
    from deeptutor.reading import store
    from deeptutor.reading.extract import extract_material
    def for_store(path, **kwargs):
        # The pinned store passes data on ingest and the saved raw path
        # alone on explicit refresh. Keep each edition's original parser.
        source = Path(path)
        enhanced = {".docx": EXTRACTOR, ".pptx": SLIDES}.get(source.suffix.lower())
        if ("data" not in kwargs and enhanced
                and source.parent.name == store.RAW_DIR):
            prior = store._read_json(source.parent.parent / store.MANIFEST_NAME)
            if not isinstance(prior, dict) or prior.get("extractor") != enhanced:
                return extract_material(path)
        return extract(path, **kwargs)

    if store.extract_material is extract_material:
        store.extract_material = for_store
