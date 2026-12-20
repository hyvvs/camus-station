"""Short-lived native PDF worker. One process owns the PDF for one slice."""
import hashlib
import json
import os
from pathlib import Path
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


def measured_columns(rows, width):
    """Infer persistent whitespace from prose. Captions cannot create lanes."""
    intervals = sorted((b[0], b[2]) for b in rows if len(b[4].strip()) >= 70)
    if len(intervals) < 4:
        return None
    right = intervals[0][1]
    gutters = []
    for left, end in intervals[1:]:
        if left - right >= width*.03:
            gutters.append((left + right) / 2)
        right = max(right, end)
    if not 1 <= len(gutters) <= 2:
        return None
    # Reject margin fragments. All columns must have enough space and
    # independent sustained prose at overlapping heights.
    if min(b-a for a,b in zip([0]+gutters, gutters+[width])) < width*.18:
        return None
    return parallel(rows, width, gutters)


def parallel(rows, width, gutters):
    """Require two independent prose blocks and a clear gutter in each lane."""
    count = len(gutters)+1
    def lane(block):
        for i, cut in enumerate(gutters):
            if block[2] <= cut-width*.015:
                return i
            if block[0] < cut+width*.015:
                return None
        return count-1

    prose = [[] for _ in range(count)]
    for block in rows:
        number = lane(block)
        if number is not None and len(block[4].strip()) >= 70:
            prose[number].append(block)
    if any(len(side) < 2 for side in prose):
        return None
    starts = [min(b[1] for b in side) for side in prose]
    ends = [max(b[3] for b in side) for side in prose]
    top, bottom = min(starts), max(ends)
    if min(ends)-max(starts) < (bottom-top)*.6:
        return None
    groups = [[] for _ in range(count+2)]
    short = [0]*count
    for block in rows:
        if block[3] <= top:
            groups[0].append(block)
        elif block[1] >= bottom:
            groups[-1].append(block)
        else:
            number = lane(block)
            if number is None:
                return None
            if len(block[4].strip()) < 70:
                short[number] += 1
            groups[number+1].append(block)
    # A grid embedded in prose must not be transposed into column text.
    if sum(n >= 2 for n in short) > 1:
        return None
    # Facing pages and parallel translations often put a separate title
    # immediately above each column. Bind a matched row to its own lane.
    # A running header, a lone caption, footers and grids stay independent.
    for top_edge in (True, False):
        edge = groups[0] if top_edge else groups[-1]
        if len(edge) < count:
            continue
        band = edge[-count:] if top_edge else edge[:count]
        if {lane(b) for b in band} != set(range(count)):
            continue
        if max(b[1] for b in band) - min(b[1] for b in band) > width*.04:
            continue
        if any(len(b[4].strip()) >= 70 or not any(c.isalpha() for c in b[4]) for b in band):
            continue
        if not top_edge and any(not b[4].lstrip().casefold().startswith(
                ("[", "note ", "fig.", "figure ", "source ", "source:", "table ")) for b in band):
            continue
        gap = top - min(b[3] for b in band) if top_edge else max(b[1] for b in band) - bottom
        if gap > width*.075:
            continue
        if len(edge) > count:
            neighbor = edge[-count-1] if top_edge else edge[count]
            separation = (min(b[1] for b in band) - neighbor[3] if top_edge
                          else neighbor[1] - max(b[3] for b in band))
            if lane(neighbor) is not None and separation < max(b[3]-b[1] for b in band):
                continue
        for block in band:
            column = groups[lane(block)+1]
            column.insert(0 if top_edge else len(column), block)
            edge.remove(block)
    # Reverse only the lanes, never individual words, headers or endnotes.
    if all(sum(has_rtl(b[4]) for b in lane)*2 > len(lane) for lane in prose):
        groups[1:-1] = reversed(groups[1:-1])
    return [b for group in groups for b in group]


def has_rtl(text):
    import unicodedata
    return not text.isascii() and any(unicodedata.bidirectional(c) in ("R","AL","RLE","RLO","RLI") for c in text)


def logical_lines(page, text):
    # Geometric sorting reverses words within an RTL run. Keep the text
    # layer's logical order inside blocks, including Latin names and numbers.
    if not has_rtl(text):
        return text
    from collections import Counter
    blocks = sorted((b for b in page.get_text("blocks") if b[6]==0 and b[4].strip()),
                    key=lambda b:(b[1],-b[2] if has_rtl(b[4]) else b[0]))
    result = "\n\n".join(b[4].strip() for b in blocks)
    if len(result.encode()) <= TEXT_LIMIT and Counter(result.split()) == Counter(text.split()):
        return result
    return text


def columns(page, text, clip=None):
    # PyMuPDF returns unrotated block coordinates even on rotated pages.
    if len(text) < 400:
        return text
    width = (page.rect * page.derotation_matrix).width
    rows = sorted((b for b in page.get_text("blocks", clip=clip) if b[6] == 0 and b[4].strip()),
                  key=lambda b: (b[1], b[0]))
    # A wider article can legitimately cross the page midpoint. First
    # measure its gutter across the page, then consider isolated dividers.
    def order(band):
        return (measured_columns(band, width)
                or parallel(band, width, [width/3, width*2/3])
                or parallel(band, width, [width/2]))

    ordered = measured_columns(rows, width)
    if not ordered:
        ordered, band = [], []
        bottom = 0
        changed = False
        for index, block in enumerate(rows):
            isolated = (bottom <= block[1]
                        and (index+1 == len(rows) or rows[index+1][1] >= block[3]))
            # Short figure labels centered in the gutter can separate two
            # column bands just as effectively as a full-width paragraph.
            centered = (block[0] < width*.5 < block[2] and
                        abs(block[0]+block[2]-width) <= width*.12)
            if isolated and (block[2]-block[0] > width*.49 or centered):
                sequence = order(band)
                changed |= bool(sequence)
                ordered.extend(sequence or band)
                ordered.append(block)
                band = []
            else:
                band.append(block)
            bottom = max(bottom, block[3])
        sequence = order(band)
        if not changed and not sequence:
            return text
        ordered.extend(sequence or band)
    result = "\n\n".join(b[4].strip() for b in ordered)
    # Never lose a glyph or duplicate a token to improve reading order.
    from collections import Counter
    if len(result.encode()) <= TEXT_LIMIT and Counter(result.split()) == Counter(text.split()):
        return result
    return text


def scan_edges(page):
    """Measure straight rules in an OCR image, independent of its text boxes."""
    import pymupdf
    import re
    if page.rotation or max(page.rect.width, page.rect.height) > 4000:
        return None
    scale = 1.5
    pix = page.get_pixmap(matrix=pymupdf.Matrix(scale,scale), colorspace=pymupdf.csGRAY,
                          alpha=False, annots=False)
    pixels = pix.samples

    def rules(length, count, step, stride):
        # Merge the parallel dark runs making up a thick stroke. Lines
        # shorter than 36 points are too easy to confuse with printed text.
        edges = []
        for i in range(count):
            start = i*stride
            scan = pixels[start:start+length*step:step]
            for match in re.finditer(rb"[\x00-\x96]{54,}",scan):
                a,b = match.span()
                for edge in reversed(edges):
                    if edge[3] >= i-1 and abs(edge[1]-a) <= 5 and abs(edge[2]-b) <= 5:
                        edge[3] = i
                        break
                else:
                    if len(edges) >= 160:
                        return []
                    edges.append([i,a,b,i])
        return [((lo+hi+1)/(2*scale),a/scale-1,b/scale+1)
                for lo,a,b,hi in edges if hi-lo <= 7]

    horizontal = rules(pix.width,pix.height,1,pix.stride)
    if len(horizontal) < 3:
        return None
    vertical = rules(pix.height,pix.width,pix.stride,1)
    if len(vertical) >= 3:
        return horizontal, vertical
    return None


def label_band(page, connectors, tips):
    """Separate short labels around aligned connectors. Never interpret direction."""
    if not 2 <= len(connectors) <= 7:
        return None
    centers = []
    center = connectors[0][0]
    for y,left,right in sorted(connectors, key=lambda edge:edge[1]):
        if abs(y-center)>2 or right-left<16 or (centers and left-centers[-1]<32):
            return None
        # Both strokes of an arrowhead must meet the same endpoint.
        if not any(all(any(abs(tx-x)<1 and abs(ty-y)<1 and sign*dy>1
                           for tx,ty,dy in tips) for sign in (-1,1)) for x in (left,right)):
            return None
        centers.append((left+right)/2)
    rect = page.rect * page.derotation_matrix
    top,bottom = center-36,center+36
    if top<rect.y0 or bottom>rect.y1:
        return None
    return ([(top,rect.x0,rect.x1), (bottom,rect.x0,rect.x1)],
            [(x,top,bottom) for x in [rect.x0,*centers,rect.x1]])


def ruled_edges(page):
    """Bound vector work before matching word boxes to closed rectangles."""
    horizontal, vertical, tips = [], [], []
    count = 0
    for path in page.get_cdrawings():
        count += len(path["items"])
        if count > 900:
            return None
        if path["type"] not in ("s", "fs") or not path.get("stroke_opacity", 1):
            continue
        for item in path["items"]:
            if item[0] == "re":
                left, top, right, bottom = item[1]
                if right-left >= 8 and bottom-top >= 8:
                    horizontal.extend([(top,left,right), (bottom,left,right)])
                    vertical.extend([(left,top,bottom), (right,top,bottom)])
            elif item[0] == "l":
                (x,y), (u,v) = item[1:]
                if y == v and abs(x-u) >= 8:
                    horizontal.append((y,min(x,u),max(x,u)))
                elif x == u and abs(y-v) >= 8:
                    vertical.append((x,min(y,v),max(y,v)))
                elif 2 <= abs(x-u) <= 18 and 1 <= abs(y-v) <= 12:
                    tips.extend([(x,y,v-y), (u,v,y-v)])

    def join(lines):
        # Neighboring cells often share a border made of multiple strokes.
        edges = []
        for pos, start, end in sorted(lines):
            if edges and edges[-1][0] == pos and edges[-1][2]+.25 >= start:
                edges[-1][2] = max(edges[-1][2], end)
            else:
                edges.append([pos,start,end])
        return edges
    if not vertical and tips:
        return label_band(page,horizontal,tips)
    if len(horizontal) < 2 or len(vertical) < 3:
        return None
    return join(horizontal), join(vertical)


def enclosure(lines, x, y):
    before = after = None
    for edge in lines:
        if edge[1] <= y <= edge[2]:
            if edge[0] > x:
                after = edge
                break
            before = edge
    return before, after


def ruled_text(page, text, layer=None):
    """Read closed cells and boxed labels together, never infer an arrow or relation."""
    edges = ruled_edges(page) if layer is None else scan_edges(page)
    if not edges:
        return None
    horizontal, vertical = edges
    # Do not impose left-to-right order on scripts with another direction.
    if has_rtl(text):
        return None
    words = page.get_text("words",textpage=layer)
    if len(words) * (len(horizontal)+len(vertical)) > 350_000:
        return None
    cells, outside = {}, []
    for word in words:
        x, y = (word[0]+word[2])/2, (word[1]+word[3])/2
        left,right = enclosure(vertical,x,y)
        top,bottom = enclosure(horizontal,y,x)
        if not (left and right and top and bottom):
            outside.append(word)
            continue
        if (any(edge[1] > top[0]+.25 or edge[2] < bottom[0]-.25 for edge in (left,right))
                or any(edge[1] > left[0]+.25 or edge[2] < right[0]-.25 for edge in (top,bottom))):
            outside.append(word)
            continue
        box = (top[0], left[0], bottom[0], right[0])
        if (word[0] < box[1]-1 or word[2] > box[3]+1 or word[1] < box[0]-1 or word[3] > box[2]+1):
            return None
        cells.setdefault(box, []).append(word)
    if not 2 <= len(cells) <= 256:
        return None

    # Process isolated bands only. Keep the unrotated coordinate system for
    # drawings, words and clips. Separate panels may have different grids.
    bands = []
    for box in sorted(cells):
        if not bands or box[0] > bands[-1][1]+.25:
            bands.append([box[0],box[2],[]])
        band = bands[-1]
        band[1] = max(band[1],box[2])
        band[2].append(box)
    if len(bands) > 8:
        return None
    rect = page.rect * page.derotation_matrix
    result = []
    def prose(start, end):
        if layer is not None:
            # TextPage ignores clip. Select only the original OCR lines outside cells.
            lines = {}
            for word in outside:
                if start <= word[1] and word[3] <= end:
                    lines.setdefault(word[5:7],[]).append(word[4])
            return "\n".join(" ".join(line) for line in lines.values())
        clip = (rect.x0,start,rect.x1,end)
        segment = page.get_text(sort=True,clip=clip).strip()
        return columns(page, segment, clip)

    cursor = rect.y0
    for top,bottom,boxes in bands:
        if any(w[1] < bottom and w[3] > top for w in outside):
            return None
        starts = sorted({box[1] for box in boxes})
        if not 2 <= len(starts) <= 32:
            return None
        rows = {}
        for n, (y,x,end,right) in enumerate(boxes):
            if any(other[2] > y and other[1] < right and other[3] > x for other in boxes[:n]):
                return None
            row = rows.setdefault(y, [""]*len(starts))
            # Group wrapped lines inside each label before moving sideways.
            group = cells[y,x,end,right]
            lines = []
            for word in sorted(group, key=lambda w:w[3]):
                if not lines or word[3] - lines[-1][0][3] > 2:
                    lines.append([])
                lines[-1].append(word)
            row[starts.index(x)] = " ".join(
                w[4] for line in lines for w in sorted(line, key=lambda w:w[0]))
        if not any(sum(bool(cell) for cell in row) > 1 for row in rows.values()):
            return None
        if cursor < top:
            result.append(prose(cursor,top))
        result.append("\n".join("\t".join(row).rstrip() for row in rows.values()))
        cursor = bottom
    if cursor < rect.y1:
        result.append(prose(cursor,rect.y1))
    output = "\n\n".join(part for part in result if part)
    from collections import Counter
    if len(output.encode()) <= TEXT_LIMIT and Counter(output.split()) == Counter(text.split()):
        return output
    return None


def scan_coverage(page):
    """Fraction covered by raster tiles, without double counting overlays."""
    import pymupdf
    # Image bboxes use the page's original, unrotated coordinate system.
    frame = page.rect * page.derotation_matrix
    area = frame.get_area()
    if not area:
        return 0
    tiles = []
    for image in page.get_image_info():
        tile = pymupdf.Rect(image["bbox"]) & frame
        if tile.get_area() >= area*.7:
            return 1
        if not tile.is_empty and len(tiles) < 64:
            tiles.append(tile)
    # Sweep the small set of tile edges. A page with many decorative
    # objects can only qualify if the bounded subset already covers it.
    edges = sorted({x for t in tiles for x in (t.x0,t.x1)})
    union = 0
    for start, end in zip(edges, edges[1:]):
        intervals = sorted((t.y0, t.y1) for t in tiles if t.x0 <= start and t.x1 >= end)
        bottom = frame.y0
        for top, y in intervals:
            union += (end-start) * max(0, y-max(top, bottom))
            bottom = max(bottom, y)
    return union / area


def ocr_text(page, *, full):
    # PyMuPDF renders OCR images with page rotation but returns text
    # positions in original coordinates. Normalize only the worker's
    # in-memory page for this call and never save the document.
    # Full-page scans may rely on the display rotation for legibility.
    rotation = 0 if full else page.rotation
    try:
        if rotation:
            page.set_rotation(0)
        layer = page.get_textpage_ocr(language="eng", dpi=144, full=full,
                                      tessdata=os.environ["TESSDATA_PREFIX"])
        text = page.get_text(textpage=layer, sort=True).strip()
        if text and len(text.encode()) <= TEXT_LIMIT:
            try:
                return ruled_text(page,text,layer) or text
            except (RuntimeError, ValueError, OverflowError, TypeError, KeyError, AttributeError):
                pass
        return text
    finally:
        if rotation:
            page.set_rotation(rotation)


def extract(page, retry):
    # Same physical order, label and text fallback as native source_pages.
    label = (page.get_label() or "")[:128]
    text = page.get_text(sort=True).strip()
    method = "native_pdf"
    area = page.rect.width * page.rect.height
    if len(text.encode()) > TEXT_LIMIT:
        raise ValueError()
    if text:
        try:
            text = logical_lines(page, text)
            structured = ruled_text(page, text)
        except (RuntimeError, ValueError, OverflowError, TypeError, KeyError, AttributeError):
            # Unusual vector streams must not disable ordinary text extraction.
            structured = None
        try:
            text = structured or columns(page, text)
        except (RuntimeError, ValueError, OverflowError):
            pass
    if os.getenv("TESSDATA_PREFIX") and 0 < area <= 3_000_000:
        if not text and retry:
            text = ocr_text(page, full=True)
            method = "ocr"
        elif text and len(text) <= 80:
            # A header or page number can hide a full scanned page from
            # the ordinary empty-page retry. OCR only the image layer.
            try:
                if scan_coverage(page) >= .7:
                    richer = ocr_text(page, full=False)
                    # OCR can put new words between a header and footer.
                    # Accept only when all digital words survive in order.
                    if "\x00" not in richer and len(richer.encode()) <= TEXT_LIMIT:
                        words = richer.split()
                        original = text.split()
                        remaining = iter(words)
                        if len(words) > len(original) and all(word in remaining for word in original):
                            text, method = richer, "ocr"
            except (RuntimeError, ValueError, OverflowError, OSError):
                pass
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
    from document_word import extract as extract_material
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
    import resource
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
