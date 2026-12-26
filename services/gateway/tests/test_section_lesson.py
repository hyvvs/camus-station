"""Section lessons on the native source, provider and saved-citation boundaries."""
import json
import unittest
import httpx
import test_study_citations as citations
import test_source_comparison as paired
from source_turn import validate
from fastapi import HTTPException


class EditionReview(unittest.TestCase):
    def test_compare_like_claims_without_confusing_conversions(self):
        from source_comparison import claim_signature, relationship
        for a,b in [("650 nm","0.65 µm"), ("650 nanometres","0.00065 millimeters"),
                    ("0.65 micrometers","650 nanometers"), ("1.2 metres","120 cm"), ("3000 millimeters","3 m"),
                    ("0.1 kilometres","100 meters"), ("2 hours","7200 seconds"),
                    ("1 minute","60 seconds"), ("25%","25 percent")]:
            before = "Page 3: The northern station reports " + a + "."
            after = "Page 40: The northern station reports " + b + "."
            self.assertEqual(relationship("contrasts",before,after),"uncertain")
        for a,b in [("is permitted","is prohibited"), ("rose","fell"), ("may open","must open"),
                    ("is safe","is not safe"), ("was 10 cm","was 101 mm")]:
            left,right = [claim_signature("The northern access gate "+x+".") for x in (a,b)]
            self.assertEqual(left[0],right[0])
            self.assertNotEqual(left[1],right[1])
        frame = claim_signature("The northern station measured 5 km in 2024.")[0]
        for other in ["southern station measured 1 km in 2024","northern station measured 5 km in 2021",
                      "northern station measured 6 km per hour in 2024","northern station measured 5% in 2024"]:
            self.assertNotEqual(frame,claim_signature("The "+other+".")[0])

    def test_cross_book_direction_and_context_cannot_be_voted_away(self):
        from source_comparison import relationship, compare_sections
        left = "Seedling survival improved with drip irrigation."
        right = "Fewer saplings survived where water arrived by drip."
        other = "More saplings survived where water arrived by drip."
        self.assertEqual(relationship("supports",left,right),"uncertain")
        self.assertEqual(relationship("contrasts",left,right),"contrasts")
        self.assertEqual(relationship("contrasts",left,other),"uncertain")
        self.assertEqual(relationship("supports",left,other),"supports")
        distractors = ["Fewer children survived the school outbreak.",
                       "Fewer saplings survived in another region.",
                       "Fewer saplings survived where water arrived by drip in 2012.",
                       "Fewer saplings survived where water arrived by drip unless covered.",
                       "Fewer saplings survived where water arrived by drip but yields rose."]
        for distractor in distractors:
            self.assertEqual(relationship("contrasts",left,distractor),"uncertain")
        def group(quotes):
            return [dict(quote=q, section=dict(review=False)) for q in quotes]
        groups = [group([other,left]), group(distractors+[right])]
        ranked = compare_sections(groups)
        self.assertEqual(ranked[1][0]["quote"],right)
        self.assertEqual([h["quote"] for h in ranked[1] if h["section"]["review"]],[right])
        self.assertFalse(any(h["section"]["review"] for g in groups for h in g))
        self.assertFalse(any(h["section"]["review"] for h in compare_sections([group([left,right])])[0]))

    def test_false_agreement_and_clipped_qualifications_are_uncertain(self):
        from source_comparison import relationship, validate
        early = "The delay lasted twenty seconds."
        late = "The delay lasted five seconds, not twenty."
        self.assertEqual(relationship("contrasts",early,late),"contrasts")
        self.assertEqual(relationship("supports",early,late),"uncertain")
        self.assertEqual(relationship("contrasts",early,"The delay was not known."),"uncertain")
        wavelength = "Run 4 measured 650 nm."
        self.assertEqual(relationship("supports",wavelength,"Run 4 measured 720 nm."),"uncertain")
        self.assertEqual(relationship("contrasts",wavelength,"Run 4 measured 720 nm."),"contrasts")
        self.assertEqual(relationship("contrasts",wavelength,"Run 5 measured 720 nm."),"uncertain")
        start = "The northern gate "
        for a,b in [("is open","is not open"), ("rose","fell"), ("may open","must open"),
                    ("is permitted","is prohibited"), ("was 10 cm","was 101 mm")]:
            self.assertEqual(relationship("supports",start+a,start+b),"uncertain")
        for a,b in [("10 cm in 2024","11 cm in 2023"),("5%","5 m"),("5 m","6 m per hour")]:
            self.assertEqual(relationship("contrasts",start+a,start+b),"uncertain")
        for context in ("not ", "only if supervised, ", "in 2020, "):
            pair = [dict(page=1,start=10,citationId="1",quote="The gate was " + context + "open to traffic."),
                    dict(page=2,start=11,citationId="2",quote="The gate was open to traffic.")]
            obj = dict(relation="supports",left=dict(excerpt="open to traffic",focus="traffic"),
                       right=dict(excerpt="open to traffic",focus="traffic"))
            self.assertEqual(validate(obj,pair)["relation"],"uncertain")
            for part in (obj["left"],obj["right"]):
                part["gap"] = part.pop("focus")
            self.assertEqual(validate(obj,pair,lesson=True)["relation"],"uncertain")

    def test_one_dissenting_book_reaches_a_full_eight_source_budget(self):
        from source_comparison import compare_sections
        from chat_collection import section_digest, evidence_budget
        groups = []
        for i in range(8):
            group = [dict(quote=f"Illustration {j}.", page=j,start=0,section=dict(review=False))
                     for j in range(1,9)]
            group[-1]["quote"] = ("The northern gate is open." if i!=6 else "The northern gate is not open.")
            groups.append(group)
        matches = evidence_budget(compare_sections(groups))
        self.assertEqual(len(matches),16)
        claims = section_digest(dict(claims=[dict(index=1)]),matches)
        self.assertEqual([matches[c["index"]]["source"] for c in claims],list(range(8)))
        self.assertIn("is not open",claims[6]["excerpt"])
        self.assertTrue(claims[6]["related"])

    def test_both_edition_changes_reach_chat_and_bounded_lesson(self):
        from section_lesson import sample
        from source_comparison import compare_sections
        from chat_collection import section_group, evidence_budget, section_digest
        items, results = [], []
        for i,value in enumerate(["120 centimetres","1.4 meters"]):
            sha = str(i+1)*64
            items.append(dict(first=1,last=4,sha256=sha))
            hits = [dict(first=1,last=4,page=k,start=0,citationId=f"{i*4+k:064x}",
                         quote=f"Reading {k}.",section=dict(first=1,last=4,review=False))
                    for k in range(1,5)]
            hits[-1]["quote"] = f"The northern telescope focal length is {value}."
            results.append(dict(total=4,sha256=sha,hits=hits,retrieval="section-extracts",
                                coverage=dict(first=1,last=4,searchable=4,sampled=4,complete=True)))
        pristine = json.dumps(results)
        coverage, selected = sample(results,items)
        self.assertEqual(len(selected),5)
        self.assertEqual([x["omittedReviews"] for x in coverage],[0,0])
        expected = [r["hits"][-1]["quote"] for r in results]
        self.assertEqual([m["hit"]["quote"] for m in selected if m["section"]["review"]],expected)
        groups = [section_group(r,1,4) for r in results]
        digest = section_digest(dict(claims=[dict(index=0)]), evidence_budget(compare_sections(groups)))
        self.assertEqual([v["excerpt"] for v in digest if v["related"]],expected)
        self.assertEqual(json.dumps(results),pristine)
        for result in results:
            result["hits"][-1]["quote"] += " " + "Long appendix. "*26
        self.assertEqual([x["omittedReviews"] for x in sample(results,items)[0]],[1,1])


class SectionLesson(citations.Inspector):
    pair = paired.Comparison.pair
    bundle = citations.CitationLesson.bundle

    def setUp(self):
        paired.Comparison.setUp(self)
        paired.Comparison.classroom(self)
        f = self.fixture
        for item in self.body["document"]["items"]:
            del item["citation"]
        self.partial = True
        self.none = False
        self.single = False
        previous = f.service.transport

        async def route(req):
            if self.single and req.url.path.endswith(("/verify","/page")):
                page = json.loads(req.content)["page"]
                hit = self.hit if page==11 else self.right
                return httpx.Response(200,json=dict(total=19,page=page,text=hit["quote"],sha256=self.sha,
                    citation=dict(hit,first=11,last=12,page=page)))
            if req.url.path.endswith("/overview"):
                params = json.loads(req.content)
                left = params["sha256"] == self.sha
                ready = 1 if self.partial and left else 2
                hit = self.hit if left else self.right
                coverage = dict(searchable=ready, sampled=ready, complete=ready==2, first=11,last=12)
                coverage["gaps"] = [[11,11]] if ready == 1 else []
                hits = [] if self.none else [dict(hit, first=11,last=12, secret="secret",
                    section=dict(first=11,last=12,review=not left))]
                if self.single:
                    hits.append(dict(hits[0],quote=self.right["quote"],citationId=self.right["citationId"]))
                    hits[0]["page"] = 11
                return httpx.Response(200,json=dict(total=19,sha256=params["sha256"],coverage=coverage,
                                                   retrieval="section-extracts",hits=hits))
            return await previous.handle_async_request(req)
        f.service.transport = httpx.MockTransport(route)
        self.answer = dict(sections=[dict(index=0,gap="quote"),
                                     dict(index=1,link=0,relation="qualifies",gap="two")])

    def provider_response(self, request):
        body = json.loads(request.content)
        self.assertEqual(set(body), {"messages","model","stream"})
        data = json.loads(body["messages"][1]["content"])
        self.assertEqual(set(data), {"question","passages","coverage"})
        self.assertNotIn("secret", str(data))
        self.assertNotIn("sha256", str(data))
        self.assertEqual([p["text"] for p in data["passages"]],[self.hit["quote"],self.right["quote"]])
        self.sent.append(data)
        if self.after:
            self.after()
        msg = dict(role="assistant",content=json.dumps(self.answer))
        return httpx.Response(200,json=dict(choices=[dict(message=msg,finish_reason="stop")]))

    def submit(self, review=None, status=200, **changes):
        f = self.fixture
        data = dict(self.body["document"], **changes)
        if review:
            data["scope"] = review["scope"]
            data.setdefault("allowPartial",review["incomplete"])
        response = f.client.post("/gateway/study-context/materials/library/synthesis/"+("create" if review else "review"),
                                 json=dict(self.body,document=data),headers=f.headers)
        self.assertEqual(status,response.status_code,response.text)
        self.assertIn("no-store",response.headers["cache-control"])
        self.assertNotIn("secret",response.text)
        return response.json()

    def test_one_book_reuses_one_permission_for_two_independent_passages(self):
        self.single, self.partial = True, False
        self.body["document"]["items"].pop()
        self.body["selection"]["references"].pop()
        preview = self.submit()
        self.assertEqual([p["source"] for p in preview["passages"]],[0,0])
        lesson = self.submit(preview)
        recipient = self.fixture.pointer("classroom","stage",lesson["lessonId"],None)
        for i, hit in enumerate((self.hit,self.right)):
            saved = self.lookup(recipient,index=i)
            self.assertEqual(saved["excerpt"],hit["quote"])
            self.assertEqual(saved["page"]["page"],11+i)
            self.assertEqual(saved["edition"],self.sha)
        self.assertIn("Compare with passage 1",str(self.document["scenes"][1]))

    def test_expired_review_changed_question_and_credentials(self):
        from unittest.mock import patch
        review = self.submit()
        with patch("section_lesson.monotonic",return_value=float("inf")):
            self.submit(review,409)
        self.submit(self.submit(),409,question="Different topic")
        review = self.submit()
        self.vault.put(self.owner,"provider","teacher",dict(self.provider,apiKey="changed"),1)
        self.submit(review,409)
        self.assertFalse(self.sent or self.created)

    def test_long_qualification_requires_review_even_with_a_complete_index(self):
        f = self.fixture
        self.partial = False
        previous = f.service.transport
        async def route(req):
            response = await previous.handle_async_request(req)
            if req.url.path.endswith("/overview") and response.json()["sha256"] == self.sha:
                data = response.json()
                data["hits"].append(dict(self.hit, first=11,last=12, page=11, citationId="8"*64,
                    quote="Observation "*28+"did not support that conclusion.",
                    section=dict(first=11,last=11,review=True)))
                return httpx.Response(200,json=data)
            return response
        f.service.transport = httpx.MockTransport(route)
        preview = self.submit()
        self.assertTrue(preview["incomplete"])
        self.assertFalse(any(c["partial"] for c in preview["coverage"]))
        self.assertEqual(preview["coverage"][0]["omittedReviews"],1)
        self.assertNotIn("Observation", str(preview))
        self.submit(preview,422,allowPartial=False)
        self.assertFalse(self.sent or self.created)
        self.submit(self.submit())
        self.assertIn("review candidates omitted",str(self.document["scenes"][0]))
        self.assertNotIn("Observation",str(self.sent))

    def test_footnotes_consume_real_slots_and_cannot_be_separated(self):
        from chat_collection import evidence_budget, section_digest, section_group, verify_links
        from section_lesson import sample
        from source_comparison import note_pairs
        groups, items, results = [], [], []
        for i in range(8):
            sha = f"{i+1:064x}"
            hits = [dict(first=1,last=7,page=max(1,k),start=0,citationId=f"{i*8+k:064x}",
                         quote=f"Background {i} {k}.",section=dict(first=1,last=7,review=False))
                    for k in range(8)]
            hits[0].update(quote=f"Result {i} applied to everyone [1].",notes=[hits[1]["citationId"]])
            hits[1].update(quote="[1] Except beginners.",footnote=True,start=100)
            result = dict(total=7,sha256=sha,hits=hits,retrieval="section-extracts",
                          coverage=dict(first=1,last=7,searchable=7,sampled=7,complete=True))
            items.append(dict(sha256=sha,first=1,last=7))
            results.append(result)
            groups.append(section_group(result,1,7))
        matches = evidence_budget(groups)
        self.assertEqual(len(matches),16)
        self.assertEqual(list(note_pairs(matches)),[(2*i,2*i+1) for i in range(8)])
        originals = {i:dict(noteSpans=[[100,121]]) for i in range(0,16,2)}
        verify_links(matches,originals)
        originals[0]["noteSpans"] = [[101,122]]
        with self.assertRaises(HTTPException):
            verify_links(matches,originals)
        # One chosen claim per book must reopen with all eight qualifications.
        claims = section_digest(dict(claims=[dict(index=i) for i in range(0,16,2)]),matches)
        self.assertEqual(len(claims),16)
        self.assertEqual(sum("Except" in c["excerpt"] for c in claims),8)
        coverage, slides = sample(results[:2],items[:2])
        self.assertEqual([m["selected"] for m in coverage],[3,2])
        self.assertEqual([m["candidates"] for m in coverage],[8,8])
        self.assertEqual(list(note_pairs(slides)),[(0,1),(3,4)])
        # A long exception can never be silently clipped off a shorter claim.
        results[1]["hits"][1]["quote"] += " Still excluded."*30
        coverage, slides = sample(results[:2],items[:2])
        self.assertEqual(coverage[1]["omittedNotes"],1)
        self.assertFalse(any(m["source"]==1 and "Result" in m["hit"]["quote"] for m in slides))
        results[1]["hits"]=results[1]["hits"][:2]
        with self.assertRaises(HTTPException) as error:
            sample(results[:2],items[:2])
        self.assertEqual(error.exception.status_code,422)
        for key in ("notes","topics"):
            malformed = dict(results[0]["hits"][0])
            malformed[key] = ["1"*64] if key=="notes" else [True,1]
            with self.assertRaises(HTTPException):
                section_group(dict(results[0],hits=[malformed]),1,7)

    def test_shared_footnote_counts_once_per_selection_even_when_the_ids_repeat(self):
        from chat_collection import allocate, linked_match, section_digest
        from source_comparison import note_pairs
        section = dict(first=1,last=1,review=False)
        # Repeated original IDs can occur in overlapping authorized ranges.
        # Both claims refer to the same definition, listed before the claims.
        note = dict(citationId="a"*64, page=1, start=80, quote="[1] Adults only.",
                    footnote=True, section=section)
        group = [note, *(dict(citationId=str(i)*64, page=1, start=i*25, section=section,
                              quote=f"Result {i} [1].", notes=[note["citationId"]]) for i in (1,2))]
        for slots in (5,16):
            for count in range(1,9):
                selected = allocate([group]*count,slots)
                matches = [linked_match(row,i) for i,rows in enumerate(selected) for row in rows]
                self.assertLessEqual(len(matches),slots)
                if slots >= count*2:
                    self.assertTrue(all(selected))
                self.assertEqual(sum(m.get("footnote",False) for m in matches), sum(map(bool,selected)))
                for a,b in note_pairs(matches):
                    self.assertEqual(matches[a]["source"],matches[b]["source"])
                    cited = section_digest(dict(claims=[dict(index=b)]),matches)
                    self.assertEqual({row["index"] for row in cited},
                                     {n for n,m in enumerate(matches) if m["source"]==matches[a]["source"]})

    def test_unclear_notes_require_deliberate_review(self):
        old = self.fixture.service.transport
        async def route(req):
            response = await old.handle_async_request(req)
            if req.url.path.endswith("/overview"):
                result = response.json()
                result["hits"][0]["unresolvedNotes"] = 1
                return httpx.Response(200,json=result)
            return response
        self.partial = False
        self.fixture.service.transport = httpx.MockTransport(route)
        preview = self.submit()
        self.assertTrue(preview["incomplete"])
        self.assertEqual(preview["coverage"][0]["unresolvedNotes"],1)
        self.submit(preview,422,allowPartial=False)
        self.assertFalse(self.sent or self.created)
        self.submit(self.submit())
        self.assertIn("check missing notes",str(self.document["scenes"][0]))

    def test_invalid_missing_ranges_and_duplicate_hits_cannot_reach_review(self):
        from section_lesson import sample
        item = self.body["document"]["items"][0]
        hit = dict(self.hit,first=11,last=12,section=dict(first=11,last=12,review=False))
        coverage = dict(first=11,last=12,searchable=1,sampled=1,complete=False,gaps=[[11,11]])
        result = dict(total=19,retrieval="section-extracts",sha256=item["sha256"],hits=[hit],coverage=coverage)
        for invalid in [dict(result,hits=[hit,hit]),dict(result,coverage=dict(coverage,gaps=[[12,12]])),
                        dict(result,coverage=dict(coverage,gaps=[[10,10]])),dict(result,coverage=dict(coverage,complete=True)),
                        dict(result,coverage=dict(coverage,sampled=2))]:
            with self.assertRaises(HTTPException) as error:
                sample([invalid],[item])
            self.assertEqual(error.exception.status_code,409)

    def test_preserve_simultaneous_draft_edit(self):
        self.draft_edited = True
        self.submit(self.submit(),409)
        self.assertEqual(self.document["scenes"],[{"title":"Learner edit"}])
        self.assertEqual(len(self.created),1)

    def test_disputed_claims_survive_partial_review_save_reopen_and_revocation(self):
        self.body["document"]["question"] = "Compare seedling survival across both books"
        self.hit["quote"] = "Seedling survival improved with drip irrigation."
        self.right["quote"] = "Fewer saplings survived where water arrived by drip."
        self.answer["sections"] = [dict(index=0,gap="survival"),
                                   dict(index=1,gap="survived",link=0,relation="supports")]
        reviewed = self.submit()
        self.assertTrue(reviewed["incomplete"])
        self.assertTrue(all(m["section"]["review"] for m in reviewed["passages"]))
        self.submit(reviewed,422,allowPartial=False)
        self.assertFalse(self.sent or self.created)
        stage = self.submit(self.submit())["lessonId"]
        recipient = self.fixture.pointer("classroom","stage",stage,None)
        self.assertIn("need to connect the two claims",str(self.document["scenes"][1]))
        for i,hit in enumerate([self.hit,self.right]):
            self.assertEqual(self.lookup(recipient,index=i)["excerpt"],hit["quote"])
        scenes = self.document["scenes"][:2]
        sources = self.bundle(recipient,scenes)["sources"]
        self.assertEqual([s["edition"] for s in sources],[i["sha256"] for i in self.body["document"]["items"]])
        self.fixture.denied["/api/materials/material-1"] = 403
        self.assertEqual(self.bundle(recipient,scenes)["sources"],[sources[1]])

    def test_partial_review_quiz_and_independent_originals(self):
        sample = self.submit()
        self.assertTrue(sample["incomplete"])
        self.assertEqual(sample["coverage"][0]["searchable"], 1)
        self.assertEqual(sample["coverage"][0]["gaps"], [[11,11]])
        self.assertFalse(self.sent)
        self.submit(sample,422,allowPartial=False)
        self.submit(sample,409)
        self.assertFalse(self.sent or self.created)
        approved = self.submit()
        stage = self.submit(approved)["lessonId"]
        self.submit(approved,409)
        self.assertEqual(len(self.sent),1)
        self.assertEqual(len(self.created),1)
        one,two,quiz = self.document["scenes"]
        self.assertIn("Partial index",str(one))
        self.assertIn("limit the earlier claim",str(two))
        self.assertEqual(len(quiz["content"]["questions"]),2)
        recipient = self.fixture.pointer("classroom","stage",stage,None)
        self.assertEqual(self.lookup(recipient,index=0)["excerpt"],"fixture-quote")
        self.assertEqual(self.lookup(recipient,index=1)["excerpt"],"fixture-two")
        rows = self.bundle(recipient,[one,two])["sources"]
        self.assertEqual([r["edition"] for r in rows],[i["sha256"] for i in self.body["document"]["items"]])
        self.fixture.denied["/api/materials/material-1"] = 403
        self.assertEqual(self.bundle(recipient,[one,two])["sources"],[rows[1]])

    def test_coverage_change_edition_swap_duplicate_and_empty_results(self):
        review = self.submit()
        self.partial = False
        self.submit(review,409)
        review = self.submit()
        self.assertFalse(review["incomplete"])
        a,b = self.body["document"]["items"]
        self.submit(review,409,items=[dict(a,sha256=b["sha256"]),dict(b,sha256=a["sha256"])])
        self.submit(status=422,items=[a,dict(b,sha256=a["sha256"])])
        self.none = True
        self.submit(status=422)
        self.assertFalse(self.sent or self.created)

    def test_permission_provider_and_index_change_during_generation(self):
        self.after = lambda:setattr(self,"partial",False)
        self.submit(self.submit(),409)
        self.after = lambda:self.fixture.denied.update({"/api/materials/material-1":403})
        self.submit(self.submit(),403)
        self.fixture.denied.clear()
        self.after = lambda:self.views["classroom"].update(allowUserKeys=False)
        self.submit(self.submit(),409)
        self.assertFalse(self.created)

    def test_model_cannot_skip_edit_reorder_or_invent_links(self):
        matches = self.submit()["passages"]
        a,b = self.answer["sections"]
        for parts in ([a], [b,a], [a,dict(b,link=True)], [a,dict(b,link=1)],
                      [a,dict(b,relation="proves")], [dict(a,excerpt="other"),b], [a,dict(b,gap="other")]):
            raw = json.dumps(dict(choices=[dict(finish_reason="stop",message=dict(
                role="assistant",content=json.dumps(dict(sections=parts))))]))
            with self.assertRaises(HTTPException):
                validate(raw,"classroom","sources-only",matches,lesson=True)
        self.answer = dict(unsupported=True)
        self.assertEqual(self.submit(self.submit()),self.answer)
        self.assertFalse(self.created)
