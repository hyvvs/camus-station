"""Bounded projections from the authenticated Classroom scene reader."""
from html.parser import HTMLParser
import re

from fastapi import HTTPException

from material_resolution import MetadataLimit, digest, metadata, segment


async def manifest(client, key):
    value = await metadata(client, "/api/stages/"+segment(key)+"/manifest")
    rev, rows = value.get("rev"), value.get("scenes")
    if type(rev) is not int or rev < 0 or not isinstance(rows, list):
        raise HTTPException(502, "Incomplete lesson manifest")
    ids = set()
    ordered = []
    for row in rows:
        if not isinstance(row, dict):
            raise HTTPException(502, "Incomplete lesson manifest")
        sid = row.get("id")
        if (not isinstance(sid, str) or not sid.strip() or sid.strip() != sid or len(sid) > 256 or
                sid in ids or "," in sid or type(row.get("order")) is not int or type(row.get("rev")) is not int):
            raise HTTPException(502, "Refresh the saved lesson before searching it")
        ids.add(sid)
        ordered.append([sid, row["order"], row["rev"]])
    ordered.sort(key=lambda r:r[1])
    return digest([key, rev, ordered]), [row[0] for row in ordered]


def text(value):
    return value.strip() if isinstance(value, str) else ""


class SlideText(HTMLParser):
    """Read static text only. Never load resources or run scene HTML."""
    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = []

    def handle_starttag(self, tag, attrs):
        if tag in {"br", "img", "hr", "source", "input", "link", "meta", "wbr"}:
            if tag == "br" and not self.hidden:
                self.parts.append("\n")
            return
        attributes = dict(attrs)
        style = re.sub(r"\s", "", text(attributes.get("style")).lower())
        if (self.hidden or tag in {"script", "style", "template", "noscript", "iframe", "object", "svg"}
                or "hidden" in attributes or attributes.get("aria-hidden") == "true"
                or "display:none" in style or "visibility:hidden" in style):
            self.hidden.append(tag)

    def handle_endtag(self, tag):
        if self.hidden:
            if self.hidden[-1] == tag:
                self.hidden.pop()
        elif tag in {"p", "div", "li", "tr", "h1", "h2", "h3"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def visible(value):
    parser = SlideText()
    parser.feed(text(value))
    parser.close()
    return "".join(parser.parts).strip()


def objects(items):
    return [x for x in items if isinstance(x, dict)] if isinstance(items, list) else []


def project(scene):
    content = scene.get("content")
    if not isinstance(content, dict):
        raise HTTPException(409, "Save this scene before indexing")
    parts = []
    if content.get("type") == "slide":
        canvas = content.get("canvas")
        for el in objects(canvas.get("elements") if isinstance(canvas, dict) else None):
            if el.get("hidden") or el.get("visible") is False:
                continue
            kind = el.get("type")
            if kind == "text":
                parts.append(visible(el.get("content")))
            elif kind == "shape" and isinstance(el.get("text"), dict):
                parts.append(visible(el["text"].get("content")))
            elif kind == "latex":
                parts.append(text(el.get("latex")))
            elif kind == "image":
                parts.append(text(el.get("caption")) or text(el.get("alt")))
            elif kind == "table" and isinstance(el.get("data"), list):
                for row in el["data"]:
                    parts.append("\t".join(text(cell.get("text")) for cell in objects(row)))
    elif content.get("type") == "quiz":
        # Explicitly exclude grading keys, hints, explanations and model prompts.
        for question in objects(content.get("questions")):
            parts.append(text(question.get("question")))
    # The generator puts much of the explanation in timed whiteboard draws.
    # Preserve the order in which the learner encounters them. Never execute
    # a widget, follow a media URL or apply a generated edit operation.
    for action in objects(scene.get("actions")):
        kind = action.get("type")
        if kind == "speech":
            parts.append(text(action.get("text")))
        elif kind == "wb_draw_text":
            parts.append(visible(action.get("content")))
        elif kind == "wb_draw_latex":
            parts.append(text(action.get("latex")))
        elif kind == "wb_draw_table" and isinstance(action.get("data"), list):
            for row in action["data"]:
                if isinstance(row, list):
                    parts.append("\t".join(text(cell) for cell in row))
        elif kind == "wb_draw_code":
            # A literal example only. Displayed through React text nodes.
            parts.append(text(action.get("code")))
    title = text(scene.get("title"))[:400]
    body = "\n".join(part for part in parts if part.strip())
    return {"id": scene["id"], "heading": title, "body": body}


async def fetch_units(client, key, ids, requested, *, revalidate=None):
    if (not isinstance(requested, list) or not 1 <= len(requested) <= 12 or
            any(type(n) is not int or not 1 <= n <= len(ids) for n in requested)):
        raise HTTPException(409, "Reopen the selected lesson")
    wanted = [ids[n-1] for n in requested]
    if len(set(wanted)) != len(wanted):
        raise HTTPException(409, "Reopen the selected lesson")
    return await _read_batch(client, key, wanted, 4 * 1024**2, revalidate)


async def _read_batch(client, key, wanted, remaining, revalidate):
    # A generated lesson can carry large embedded diagrams. Split only a
    # size refusal, never an authorization error or a change of edition.
    try:
        value = await metadata(client, "/api/stages/"+segment(key)+"/scenes", {"ids": ",".join(wanted)})
    except MetadataLimit:
        if len(wanted) == 1:
            raise HTTPException(413, "This scene exceeds the local indexing budget") from None
        cut = len(wanted)//2
        if revalidate:
            await revalidate()
        left = await _read_batch(client, key, wanted[:cut], remaining, revalidate)
        if revalidate:
            await revalidate()
        return left + await _read_batch(client, key, wanted[cut:], remaining - _size(left), revalidate)
    rows = objects(value.get("scenes"))
    if (len(rows) != len(wanted) or any(row.get("stageId") != key or row.get("id") not in wanted for row in rows)
            or len({row["id"] for row in rows}) != len(wanted)):
        raise HTTPException(409, "The selected lesson changed. Reopen it")
    by_id = {row["id"]: row for row in rows}
    result = [project(by_id[sid]) for sid in wanted]
    if _size(result) > remaining:
        raise HTTPException(413, "Select a smaller range of lesson scenes")
    return result


def _size(rows):
    return sum(len(row["body"].encode()) + len(row["heading"].encode()) for row in rows)
