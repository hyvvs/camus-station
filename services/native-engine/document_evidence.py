"""Bounded lexical evidence from native page checkpoints. No model dispatch."""
import hashlib
import json
import re
import sqlite3
import time

from document_index import Refused, bounds

STRIDE = 256  # At most 141 passages per page under the page/segment budgets.

# An EPUB chapter may be much longer than one page. Leave existing
# PDF row ids untouched. At 2 MiB and a minimum 700-character split
# this leaves headroom even for an unbroken chapter of ASCII text.
UNIT_STRIDE = 4096


def stride(job):
    return UNIT_STRIDE if job["stamp"] == "native" or job["stamp"].startswith("units:") else STRIDE


def digest(value):
    return hashlib.sha256(json.dumps(value, separators=(",", ":")).encode()).hexdigest()


def citation(db, job, scope, first, last, page, start, quote):
    meta = db.execute("SELECT * FROM pages WHERE page=?", (page,)).fetchone()
    if not meta or meta["state"] != "ready" or not first <= page <= last:
        raise Refused(409)
    end = start + len(quote)
    identity = digest([scope, job["sha"], first, last, page, meta["fingerprint"], start, end, quote])
    return dict(citationId=identity, page=page, pageIndex=page-1, label=meta["label"],
                heading=meta["heading"], method=meta["method"], first=first, last=last,
                start=start, end=end, quote=quote, pageSha256=meta["fingerprint"])


# Explicit references use the last component only. A parent title repeated
# in a nested heading is not a second destination. Never assign chapter
# numbers by position or confuse 4, 4.1 and 4.10.
REFERENCE = re.compile(r"\b(chapter|section|part|appendix)[ \t]+"
                       r"([1-9][0-9]{0,5}(?:\.[0-9]{1,5}){0,5}|[a-z])"
                       r"(?![\w/]|[.\u2013\u2014-][0-9])", re.I)


DIRECTED = re.compile(r"\b(?:see(?: also)?|refer to|in|compare(?: with)?|from|as in|turn to)\s+"
                      + REFERENCE.pattern, re.I)


def heading_key(value):
    return " ".join(folded(value).split())


def chapter_numbers(text):
    """Normalize structural labels only, leaving the verified quote untouched."""
    text = re.sub(r"第\s*([1-9]\d{0,5})\s*章",r" Chapter \1 ",text)
    return re.sub(r"\b(?:chapitres?|cap[ií]tulos?|kapitel)\s+(?=\d)", "Chapter ", text, flags=re.I)


def reference(match):
    if not match:
        return None
    kind, number = match.groups()
    if number.isalpha() and kind.lower() != "appendix":
        return None
    return kind.title() + " " + number.upper()


def outline_links(db, job, first, last, *, query=None, text=None, exclude=()):
    """Return bounded navigation targets only. Each click reopens a scoped original."""
    if query is None:
        requested = {}
        for match in DIRECTED.finditer(text):
            key = reference(match)
            if key:
                requested.setdefault(key, set())
                if len(requested) == 16:
                    break
        if not requested:
            return []
    else:
        needle = heading_key(query)
        if not needle:
            return []
    found = {}
    for number, path in json.loads(job["outline"]):
        if query is not None and not first <= number <= last:
            continue
        title = path.rsplit(" / ", 1)[-1].strip()
        match = REFERENCE.match(chapter_numbers(title).strip())
        key = None if note_chapter(path) else reference(match)
        if query is None:
            if key in requested:
                requested[key].add(number)
        else:
            names = [title]
            if key:
                names.extend([key, chapter_numbers(title).strip()[match.end():].lstrip(" .:–—-")])
            if any(needle == heading_key(v) for v in names):
                found.setdefault(number, title)
    if query is None:
        for key, pages in requested.items():
            if len(pages) == 1:
                found.setdefault(next(iter(pages)), key)
    links = []
    for number, label in found.items():
        if first <= number <= last and number not in exclude and db.execute(
                "SELECT 1 FROM pages WHERE page=? AND state='ready'", (number,)).fetchone():
            links.append(dict(page=number, label=label, kind="heading"))
            if len(links) == 4:
                break
    return links


def printed_target(db, label, first, last, *, physical=False):
    """A clipped grant cannot make duplicate printed numbers unique."""
    # Consult only label/readiness metadata for ambiguity. The target and
    # every page of text we open still have to belong to the selection.
    if db.execute("SELECT 1 FROM pages WHERE state!='ready' LIMIT 1").fetchone():
        return None
    rows = db.execute("SELECT page FROM pages WHERE label=? LIMIT 2",(label,)).fetchall()
    if rows:
        number = rows[0][0] if len(rows)==1 else None
    elif physical and not db.execute("SELECT 1 FROM pages WHERE label!='' LIMIT 1").fetchone():
        number = int(label)
    else:
        return None
    return number if number and first<=number<=last else None


def context_pages(db, job, number, first, last, text):
    # Return locators only. Fetching any text requires a fresh authorized read.
    adjacent = [row[0] for row in db.execute(
        "SELECT page FROM pages WHERE page IN (?,?) AND page BETWEEN ? AND ? AND state='ready' ORDER BY page",
        (number-1, number+1, first, last))]
    links = []
    if stride(job) == STRIDE:
        # Page mentions are navigation hints, never evidence for a claim.
        # Avoid guessing printed numbering when labels are missing or ambiguous.
        seen = set()
        for match in re.finditer(r"\b(?:page|p\.)\s*([1-9]\d{0,6})\b", text, re.I):
            label = match[1]
            if label in seen:
                continue
            seen.add(label)
            target = printed_target(db,label,first,last,physical=True)
            if target and target != number and target not in adjacent:
                links.append(dict(page=target, label=label))
            if len(links) == 4 or len(seen) == 16:
                break
    if len(links) < 4:
        excluded = {number, *adjacent, *(link["page"] for link in links)}
        links.extend(outline_links(db, job, first, last, text=text, exclude=excluded)[:4-len(links)])
    return dict(adjacent=adjacent, mentions=links)


def local_span(job, page, first, last):
    """Stop at the closest indexed heading, even when its label repeats."""
    from bisect import bisect_right
    starts = sorted({n for n,_ in json.loads(job["outline"])})
    if not starts and stride(job) != STRIDE:
        # Unstructured units may be independent notes or recordings.
        return page, page
    i = bisect_right(starts, page)
    lo = max(first, starts[i-1]) if i else first
    hi = min(last, starts[i]-1) if i < len(starts) else last
    return lo, hi


def reading_links(db, job, page, first, last, quote, adjacent):
    # This is a one-hop menu for a verified quotation. An explicit link
    # may leave the current section, unlike automatic neighboring context.
    lo, hi = local_span(job, page, first, last)
    near = [dict(page=n, kind="previous" if n < page else "next")
            for n in adjacent if lo <= n <= hi]
    explicit = outline_links(db,job,first,last,text=quote,exclude={page})
    return near + explicit


def checked_text(db, job, number):
    row = db.execute("SELECT * FROM pages WHERE page=?", (number,)).fetchone()
    if not row or row["state"] != "ready":
        raise Refused(409)
    base = number * stride(job)
    parts = db.execute("SELECT rowid, page, offset, body FROM passages WHERE rowid BETWEEN ? AND ? ORDER BY rowid",
                       (base, base + stride(job) - 1))
    bodies, end = [], 0
    for rid, page, offset, body in parts:
        if (rid != base + len(bodies) or page != number or offset != end
                or not isinstance(body, str) or not 0 < len(body) <= 1400):
            raise Refused(410)
        bodies.append(body)
        end += len(body)
    text = "".join(bodies)
    if not text or hashlib.sha256(text.encode()).hexdigest() != row["fingerprint"]:
        raise Refused(410)
    return row, text


def check_hits(db, job, hits):
    for hit in hits:
        _, text = checked_text(db, job, hit["page"])
        if text[hit["start"]:hit["end"]] != hit["quote"]:
            raise Refused(410)


_SUPER = "⁰¹²³⁴⁵⁶⁷⁸⁹"
_MARK = re.compile(r"\[([1-9]\d{0,3})\]|(["+_SUPER+r"]{1,4})(?!["+_SUPER+r"])")
_NOTE = re.compile(r"^[ \t]*(?:\[(\d{1,4})\]|(["+_SUPER+r"]{1,4})|(?:footnote|note) +(\d{1,4})[.:])"
                   r"[ \t]+(?=\S)", re.I|re.M)


def note_number(match):
    return next(s for s in match.groups() if s).translate(str.maketrans(_SUPER,"0123456789"))


def note_references(quote):
    refs = set()
    for m in _MARK.finditer(quote):
        before = quote[:m.start()].rstrip()
        if not before or (m[2] and (before[-1].isdigit() or len(before.split()[-1])==1)):
            continue  # a definition, or a likely math exponent
        refs.add(note_number(m))
    return refs


def definitions(text, refs, after, pattern=_NOTE):
    """Retain invalid keys as well. Never substitute another page for a bad local note."""
    rows = list(pattern.finditer(text))
    spans = {}
    for i,m in enumerate(rows):
        key = note_number(m)
        if key not in refs:
            continue
        if key in spans or m.start()<after:
            spans[key] = None
            continue
        spans[key] = None
        stop = rows[i+1].start() if i+1<len(rows) else len(text)
        paragraph = re.search(r"\n[ \t]*\n",text[m.end():stop])
        if paragraph:
            stop = m.end()+paragraph.start()
        note = text[m.start():stop].strip()
        if 0 < len(note) <= 1400 and note.endswith((".", "!", "?", "。", "！", "？", "”", '"', ")")):
            offset = text.index(note,m.start(),stop)
            spans[key] = (offset,offset+len(note))
    return spans


def footnotes(text, start, quote):
    refs = note_references(quote)
    spans = definitions(text,refs,start+len(quote)) if 0<len(refs)<=4 else {}
    found = sorted(span for span in spans.values() if span)
    return found,len(refs)-len(found)


# Bare numbered list items are eligible only in a clearly labelled notes
# section. Elsewhere they could be exercise numbers or bibliographic entries.
_NUMBERED = re.compile(_NOTE.pattern+r"|^[ \t]*(\d{1,4})[.)][ \t]+(?=\S)",re.I|re.M)
_NOTES = r"(?:endnotes?|footnotes?|notes?|notas?(?: al pie)?|notes? de fin|endnoten|尾注|注释)"
_PREVIOUS = re.compile(r"(?:footnotes?|notes?) (?:continued )?from (?:the )?previous page[.:]?",re.I)
_PAGE_NOTES = re.compile(_NOTES+r" (?:on|for|from|to) (?:page|p\.) (\d{1,6})[.:]?",re.I)
_CHAPTER_NOTES = re.compile(_NOTES+r"(?:\s+(?:(?:to|for|on|del|du|de|do|zu) )?| / |[:–—-] *)"
                            r"chapter (\d{1,6})[.:]?",re.I)


def note_title(value):
    return chapter_numbers(" ".join(value.strip().split())).strip()


def note_chapter(path):
    title = note_title(path)
    match = _CHAPTER_NOTES.fullmatch(title) or re.fullmatch(r"Chapter (\d{1,6}) (?:尾注|注释)[.:]?",title,re.I)
    return int(match[1]) if match else None


def distant_notes(db,job,first,last,page,refs):
    """Read only explicitly attributable definitions inside this selection.

    No number-only jump to another unit. Limit complete notes sections to
    eight ready units and 256 KiB of text, and fail closed on ambiguity.
    """
    outline = json.loads(job["outline"])
    if stride(job)!=STRIDE and not outline:
        return {}
    origin = next((title for n,title in reversed(outline) if n<=page),"")
    chapters = set()
    for part in origin.split(" / "):
        marker = REFERENCE.match(note_title(part))
        if marker and marker[1].lower()=="chapter" and marker[2].isdecimal():
            chapters.add(int(marker[2]))
    chapter = next(iter(chapters)) if len(chapters)==1 else None
    if chapter:
        # Distinguish identically numbered chapters in separate parts.
        title = re.compile(rf"chapter {chapter}\b",re.I)
        if sum(bool(title.match(note_title(path.split(" / ")[-1]))) and not note_chapter(path)
               for _,path in outline)!=1:
            chapter = None

    # Repeated chapter note blocks remain ambiguous even when only one
    # falls in this grant. Do not fetch a second block to disambiguate.
    if chapter and sum(note_chapter(path)==chapter for _,path in outline)>1:
        return {}
    blocks = []
    for i,(start,path) in enumerate(outline):
        if not page < start <= last:
            continue
        if (chapter and note_chapter(path)==chapter) or re.fullmatch(_NOTES,note_title(path),re.I):
            stop = outline[i+1][0]-1 if i+1<len(outline) else job["total"]
            if stop<start or stop>last or stop-start>=8:
                return {}
            blocks.append((start,stop,path))
    if sum(hi-lo+1 for lo,hi,_ in blocks)>8:
        return {}
    destinations = {n:path for lo,hi,path in blocks for n in range(lo,hi+1)}
    if page<last and stride(job)==STRIDE:
        neighbor = next((name for n,name in reversed(outline) if n<=page+1),"")
        if note_chapter(neighbor) in (None,chapter):
            destinations.setdefault(page+1,"")
    remaining = 256*1024
    found = {}
    detached = set()
    for n,path in sorted(destinations.items()):
        if not db.execute("SELECT 1 FROM pages WHERE page=? AND state='ready'",(n,)).fetchone():
            if path:
                return {}
            continue
        _,body = checked_text(db,job,n)
        remaining -= len(body.encode())
        if remaining<0:
            return {}
        first_line = note_title(body.lstrip().split("\n",1)[0])
        # A printed scope change can invalidate the rest of a bookmarked
        # block. Never resume its old numbering on an unlabelled next page.
        declared = note_chapter(path)
        printed = note_chapter(first_line)
        heading = re.fullmatch(r"Chapter (\d{1,6})[.:]?",first_line,re.I)
        if heading and path:
            printed = int(heading[1])
        if declared and printed and declared!=printed:
            return {}
        previous = _PREVIOUS.fullmatch(first_line)
        page_label = _PAGE_NOTES.fullmatch(first_line)
        if page_label or previous:
            if path:
                detached.add(path)
            if page_label:
                relevant = printed_target(db,page_label[1],first,last)==page
            else:
                relevant = n==page+1
        elif printed:
            relevant = printed==chapter
        else:
            relevant = bool(declared and declared==chapter and path not in detached)
        # Multiple scopes on one page make a detached number unreliable.
        if any(note_chapter(line) or _PAGE_NOTES.fullmatch(note_title(line)) or
               _PREVIOUS.fullmatch(note_title(line)) or
               re.fullmatch(r"Chapter \d+[.:]?",note_title(line),re.I)
               for line in body.strip().splitlines()[1:]):
            if relevant or declared:
                return {}
            continue
        if not relevant:
            continue
        for key,span in definitions(body,refs,0,_NUMBERED).items():
            found[key] = (n,*span) if span and key not in found else None
    return {k:v for k,v in found.items() if v}


_CONTINUED = re.compile(r"^[ \t]*(?:footnote|note) +(\d{1,4}) +"
                        r"(?:\(continued\)|continued(?: from (?:the )?previous page)?)[.:]?[ \t]+(?=\S)",
                        re.I|re.M)


def split_note(db,job,page,body,after,local,last):
    """Only join a dangling final note to an explicitly numbered continuation."""
    if page>=last or stride(job)!=STRIDE or None not in local.values():
        return
    markers = list(_NOTE.finditer(body))
    if not markers:
        return
    tail = markers[-1]
    key = note_number(tail)
    if (key not in local or local[key] or tail.start()<after or
            any(note_number(m)==key for m in markers[:-1])):
        return
    fragment = body[tail.start():].strip()
    if len(fragment)>1400 or re.search(r"\n[ \t]*\n",fragment):
        return
    if not db.execute("SELECT 1 FROM pages WHERE page=? AND state='ready'",(page+1,)).fetchone():
        return
    _,following = checked_text(db,job,page+1)
    first = _CONTINUED.search(following)
    if not first or following[:first.start()].strip() or first[1]!=key:
        return
    # Another definition or continuation on this page is ambiguous.
    if _NOTE.search(following) or _CONTINUED.search(following,first.end()):
        return
    rest = definitions(following,{key},0,_CONTINUED).get(key)
    if rest:
        start = body.index(fragment,tail.start())
        return (page,start,start+len(fragment)),(page+1,*rest)


def note_locations(db, job, page, body, start, quote, bounds):
    keys = note_references(quote)
    if not 0<len(keys)<=4:
        return [],len(keys)
    local = definitions(body,keys,start+len(quote))
    locations = [(page,*span) for span in local.values() if span]
    if bounds and keys-local.keys():
        distant = distant_notes(db,job,*bounds,page,keys-local.keys())
        locations.extend(distant.values())
    missing = len(keys)-len(locations)
    if bounds and missing and len(locations)<=2:
        split = split_note(db,job,page,body,start+len(quote),local,bounds[1])
        if split:
            locations.extend(split)
            missing -= 1
    return sorted(locations),missing


def read_page(db, job, scope, first, last, options):
    number = options["page"]
    if not first <= number <= last:
        raise Refused(416)
    row, text = checked_text(db, job, number)
    result = dict(page=number, pageIndex=number-1, text=text, label=row["label"],
                  heading=row["heading"], method=row["method"],
                  **context_pages(db, job, number, first, last, text))
    if "citationId" in options:
        start, quote = options["start"], options["quote"]
        hit = citation(db, job, scope, first, last, number, start, quote)
        if hit["citationId"] != options["citationId"] or text[start:hit["end"]] != quote:
            raise Refused(409)
        result["citation"] = hit
        limits = None
        if "query" in options:
            plan = ChapterQuery(job,first,last,options["query"].strip())
            limits = next((b for b in plan.ranges if b[0]<=number<=b[1]),None)
            if not limits:
                raise Refused(409)
        spans, missing = note_locations(db,job,number,text,start,quote,limits)
        if spans or missing:
            result["noteSpans"] = [[a,b] for p,a,b in spans if p==number]
            result["noteTargets"] = [list(span) for span in spans if span[0]!=number]
            result["unresolvedNotes"] = missing
        result["reading"] = reading_links(db, job, number, first, last, quote, result["adjacent"])
    return result


def bands(job, first, last):
    """Window the requested range only, using outline boundaries when possible."""
    size = last - first + 1
    if size <= 8:
        return [first]
    chapters = sorted({first} | {n for n, _ in json.loads(job["outline"]) if first < n <= last})
    # Sparse or clipped outlines shouldn't bias retrieval towards front matter.
    if len(chapters) >= 8 and max(b-a for a, b in zip(chapters, chapters[1:]+[last+1])) <= size/3:
        return [chapters[i*len(chapters)//8] for i in range(8)]
    return [first + i*size//8 for i in range(8)]


def spread(ranked, starts):
    """Retain the best match, then one per region before filling by score."""
    from bisect import bisect_right
    regions, pages = set(), set()
    leaders, extras = [], []
    for item in ranked:
        number = item["page"]
        if number in pages:
            continue
        pages.add(number)
        group = bisect_right(starts, number)
        (extras if group in regions else leaders).append(item)
        regions.add(group)
    return (leaders + extras)[:8]


def across_boundary(db, match, low, high, deadline):
    # FTS rows never overlap so offsets can reconstruct a unit exactly.
    # Recover quoted phrases straddling a split without joining two pages.
    terms = re.findall(r"[^\W_]+", match)
    if len(terms) < 2:
        return
    phrase = re.compile(r"(?<![^\W_])" + r"[\W_]+".join(terms) + r"(?![^\W_])", re.I)
    rows = db.execute("""
        SELECT a.page, a.offset, a.body, b.body AS following
        FROM passages a JOIN passages b ON b.rowid=a.rowid+1 AND b.page=a.page
        WHERE a.body MATCH ? AND a.rowid BETWEEN ? AND ? ORDER BY a.rowid
    """, ('"' + terms[0] + '"', low, high-1))
    for row in rows:
        if time.monotonic() > deadline:
            raise Refused(503)
        body, cut = row["body"] + row["following"], len(row["body"])
        for found in phrase.finditer(body):
            if found.start() < cut < found.end() and found.end()-found.start() <= 1400:
                offset = max(0, found.end()-1400, found.start()-240)
                yield dict(page=row["page"], offset=row["offset"]+offset,
                           body=body[offset:offset+1400], score=0)
                break


# unicode61 treats an entire unspaced paragraph as one token and splits
# some scripts at vowel signs. Match a temporary view, never rewrite offsets.
SCRIPT = re.compile(r"[\u0590-\u0eff\u1000-\u109f\u1780-\u17ff\u3040-\u30ff"
                    r"\u3400-\u9fff\uac00-\ud7af\ufb1d-\ufeff\U00020000-\U000323af]")
OPTIONAL_MARKS = re.compile(r"[\u0591-\u05bd\u05bf\u05c1\u05c2\u05c4\u05c5\u05c7"
                            r"\u0640\u064b-\u0652\u0670]")


def folded(value):
    import unicodedata
    value = unicodedata.normalize("NFKC", value).casefold()
    return OPTIONAL_MARKS.sub("", value)


def terms(value):
    """Keep combining vowels with their base, including in a mixed query."""
    import unicodedata
    value = folded(value)
    return "".join(ch if ch.isalnum() or unicodedata.category(ch).startswith("M")
                   else " " for ch in value).split()


def script_rows(db, low, high, needles, deadline, *, reverse=False, limit=96):
    # Seek only inside the authorized interval. A small overlapping window
    # covers terms split across two chunks of the same original unit.
    order = "DESC" if reverse else "ASC"
    rows = db.execute("SELECT rowid, page, offset, body FROM passages "
                      f"WHERE rowid BETWEEN ? AND ? ORDER BY rowid {order}", (low, high))
    previous = None
    for row in rows:
        if time.monotonic() > deadline:
            raise Refused(503)
        parts = [(row["offset"],row["body"])]
        if previous is not None and previous["page"] == row["page"]:
            a,b = (row,previous) if reverse else (previous,row)
            if a["offset"] + len(a["body"]) == b["offset"]:
                cut = max(0,len(a["body"])-700)
                parts.append((a["offset"]+cut,a["body"][cut:]+b["body"][:700]))
        previous = row
        for offset,body in parts:
            view = " ".join(folded(body).split())
            found = sum(needle in view for needle in needles)
            if found:
                yield dict(rowid=row["rowid"],page=row["page"],offset=offset,body=body,score=-found)
                limit -= 1
                if not limit:
                    return
                break


CHAPTER_LIST = re.compile(
    r"\b(chapter|section|part)s?\s+([1-9]\d{0,5}(?:(?:\s*(?:,|[-–—])\s*|\s+(?:and|y|et|und|e|to|through|hasta|bis|à)\s+)"
    r"[1-9]\d{0,5})*)(?![\w/]|[.]\d)", re.I)


def expand_references(match):
    """Expand only small integer lists. Decimal section labels are already atomic."""
    kind, sequence = match.groups()
    parts = re.split(r"(\D+)", sequence)
    numbers = [int(parts[0])]
    for separator, token in zip(parts[1::2], parts[2::2]):
        end = int(token)
        if separator.strip().lower() in {"-", "–", "—", "through", "to", "hasta", "bis", "à"}:
            if not numbers[-1] < end < numbers[-1]+8:
                raise Refused(400)
            numbers.extend(range(numbers[-1]+1,end+1))
        else:
            numbers.append(end)
        if len(numbers) > 8:
            raise Refused(400)
    return " ".join(f"{kind} {n}" for n in numbers)


class ChapterQuery:
    """Intersect named chapters with the grant. Use title words for ranking only."""

    def __init__(self, job, first, last, query):
        self.ranges = [(first,last)]
        self.focus = []
        self.body = query
        self.named = False
        if query.startswith('"') and query.endswith('"'):
            return
        from document_overview import FRAME

        outline = json.loads(job["outline"])
        query = CHAPTER_LIST.sub(expand_references, chapter_numbers(query))
        names = {reference(m) for m in REFERENCE.finditer(query)} - {None}
        self.named = bool(names)
        if names:
            self.body = REFERENCE.sub(lambda m: " " if reference(m) else m[0], query)
            # Distinct chapter numbers are alternatives. A named section
            # within a named chapter must satisfy both, even if the same
            # section number occurs elsewhere. Do not guess missing numbers.
            scopes = {}
            for name in sorted(names):
                scopes.setdefault(name.split()[0], []).append(name)
            if len(names) > 8:
                self.ranges = []
                return
            for kind in ("part","chapter","appendix","section"):
                group = scopes.get(kind.title())
                if not group:
                    continue
                choices = []
                for key in group:
                    targets = []
                    for i,(start,path) in enumerate(outline):
                        if note_chapter(path):
                            continue
                        if reference(REFERENCE.match(chapter_numbers(path.rsplit(" / ",1)[-1]).strip())) != key:
                            continue
                        # Parent scope includes children until the next peer.
                        end = last
                        for j in range(i+1,len(outline)):
                            number, child = outline[j]
                            if number > last:
                                break
                            if not child.startswith(path + " / "):
                                end = number-1
                                break
                        targets.extend((max(lo,start),min(hi,end)) for lo,hi in self.ranges
                                       if max(lo,start) <= min(hi,end))
                    if len(targets) != 1:
                        self.ranges = []
                        return
                    choices.extend(targets)
                self.ranges = sorted(choices)

        keywords = set(terms(self.body)) - FRAME
        if len(keywords) < 2:
            return
        focus = []
        for i,(start,path) in enumerate(outline):
            end = outline[i+1][0]-1 if i+1 < len(outline) else last
            for low,high in self.ranges:
                lo, hi = max(start,low), min(end,high)
                if lo > hi:
                    continue
                words = keywords.intersection(terms(path))
                if words and words != keywords:
                    focus.append((lo, hi, words, keywords - words))
        self.focus = sorted(focus, key=lambda span: -len(span[2]))[:8]

    def bands(self, job, first, last):
        if len(self.ranges) > 1:
            return [lo for lo,_ in self.ranges]
        if self.ranges:
            return bands(job,*self.ranges[0])
        return [first]

    def weight(self, number, text):
        for lo,hi,shared,rest in self.focus:
            if lo <= number <= hi:
                words = set(terms(text))
                # The body has to address a separate part of the question.
                # A chapter title or running header alone is never evidence.
                if rest & words:
                    return len(shared) + len(rest & words)
        return 0


def search(db, job, scope, first, last, query, plan=None):
    # No user query syntax crosses the FTS boundary. Quotes request a phrase.
    plan = plan or ChapterQuery(job, first, last, query)
    quoted = query.startswith('"') and query.endswith('"')
    words = list(dict.fromkeys(terms(query) if SCRIPT.search(query) else re.findall(r"[^\W_]+",query)))
    if not words or len(words) > 40:
        raise Refused(400)
    if plan.named:
        from document_overview import FRAME
        words = sorted(set(terms(plan.body)) - FRAME)
    starts = plan.bands(job, first, last)
    candidates = []
    deadline = time.monotonic() + 4

    def gather(begin, end, tokens):
        if not tokens:
            return
        low, high = begin*stride(job), (end+1)*stride(job)-1
        complex_script = any(SCRIPT.search(term) for term in tokens)
        if complex_script:
            needles = [" ".join(folded(query[1:-1]).split())] if quoted else tokens
            rows = script_rows(db,low,high,needles,deadline)
        else:
            match = " OR ".join(f'"{term}"' for term in tokens)
            if quoted:
                match = '"' + " ".join(re.findall(r"[^\W_]+",query)) + '"'
            rows = db.execute("""
                SELECT body, page, offset, bm25(passages) AS score FROM passages
                WHERE passages MATCH ? AND rowid BETWEEN ? AND ?
                ORDER BY score, rowid LIMIT 96
            """, (match,low,high))
        used = set()
        crossing = across_boundary(db,match,low,high,deadline) if quoted and not complex_script else ()
        for group in (rows,crossing):
            if len(used) >= 8:
                break
            for row in group:
                if not begin <= row["page"] <= end:
                    raise Refused(410)
                if row["page"] in used:
                    continue
                candidates.append(row)
                used.add(row["page"])
                if len(used) == 8:
                    break

    db.set_progress_handler(lambda: int(time.monotonic() > deadline), 5000)
    try:
        # Seek inside the chapter as well as across the whole selection.
        # Otherwise repeated terms can fill the window before ranking.
        for begin,end,_,rest in plan.focus:
            gather(begin,end,sorted(rest))
        for lo,hi in plan.ranges:
            for begin, end in zip(starts, starts[1:]+[last+1]):
                if max(begin,lo) <= min(end-1,hi):
                    gather(max(begin,lo),min(end-1,hi),words)
        ranked = sorted(candidates, key=lambda row: (-plan.weight(row["page"],row["body"]),
                                                      row["score"],row["page"],row["offset"]))
        hits = [citation(db, job, scope, first, last, row["page"], row["offset"], row["body"])
                for row in spread(ranked, starts)]
        ready = db.execute("SELECT count(*) FROM pages WHERE state='ready' AND page BETWEEN ? AND ?",
                           (first, last)).fetchone()[0]
        # A heading match opens the original. It is never a quotation,
        # embedding, or model input, even when there are no body hits.
        contents = [] if quoted else outline_links(db, job, first, last, query=query)
        return dict(hits=hits, contents=contents, retrieval="page-keywords",
                    coverage=dict(first=first, last=last, searchable=ready, complete=ready == last-first+1))
    except sqlite3.OperationalError as error:
        if getattr(error, "sqlite_errorcode", None) == sqlite3.SQLITE_INTERRUPT:
            raise Refused(503) from None
        raise
    finally:
        db.set_progress_handler(None, 0)


def evidence(db, job, scope, action, options):
    first, last = bounds(job, options)
    if action in {"search", "overview"}:
        from document_overview import overview
        retrieve = overview if action == "overview" else search
        result = retrieve(db, job, scope, first, last, options["query"].strip())
        if action == "search":  # overview already reopens each original to restore sentence boundaries
            check_hits(db, job, result["hits"])
        return result
    return read_page(db, job, scope, first, last, options)
