"""Round trips on the real authenticated endpoints with private synthetic sources."""
import json
import re
import unittest

import httpx
from unittest.mock import patch

import test_chat_collection as chat
import test_source_comparison as paired
from test_knowledge_document import register_second_source


class Inspector(unittest.TestCase):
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

    def test_exact_claim_after_disconnect_no_inference_or_rebinding(self):
        self.answer["relations"] = [dict(left=0, right=1, relation="contrasts")]
        recipient, (right, left), text = self.send()
        self.assertIn("Possible disagreement between excerpts 2 and 1", text)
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
