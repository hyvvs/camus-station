"""Cross-engine PDF indexing and citation acceptance on disposable accounts."""


def book(*, outline=False):
    # Build a small deterministic, multi-page PDF without adding dependencies.
    pages = 25
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [" + " ".join(f"{i*2+4} 0 R" for i in range(pages)) + f"] /Count {pages} >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for i in range(pages):
        text = f"Page {i+1} on celestial mechanics." + (" The crimson telescope." if i == 22 else "")
        if outline and i == 22:
            text += " See Section 4.2."
        stream = f"BT /F1 14 Tf 50 750 Td ({text}) Tj ET"
        objects += [
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources "
            f"<< /Font << /F1 3 0 R >> >> /Contents {i*2+5} 0 R >>",
            f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream",
        ]
    if outline:
        root = len(objects)+1
        dest = 20*2+4  # First page inside the 21..25 selection.
        objects[0] = f"<< /Type /Catalog /Pages 2 0 R /Outlines {root} 0 R >>"
        objects += [
            f"<< /Type /Outlines /First {root+1} 0 R /Last {root+1} 0 R /Count 1 >>",
            f"<< /Title (Section 4.2: Calibration) /Parent {root} 0 R /Dest [{dest} 0 R /Fit] >>",
        ]
    pdf = "%PDF-1.4\n"
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(pdf))
        pdf += f"{i} 0 obj\n{obj}\nendobj\n"
    size, start = len(objects)+1, len(pdf)
    pdf += f"xref\n0 {size}\n0000000000 65535 f \n"
    pdf += "".join(f"{offset:010d} 00000 n \n" for offset in offsets)
    return (pdf + f"trailer\n<< /Size {size} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n").encode()


def before_restart(post, body, rows, sha):
    base = "/gateway/study-context/materials/documents/"

    def payload(index, **options):
        row = rows[index]
        return dict(body, document=dict(sourceId=row["sourceId"], versionId=row["versionId"], options=options))

    def call(i, action, **options):
        if action not in ("status", "prepare"):
            options["sha256"] = sha
        return post(base+action, payload(i, **options))

    assert call(0, "status")["state"] == "unprepared"
    for i in (0, 1, 3):
        print("Checking original PDF access for", rows[i]["reference"]["engine"], flush=True)
        queued = call(i, "prepare")
        assert queued["sha256"] == sha and queued["total"] == 25
        partial = call(i, "step", cursor=0, first=21)
        assert partial["searchable"] == 5 and partial["state"] == "partial"
        assert partial == call(i, "step", cursor=0) == call(i, "prepare")
        assert call(i, "search", query="telescope", last=22)["hits"] == []
    assert call(2, "status")["state"] == "unprepared"
    hit = call(0, "search", query="telescope")["hits"][0]
    other = call(1, "search", query="telescope")["hits"][0]
    reading = call(3, "search", query="telescope")["hits"][0]
    assert hit["page"] == 23 and len({row["citationId"] for row in (hit,other,reading)}) == 3
    assert call(1, "cancel", cursor=5)["needsOriginal"]

    def after_restart():
        assert call(1, "status")["state"] == "canceled"
        assert call(1, "prepare")["searchable"] == 5
        assert call(1, "resume", cursor=6)["searchable"] == 17
        assert call(0, "status")["pending"] == 20
        assert call(0, "step", cursor=5)["searchable"] == 17
        assert call(0, "step", cursor=17)["state"] == "ready"
        for index, citation in ((0, hit), (1, other), (3, reading)):
            opts = {k:citation[k] for k in ("citationId", "first", "last", "page", "quote", "start")}
            opened = call(index, "verify", **opts)
            assert opened["citation"] == citation and "crimson telescope" in opened["text"]
        assert call(0, "search", query="telescope")["coverage"]["complete"]
        assert not call(1, "search", query="telescope")["coverage"]["complete"]
        return base+"search", payload(0, sha256=sha, query="telescope")
    return after_restart
