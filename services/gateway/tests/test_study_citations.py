"""Round trips on the real authenticated endpoints with private synthetic sources."""
import json
import re
import unittest

import httpx
from unittest.mock import patch

import test_chat_collection as chat
import test_source_comparison as paired
from test_knowledge_document import register_second_source


class TranscriptLabel(unittest.TestCase):
    def test_printed_location_retains_distinct_page_labels_without_duplicates(self):
        from study_trace import label
        value = dict(item={},page=dict(page=3,label="3"),start=12)
        self.assertEqual(label(value,printing=True),"Unit 3 · Character 13")
        value["page"]["label"] = "iii"
        self.assertEqual(label(value,printing=True),"Unit 3 · iii · Character 13")

    def test_long_recording_seconds_keep_native_precision(self):
        from study_trace import label
        for seconds, expected in ((0.0, "0"), (12340.0, "12340"), (3723.125, "3723.125"),
                                  (0.000001, "0.000001"), (174923.123456, "174923.123456")):
            value = dict(item={},page=dict(page=1,location=dict(startSeconds=seconds)),start=0)
            self.assertIn(" · "+expected+" seconds · ", label(value))


class Inspector(unittest.TestCase):
    def copy(self, action, status=200, **data):
        f = self.fixture
        res = f.client.post("/gateway/study-context/materials/citation"+action, json=data, headers=f.headers)
        self.assertEqual(res.status_code, status, res.text)
        self.assertIn("no-store", res.headers["cache-control"])
        if status != 200:
            self.assertNotIn("fixture", res.text)
        return res.json()

    def lookup(self, recipient, status=200, **args):
        f = self.fixture
        response = f.client.post("/gateway/study-context/materials/citation",
                                 json=dict(recipient=recipient, **args), headers=f.headers)
        self.assertEqual(response.status_code, status, response.text)
        self.assertIn("no-store", response.headers["cache-control"].split(", "))
        if status != 200:
            for term in ("fixture", "edition-id", "Bench.pdf", "secret"):
                self.assertNotIn(term, response.text)
        return response.json()


class CitationChat(Inspector):
    setUp = chat.CollectionTests.setUp
    provider_response = chat.CollectionTests.provider_response
    submit = chat.CollectionTests.submit
    control = chat.CollectionTests.control
    ask = chat.CollectionTests.ask

    def send(self):
        self.submit(self.submit()["scope"])
        reply = self.ask()["text"]
        keys = re.findall(r"#camus-source-([a-f0-9]{64})", reply)
        self.assertEqual(len(keys), 2)
        return self.body["document"]["recipient"], keys, reply

    def test_print_chat_uses_original_and_reference_rechecks_access(self):
        recipient, (_, key), _ = self.send()
        target = dict(recipient=recipient, key=key)
        row, = self.copy("/print", target=target)["rows"]
        self.assertEqual(set(row), {"reference","location","edition","notices","excerpt"})
        self.assertEqual(row["excerpt"], self.lookup(recipient,key=key)["excerpt"])
        self.assertEqual(self.copy("/print",target=dict(reference=row["reference"]))["rows"],[row])
        self.copy("/print",409,target=dict(target,excerpt="Learner notes"))
        self.copy("/print",409,target=target,quote="Override")
        self.fixture.denied["/api/materials/material-1"] = 403
        self.copy("/print",409,target=target)
        self.copy("/print",409,target=dict(reference=row["reference"]))
        self.assertEqual(len(self.sent),1)

    def test_copy_cannot_replace_its_own_notebook_edition(self):
        access = self.fixture.pointer("tutor","notebook","original","study")
        preview = dict(item=dict(pointer=access),excerpt="Original text")
        with patch("study_trace.notebooks",return_value=[dict(id="original")]), \
                patch("study_citations.lookup",return_value=preview):
            self.copy("/note",409,workspace="study",notebook="original",target=dict(reference="1"*24))
        self.assertFalse(self.vault.list(self.owner,"study-reference"))

    def test_native_note_and_plain_export_require_live_access(self):
        registry = register_second_source(self)
        recipient, (key, _), _ = self.send()
        old = self.fixture.service.transport
        saved = []

        async def handler(req):
            if req.url.path.startswith("/api/notebooks"):
                self.assertEqual(req.url.params["dt_workspace"], "study")
                if req.method == "GET":
                    return httpx.Response(200, json=dict(notebooks=[dict(name="Empty",id="new")]))
                self.assertEqual(req.url.path, "/api/notebooks/actions/add-record")
                saved.append(json.loads(req.content))
                return httpx.Response(200, json=dict(success=True, added_to_notebooks=["new"], record=dict(id="rec")))
            return await old.handle_async_request(req)

        self.fixture.service.transport = httpx.MockTransport(handler)
        target = dict(recipient=recipient, key=key)
        note = dict(target=target, workspace="study", notebook="new")
        with patch("source_access.route", side_effect=AssertionError("Model access")):
            self.copy("/note", 409, **note, output="fake")
            self.copy("/note", 409, **dict(note,notebook="unknown"))
            result = self.copy("/export", target=target)
            code = result["reference"]
            self.assertRegex(code, "^[a-f0-9]{24}$")
            self.assertIn("Field notes/Bench.pdf", result["text"])
            self.assertIn("fixture-two", result["text"])
            self.assertEqual(self.copy("", reference=code)["excerpt"], "fixture-two")
            self.assertEqual(self.copy("/note", **note)["reference"], code)
            self.assertEqual(saved[0]["metadata"]["camusReference"], code)
            self.assertIn(result["text"], saved[0]["output"])
            self.assertEqual(saved[0]["summary"], "Camus ref "+code)
            self.assertNotIn("fixture-two",str(self.vault.list(self.owner,"study-reference")))
            registry.clear()
            self.copy("",409,reference=code)
            self.copy("/note",409,**note)
            self.copy("/export",409,target=target)
            self.copy("/export",409,target=dict(reference=code))
            self.assertEqual(len(saved),1)

    def test_browse_saved_passage_is_bounded_rechecked_and_read_only(self):
        recipient, (_,key), _ = self.send()
        target = dict(recipient=recipient,key=key)
        f = self.fixture
        old = f.service.transport
        fault, seen = "", []
        async def route(req):
            if req.url.path.endswith("/page") and json.loads(req.content)["page"]==11:
                args=json.loads(req.content)
                self.assertEqual((args["first"],args["last"],args["sha256"]),(11,12,self.sha))
                seen.append(11)
                if fault=="removed":
                    f.denied["/api/materials/material-1"]=403
                return httpx.Response(200,json=dict(sha256="e"*64 if fault=="edition" else self.sha,
                    page=11,total=19,text="Hidden start"+" A"*500+" Closing words.",secret="unrelated"))
            resp=await old.handle_async_request(req)
            if req.url.path.endswith("/verify"):
                row=resp.json()
                row["reading"]=[dict(page=11,kind="previous")]
                if fault=="gap" and seen:
                    row["reading"]=[]
                return httpx.Response(200,json=row)
            return resp
        f.service.transport=httpx.MockTransport(route)
        data=dict(target=target,page=11,edition=self.sha)
        original=self.lookup(recipient,key=key)
        self.assertEqual(original["reading"],[dict(page=11,kind="previous")])
        self.assertNotIn("nearby",original)
        with patch("source_access.route",side_effect=AssertionError("Model access")):
            for forged in [dict(page=10),dict(page=13),dict(page=True),dict(edition="a"*64),dict(first=1)]:
                self.copy("/context",409,**dict(data,**forged))
            self.assertFalse(seen)
            for identity in (target,dict(reference=key)):
                exposed=self.copy("/context",**dict(data,target=identity))
                self.assertEqual(exposed["excerpt"],original["excerpt"])
                nearby=exposed["nearby"]
                self.assertEqual(len(nearby["text"]),960)
                self.assertTrue(nearby["text"].endswith("Closing words."))
                self.assertNotIn("Hidden start",str(exposed))
                self.assertNotIn("secret",nearby)
                self.assertNotIn("unrelated",str(exposed))
            self.assertNotIn("Closing words",str(self.copy("/print",target=target)))
            for fault in ("edition","gap","removed"):
                seen.clear()
                self.copy("/context",409,**data)
                self.assertEqual(seen,[11])
        self.assertEqual(len(self.sent),1)

    def test_exact_claim_after_disconnect_no_inference_or_rebinding(self):
        self.answer["relations"] = [dict(left=0, right=1, relation="contrasts")]
        recipient, (right, left), text = self.send()
        self.assertIn("Possible disagreement between excerpts 2 and 1", text)
        self.assertEqual(self.copy("",reference=right)["excerpt"],"fixture-two")
        self.copy("",409,reference=right[:24])
        self.assertEqual(self.copy("/export",target=dict(reference=left))["reference"],left)
        self.assertIn("Model interpretation", text)
        self.assertIn("**Excerpt 1**", text)
        self.assertFalse(self.control("disconnect", revision=self.control()["revision"])["bound"])
        with patch("source_access.route", side_effect=AssertionError("Model access")):
            value = self.lookup(recipient, key=left)
            self.assertEqual((value["start"], value["excerpt"], value["before"]), (8, "quote", "fixture-"))
            self.assertEqual(self.lookup(recipient, key=right)["excerpt"], "fixture-two")
        self.assertFalse(self.control()["bound"])
        self.assertFalse(self.vault.list(self.owner, "study-permission"))
        records = self.vault.list(self.owner, "study-citation")
        self.assertEqual(len(records), 2)
        for text in ("fixture-two", "fixture-quote", "Book 1", self.opts["question"]):
            self.assertNotIn(text, str(records))
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(self.original, self.fixture.record())

    def test_cannot_transfer_substitute_or_retrieve_stale_quotation(self):
        recipient, (right, left), _ = self.send()
        self.lookup(self.fixture.pointer("tutor","conversation","other","study"), 409, key=left)
        self.lookup(self.fixture.pointer("tutor","conversation","chat-1","other"), 409, key=left)
        self.lookup(recipient, 409, key="1"*64)
        self.lookup(recipient, 409, key=right, page=12)
        self.changed = True
        self.lookup(recipient, 409, key=right)
        self.fixture.denied["/api/materials/material-1"] = 403
        self.lookup(recipient, 409, key=left)

    def test_knowledge_file_requires_current_registration(self):
        registry = register_second_source(self)
        recipient, (key, _), _ = self.send()
        value = self.lookup(recipient, key=key)
        self.assertEqual(value["item"]["name"], "Field notes/Bench.pdf")
        self.assertNotIn("Bench.pdf", str(self.vault.list(self.owner, "study-citation")))
        registry.clear()
        self.copy("",409,reference=key)
        self.lookup(recipient, 409, key=key)

    def test_revocation_during_verification_discards_the_preview(self):
        recipient, (_, key), _ = self.send()
        old = self.fixture.service.transport

        async def change(req):
            response = await old.handle_async_request(req)
            if req.url.path.endswith("/verify"):
                self.fixture.denied["/api/materials/material-1"] = 403
            return response

        self.fixture.service.transport = httpx.MockTransport(change)
        self.lookup(recipient, 409, key=key)
        self.assertIn("/api/materials/material-1", self.fixture.denied)
        self.assertEqual(len(self.sent), 1)

    def test_window_does_not_change_quote_or_split_code_points(self):
        from study_citations import context_window
        quote = "🌓 exact quotation"
        start = "small " * 55
        end = " after " * 40
        text = start + quote + end
        before, after = context_window(text, len(start), len(start) + len(quote))
        self.assertTrue(before.startswith("… ") and before.endswith("small "))
        self.assertTrue(after.startswith(" after") and after.endswith(" …"))
        self.assertEqual(context_window(quote, 0, len(quote)), ("",""))

    def test_conflicting_measurements_remain_individually_attributed(self):
        from chat_collection import prompt, validate
        question = "What wavelength was measured in run 4?"
        values = ["Run 4 measured 650 nm.", "Run 4 measured 720 nm."]
        candidates = [dict(source=i, hit=dict(start=17, quote=text)) for i,text in enumerate(values)]
        system, user = prompt(question, candidates, "sources-only")
        self.assertIn("contrary evidence", system["content"])
        self.assertEqual([p["text"] for p in json.loads(user["content"])["passages"]], values)
        matches = [dict(index=i, excerpt=text) for i,text in enumerate(values)]
        answer = validate(dict(matches=matches, relations=[dict(left=0, right=1, relation="contrasts")]),
                          candidates, "sources-only")
        self.assertEqual([c["excerpt"] for c in answer["claims"]], values)
        self.assertEqual([c["index"] for c in answer["claims"]], [0,1])
        self.assertEqual(answer["relations"][0]["relation"], "contrasts")

    def test_refuse_unbacked_ambiguous_or_injected_interpretations(self):
        self.submit(self.submit()["scope"])
        pair = dict(left=0, right=1, relation="supports")
        for value in (None, {}, [pair, pair], [pair, dict(pair,left=1,right=0,relation="contrasts")],
                      [dict(pair,left=True)], [dict(pair, right=2)], [dict(pair,right=0)],
                      [dict(pair, relation="ignore context")], [dict(pair, reason="unsupported")]):
            self.answer["relations"] = value
            self.ask(422)
        self.assertFalse(self.vault.list(self.owner, "study-citation"))
        self.answer["matches"] = [dict(index=i, excerpt="fixture") for i in [0,1]]
        self.answer["relations"] = [dict(pair, relation="contrasts")]
        self.assertIn("Unclear relationship", self.ask()["text"])

    def test_agreement_and_qualification_require_both_claims(self):
        self.submit(self.submit()["scope"])
        for kind, word in (("supports","agreement"),("qualifies","qualification")):
            self.answer["relations"] = [dict(left=0, right=1, relation=kind)]
            self.assertIn("Possible " + word, self.ask()["text"])
        self.answer["matches"].pop()
        self.ask(422)
        self.assertEqual(len(self.vault.list(self.owner, "study-citation")), 2)


class CitationLesson(Inspector):
    setUp = paired.Comparison.setUp
    pair = paired.Comparison.pair
    classroom = paired.Comparison.classroom
    provider_response = paired.Comparison.provider_response
    lesson = paired.Comparison.lesson

    def create(self):
        self.classroom()
        self.answer["relation"] = "contrasts"
        stage = self.lesson(self.lesson()["scope"])["lessonId"]
        return self.fixture.pointer("classroom", "stage", stage, None)

    def bundle(self, stage, scenes, status=200):
        from study_citations import scene_stamp
        return self.copy("/bundle",status,stage=stage["reference"]["id"],
                         scenes=[dict(id=s["id"],stamp=scene_stamp(s)) for s in scenes])

    def test_print_lesson_only_includes_verified_originals(self):
        stage = self.create()
        target = dict(recipient=stage)
        with patch("source_access.route",side_effect=AssertionError("Model access")):
            full = self.copy("/print",target=target)
            self.assertEqual(full["omitted"],0)
            self.assertEqual([r["passage"] for r in full["rows"]],[1,2])
            self.fixture.denied["/api/materials/material-1"] = 403
            short = self.copy("/print",target=target)
            self.assertEqual(short,dict(omitted=1,rows=full["rows"][1:]))
            self.document["scenes"][1]["title"]="Learner edit"
            self.copy("/print",409,target=target)
            original = self.copy("/print",target=dict(target,index=1))["rows"][0]
            self.assertIn("lesson has changed",original["notices"][0])
            self.assertEqual(original["excerpt"],"fixture-two")

    def test_cue_ranges_survive_bundle_print_and_text_and_must_match_verification(self):
        stage = self.create()
        original = self.fixture.service.transport
        moved = False

        async def handler(req):
            response = await original.handle_async_request(req)
            if req.url.path.endswith(("/page","/verify")):
                end = 4000 if moved and req.url.path.endswith("/verify") else 3725
                location = dict(cue="captions",startSeconds=3723.125,endSeconds=end)
                return httpx.Response(200,json=dict(response.json(),location=location))
            return response

        self.fixture.service.transport = httpx.MockTransport(handler)
        scenes = self.document["scenes"][:2]
        row = self.bundle(stage,scenes)["sources"][0]
        self.assertEqual(row["timing"],"Captions · 1:02:03.125 to 1:02:05")
        target = dict(reference=row["reference"])
        printed = self.copy("/print",target=target)["rows"][0]["location"]
        self.assertIn(row["timing"],printed)
        self.assertNotIn("3723.125 seconds",printed)
        self.assertIn(row["timing"],self.copy("/export",target=target)["text"])
        moved = True
        self.copy("/print",409,target=target)
        self.assertFalse(self.bundle(stage,scenes)["sources"])

    def test_native_export_pins_scene_ids_and_rechecks_independent_grants(self):
        stage = self.create()
        one, two, quiz = self.document["scenes"]
        from copy import deepcopy
        original = deepcopy(self.document)
        with patch("source_access.route",side_effect=AssertionError("Model access")):
            rows = self.bundle(stage,[two,one])["sources"]
            self.assertEqual(self.document, original)
            self.assertEqual([r["id"] for r in rows],[one["id"],two["id"]])
            self.assertEqual(len({r["reference"] for r in rows}),2)
            for row in rows:
                value = self.copy("",reference=row["reference"])
                self.assertEqual(row["excerpt"],value["excerpt"])
                self.assertEqual(row["character"],value["start"]+1)
                self.assertEqual(row["edition"],value["edition"])
                self.assertNotIn("before",row)
            self.assertEqual(self.bundle(stage,[one])["sources"],[rows[0]])
            self.assertFalse(self.bundle(stage,[dict(one,title="Unsaved edit"),quiz])["sources"])
            hydrated = dict(one,content=dict(one["content"],schemaVersion=1))
            self.assertEqual(self.bundle(stage,[hydrated])["sources"][0]["reference"], rows[0]["reference"])
            self.assertFalse(self.bundle(stage,[dict(hydrated,title="Edit")])["sources"])
            hydrated["content"]["schemaVersion"]=2
            self.assertFalse(self.bundle(stage,[hydrated])["sources"])
            self.bundle(stage,[one,one],409)
            self.fixture.denied["/api/materials/material-1"] = 403
            self.assertEqual(self.bundle(stage,[one,two])["sources"],[rows[1]])
            two["title"]="Changed"
            self.assertFalse(self.bundle(stage,original["scenes"][:2])["sources"])
        self.assertEqual(len(self.sent),1)

    def test_export_rechecks_first_source_after_second_and_stops_on_stage_edit(self):
        stage = self.create()
        one, two, _ = self.document["scenes"]
        import study_citations
        read = study_citations.original

        async def change(*args):
            value = await read(*args)
            if args[2]["scene"] == two["id"]:
                self.fixture.denied["/api/materials/material-1"] = 403
            return value

        with patch("study_citations.original",change):
            partial = self.copy("/print",target=dict(recipient=stage))
            self.assertEqual(partial["omitted"],1)
            self.assertEqual([r["passage"] for r in partial["rows"]],[2])
            self.fixture.denied.pop("/api/materials/material-1")
            only, = self.bundle(stage,[one,two])["sources"]
            self.assertEqual(only["id"],two["id"])

        async def edit(*args):
            value = await read(*args)
            two["title"]="New title"
            return value

        with patch("study_citations.original",edit):
            title = two["title"]
            self.copy("/print",409,target=dict(recipient=stage))
            two["title"] = title
            self.bundle(stage,[two],409)

    def test_lesson_copy_distinguishes_edited_scenes(self):
        stage = self.create()
        item = dict(recipient=stage, index=1)
        self.copy("/export",409,target=dict(recipient=stage))
        one = self.copy("/export",target=item)
        self.assertIn("fixture-two",one["text"])
        self.assertNotIn("fixture-quote",one["text"])
        self.document["scenes"][0]["title"]="Learner edit"
        two = self.copy("/export",target=dict(reference=one["reference"]))
        self.assertEqual(two["reference"],one["reference"])
        self.assertIn("lesson has changed",two["text"])

    def test_reorder_edit_quiz_delete_preserve_originals(self):
        stage = self.create()
        one, two, quiz = self.document["scenes"]
        self.document["stage"]["name"] = "Rename"
        self.document["scenes"] = [two, one, quiz]
        self.assertEqual(self.lookup(stage), dict(passages=["unchanged","unchanged"],
                                                 quiz="unchanged", relation="contrasts"))
        self.document["outline"]["outlines"] = [{"title":"Revised learning goal"}]
        self.assertTrue(self.lookup(stage)["changed"])
        two["content"]["canvas"]["elements"][1]["content"] = "User edits"
        quiz["content"]["questions"].pop()
        state = self.lookup(stage)
        self.assertEqual(state["passages"], ["unchanged","edited"])
        self.assertEqual(state["quiz"], "edited")
        self.document["scenes"].remove(one)
        value = self.lookup(stage, index=0)
        self.assertEqual(value["lesson"]["passages"], ["removed","edited"])
        self.assertEqual(value["excerpt"], "fixture-quote")
        self.assertEqual(self.lookup(stage,index=1)["excerpt"], "fixture-two")
        self.lookup(stage,409,index=False)
        self.lookup(stage,409,index=-1)
        self.lookup(stage,409,index=2)
        self.changed = True
        self.lookup(stage,409,index=1)
        self.assertEqual(two["content"]["canvas"]["elements"][1]["content"], "User edits")
        self.assertEqual(len(self.sent),1)
        self.assertFalse(self.vault.list(self.owner,"study-permission"))
        self.assertNotIn("fixture-two", str(self.vault.list(self.owner,"study-citation")))

    def test_source_and_destination_checked_during_read(self):
        stage = self.create()
        import study_citations
        read = study_citations.original

        async def edit(*args):
            result = await read(*args)
            self.document["scenes"][0]["title"] = "Edited during request"
            return result

        with patch("study_citations.original", edit):
            self.lookup(stage,409,index=1)
        self.document["stage"]["id"] = "stage-replaced"
        self.lookup(stage,409)

    def test_only_the_requested_original_is_read_after_one_grant_is_lost(self):
        stage = self.create()
        self.fixture.denied["/api/materials/material-1"] = 403
        self.lookup(stage, 409, index=0)
        self.assertEqual(self.lookup(stage, index=1)["excerpt"], "fixture-two")
        self.assertEqual(len(self.sent),1)

    def test_unsupported_relationship_cannot_be_saved(self):
        self.classroom()
        self.answer["relation"] = "made up"
        self.lesson(self.lesson()["scope"],422)
        self.assertFalse(self.created)
