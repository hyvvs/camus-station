"""Exercise both native destinations against the same explicitly selected PDFs."""
import hashlib
import json

from check_document_jobs import book


def check_evidence(request, csrf, chat, stage):
    base = "/gateway/study-context/materials"
    status, data = request("GET", base)
    assert status == 200
    saved = json.loads(data)
    body = dict(revision=saved["revision"], context=saved["materials"]["context"],
                selection=saved["materials"]["selection"])

    def post(path, value, expected=200):
        status, result = request("POST", base+path, json.dumps(value).encode(), {"X-CSRF-Token":csrf})
        assert status == expected, (path, status, expected)
        if status != 200:
            assert b"quote" not in result and b"telescope" not in result
        return json.loads(result)

    sources = post("/capture", body)["sources"]
    sha = hashlib.sha256(book()).hexdigest()
    tutor = dict(reference=dict(engine="tutor",kind="conversation",id=chat), workspace=body["context"]["reference"])
    lesson = dict(reference=dict(engine="classroom",kind="stage",id=stage), workspace=None)

    def call(index, action, options, expected=200):
        source = sources[index]
        doc = dict(sourceId=source["sourceId"],versionId=source["versionId"],options=options)
        return post("/evidence/"+action, dict(body,document=doc), expected)

    def exercise():
        opened = []
        # First use the Classroom file in Chat, then the Chat file in Classroom.
        for index, recipient, mode in [(1,tutor,"sources-only"),(0,lesson,"allow-outside")]:
            def scope(last):
                opts = dict(sha256=sha, first=21, last=last, recipient=recipient, mode=mode)
                return dict(opts, scope=call(index, "open", opts)["scope"])

            limited = scope(22)
            query = dict(limited, query="telescope")
            results = call(index,"search",query)
            assert not results["hits"] and results["complete"]
            call(index,"search",dict(query,last=23),409)
            call(index,"search",dict(query,recipient=lesson if index else tutor),409)
            call(1-index,"search",query,409)
            allowed = scope(23)
            result = call(index,"search",dict(allowed,query="telescope"))
            assert result["mode"] == mode and result["recipient"] == recipient
            hit, = result["hits"]
            assert hit["page"] == 23 and "crimson telescope" in hit["quote"]
            assert set(hit) == {"page","start","quote","citationId"}
            proof = dict(allowed,citation=hit)
            assert call(index,"verify",proof)["citation"] == hit
            call(index,"verify",dict(limited,citation=hit),409)
            call(index,"verify",dict(allowed,citation=dict(hit,quote="invented")),409)
            turn = {k:v for k,v in proof.items() if k != "scope"}
            turn["question"] = "Which instrument?"
            review = call(index,"review",turn)
            assert review["model"] == "study-a"
            confirmed = dict(turn,scope=review["scope"])
            call(index,"generate",dict(confirmed,question="Different question"),409)
            call(index,"generate",dict(confirmed,scope=proof["scope"]),409)
            delivery = call(index,"generate",confirmed)
            answer = delivery["answer"]
            assert delivery["citation"] == hit and answer["excerpt"] == "The crimson telescope."
            assert ("gap" in answer) == (recipient == lesson)
            assert ("outsideExplanation" in answer) == (mode == "allow-outside")
            call(index,"generate",confirmed,409)
            opened.append((index,proof))
        for (index, proof), (_, other) in zip(opened, reversed(opened)):
            call(index,"verify",dict(proof,citation=other["citation"]),409)
        assert json.loads(request("GET",base)[1]) == saved
        return opened

    before = exercise()

    def after_restart():
        for index, proof in before:
            call(index,"verify",proof,409)
        after = exercise()
        assert [p["citation"] for _,p in before] == [p["citation"] for _,p in after]
        print("Scoped excerpts in Chat and Classroom, exact boundaries and explicit recapture passed",flush=True)
    return after_restart
