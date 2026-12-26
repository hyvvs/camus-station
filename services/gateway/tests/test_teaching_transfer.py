"""Real owner settings, private decisions and citation records. Synthetic native reads."""
import copy
import unittest
from unittest.mock import patch

import httpx
from fastapi import HTTPException

import test_path_reassessment as fixture
from material_resolution import digest
from merge_contracts.study_context import NativePointer
from study_citations import KIND, lesson_key, lesson_stamp, scene_stamp


class Transfer(unittest.TestCase):
    base_case = fixture.PathReview
    post, setup_profile, enable = base_case.post, base_case.setup_profile, base_case.enable
    grade, method_fixture, assign = base_case.grade, base_case.method_fixture, base_case.assign
    decision, methods = base_case.decision, base_case.methods

    def setUp(self):
        self.base_case.setUp(self)
        self.method_fixture()
        self.goals = [dict(id="shared", name="Foundation", topic_source_ids=["a"]),
                      dict(id="elsewhere", name="Application", prerequisite_ids=["shared"], topic_source_ids=["b"])]
        self.progress["modules"][0]["knowledge_points"] = self.goals
        self.sources = [dict(id=k, available=True, kind="book", source_id="book-"+k,
                             metadata=dict(content_workspace_id="study")) for k in ("a", "b")]
        self.books = [dict(id=s["source_id"], title="Book "+s["id"], status="ready", revision=2)
                      for s in self.sources]
        self.grade(1, "secret1")
        self.grade(3, "secret2", objective="elsewhere")
        self.peer = copy.deepcopy(self.progress)
        self.peer["book_id"] = "ethics"
        self.peer["learner_profile"]["teaching_observations"]["private key"]["outcome"] = "not_helped"

    def native(self, request):
        path = request.url.path
        self.assertEqual(request.method, "GET")
        if path.startswith("/api/stages/"):
            return httpx.Response(200, json=dict(rev=1, scenes=[]) if path.endswith("/manifest") else self.doc)
        if path == "/api/books":
            return httpx.Response(200, json=dict(books=self.books))
        if path.endswith("/topics/index"):
            return httpx.Response(200, json=dict(topics=[dict(path_id=k, name=k.title()) for k in self.paths]))
        if path.endswith("/progress/ethics"):
            self.calls.append(path)
            if self.after:
                self.after()
            return httpx.Response(200, json=self.peer)
        response = self.base_case.native(self, request)
        if "/topics/" in path and response.status_code == 200:
            return httpx.Response(200, json=dict(response.json(), sources=self.sources))
        return response

    def request(self, scope, **extra):
        return dict(scope, window=self.post("window", **scope)["window"], **extra)

    def choose(self, body, peer):
        preview = self.post("compare", **body, peer=peer)
        return dict(body, peer=peer, point="shared", scope=preview["scope"])

    def date_books(self):
        for item, book in zip(self.sources, self.books):
            item["created_at"] = 20
            book.update(created_at=5, updated_at=15)

    def test_current_assignment_is_context_and_does_not_rewrite_old_performance(self):
        def link():
            return self.post("window", **self.scope, objective="shared", linked=True)["linked"][0]
        original = copy.deepcopy(self.progress)
        unknown = link()
        self.assertEqual(unknown.pop("bookHistory"),"unknown")
        self.date_books()
        current = link()
        self.assertEqual(current.pop("bookHistory"),"current")
        self.assertEqual(unknown,current)
        # Replacing a source on either side qualifies the historical result.
        for source in self.sources:
            source["created_at"] = 400000
            older = link()
            self.assertEqual(older.pop("bookHistory"),"older")
            self.assertEqual(older,current)
            source["created_at"] = 20
        self.books[0]["updated_at"] = 86500
        self.assertEqual(link()["bookHistory"],"older")
        self.books[0]["updated_at"] = "missing"
        self.assertEqual(link()["bookHistory"],"unknown")
        self.assertEqual(self.progress,original)

    @patch("teaching_transfer.inspect_source")
    def test_new_edition_requires_new_baseline_and_cannot_inherit_an_older_method(self, inspect):
        self.date_books()
        body = self.lesson()
        query = self.choose(body, "math")
        initial = self.post("compare",**query)
        self.assertEqual(initial["bookHistory"],"current")
        self.assertEqual(initial["method"],"worked")
        self.books[0].update(revision=3, updated_at=90000)
        self.post("compare",409,**query)
        fresh = self.choose(body, "math")
        older = self.post("compare",**fresh)
        self.assertEqual(older["bookHistory"],"older")
        for key in ("after","progress","method","report"):
            self.assertNotIn(key,older)
        self.grade(4,"new-edition")
        current = self.post("compare",**fresh)
        self.assertEqual(current["bookHistory"],"current")
        self.assertEqual(current["after"],345700000)
        self.assertNotIn("method",current)
        self.assertEqual(self.methods()[0]["report"],"helped")
        self.sources[0]["created_at"] = 400000
        self.post("compare",409,**fresh)
        self.assertEqual(self.post("compare",**self.choose(body,"math"))["bookHistory"],"older")

    def test_subject_change_and_book_rebinding_invalidate_an_unfinished_correction(self):
        body = self.bind()
        choice = self.post("review",**self.scope,fingerprint="b"*64)
        decision = {key:choice[key] for key in ("proof","accessRevision","revision","subject")}
        self.sources[0]["source_id"] = "book-b"
        self.post("apply",409,**self.scope,**decision,fingerprint="b"*64,field="pace",value="step")
        self.assertFalse(self.post("review",**self.scope,fingerprint="b"*64)["handled"])
        self.assertEqual(self.post("inspect")["revision"],choice["revision"])
        self.post("compare",409,**body,peer="ethics")
        fresh = self.post("review",**self.scope,fingerprint="b"*64)
        self.sources[0]["metadata"]["content_workspace_id"] = "elsewhere"
        self.post("decline",409,**self.scope,fingerprint="b"*64,
                  **{k:fresh[k] for k in decision})
        fresh = self.post("review",**self.scope,fingerprint="b"*64)
        self.assign(self.scope,"")
        self.post("decline",409,**self.scope,fingerprint="b"*64,
                  **{k:fresh[k] for k in decision})
        self.assertFalse(self.post("review",**self.scope,fingerprint="b"*64)["handled"])

    def test_subject_comparison_names_the_original_path_independently_of_current_subject(self):
        body = self.bind()
        result = self.post("compare", **self.choose(body,"ethics"))
        self.assertEqual(result["sourcePath"],"Math")
        self.assertNotEqual(result["sourcePath"],result["subject"])
        self.assertEqual(result["methods"][0]["report"],"not_helped")

    def test_book_links_require_distinct_available_ids_in_workspace(self):
        def link():
            return self.post("window", **self.scope, objective="shared", linked=True)["linked"][0]
        self.assertEqual(link()["books"], [["Book a"], ["Book b"]])
        self.assertEqual(link()["method"], "worked")
        self.post("method-choice", **self.decision())
        self.assertNotIn("method", link())
        self.assertTrue(link()["independent"])
        self.goals[1]["topic_source_ids"].append("a")
        self.assertNotIn("books", link())
        self.goals[1]["topic_source_ids"].pop()
        self.books[0]["status"] = "deleted"
        self.assertNotIn("books", link())
        self.books[0]["status"] = "ready"
        self.sources[1]["metadata"] = {"content_workspace_id":"other"}
        self.assertNotIn("books", link())
        self.sources[1]["metadata"] = {}
        self.assertNotIn("books", link())

    def test_only_later_objective_sessions_show_recurrence_across_books(self):
        def link():
            return self.post("window", **self.scope, objective="shared", linked=True)["linked"][0]
        for day in (4,5):
            self.grade(day, "later-"+str(day), "partial", objective="elsewhere")
            self.progress["quiz_attempts"][-1]["error_type"]="structural"
        for day in (6,7):
            self.grade(day, "later-"+str(day), objective="elsewhere")
        row = link()
        self.assertEqual(row["books"], [["Book a"], ["Book b"]])
        self.assertEqual(row["report"], "helped")
        self.assertEqual((row["checks"],row["independent"],row["misses"]),(5,3,2))
        self.assertEqual(row["progress"], dict(recurring={"structural":2},independentRun=2,setback=False))
        self.post("method-choice", **self.decision())
        revised = link()
        self.assertNotIn("method",revised)
        self.assertNotIn("report",revised)
        self.assertEqual(revised["progress"],row["progress"])
        self.grade(8, "recent-source", hints=1)
        self.assertNotIn("progress",link())

    def test_subjects_keep_separate_misses_even_for_identical_question_and_session_ids(self):
        for day in (4,5):
            self.grade(day,"check-"+str(day),"incorrect")
            self.progress["quiz_attempts"][-1]["error_type"]="application"
        self.peer["quiz_attempts"]=copy.deepcopy(self.progress["quiz_attempts"])
        self.peer["learning_evidence"]=copy.deepcopy(self.progress["learning_evidence"])
        for attempt in self.peer["quiz_attempts"][-2:]:
            attempt["error_type"]="metacognitive"
        self.grade(6,"latest")
        body = self.bind()
        other, = self.post("compare", **self.choose(body,"ethics"))["methods"]
        own, = self.methods()
        self.assertEqual(other["progress"],dict(recurring={"metacognitive":2},independentRun=0,setback=True))
        self.assertEqual(own["progress"],dict(recurring={"application":2},independentRun=1,setback=False))
        self.assertEqual([own["report"],other["report"]],["helped","not_helped"])

    @patch("teaching_transfer.inspect_source")
    def test_recheck_edition_after_selection_and_during_final_authorization(self, inspect):
        body = self.lesson()
        self.books[1]["title"]=self.books[0]["title"]
        preview = self.post("compare", **body, peer="math")
        self.assertEqual(preview["goals"],[dict(id="shared",name="Foundation")])
        query = self.choose(body, "math")
        self.books[0]["revision"] += 1
        self.post("compare",409,**query)
        fresh = self.choose(body, "math")
        self.assertEqual(self.post("compare",**fresh)["report"],"helped")
        inspect.reset_mock()
        def change(*args):
            if inspect.await_count == 3:
                self.books[0]["revision"] += 1
        inspect.side_effect = change
        self.post("compare",409,**fresh)
        self.assertGreaterEqual(inspect.await_count,3)
        self.sources[0]["source_id"]="book-b"
        self.assertEqual(self.post("compare", **body, peer="math")["goals"],[])

    def test_unrelated_objective_in_session_and_visual_assistance_prevent_credit(self):
        def link():
            return self.post("window", **self.scope, objective="shared", linked=True)["linked"][0]
        self.progress["quiz_attempts"][1]["visual_context"] = {"hints_used":1}
        self.assertEqual(link()["latest"], "uncertain")
        self.progress["quiz_attempts"][0]["visual_context"] = {"hints_used":2}
        self.assertNotIn("latest", link())
        self.progress["quiz_attempts"][0].pop("visual_context")
        self.goals.append(dict(id="other", name="Not linked"))
        self.grade(2, "secret1", objective="other")
        self.assertNotIn("latest", link())
        self.assertNotIn("method", link())

    def bind(self):
        key = self.post("save", accessRevision=1, revision=2, subject=None, name="Ethics", values=dict(pace="step"))["focus"]
        self.assign(self.scope, self.choice)
        self.assign(self.other, key)
        return self.request(self.scope)

    def test_subjects_are_explicit_separate_and_exclusions_follow_the_report(self):
        self.assertFalse(self.post("compare", **self.request(self.scope))["paths"])
        body = self.bind()
        self.assertEqual(self.post("compare", **body)["paths"], [dict(id="ethics", name="Ethics", subject="Ethics")])
        query = self.choose(body, "ethics")
        original = copy.deepcopy(self.peer)
        result = self.post("compare", **query)
        self.assertEqual(result["methods"][0]["report"], "not_helped")
        self.assertEqual(self.methods()[0]["report"], "helped")
        self.assertNotRegex(str(result["methods"]), "token|secret|private|turn-|session_id")
        self.method_request.update(self.other)
        self.post("method-choice", **dict(self.decision(), **self.other))
        self.post("compare", 409, **query)
        result = self.post("compare", **self.choose(self.request(self.scope), "ethics"))
        self.assertEqual(result["methods"], [])
        self.assertEqual(self.peer, original)

    def test_reassign_during_comparison_requires_fresh_subject_choices_and_keeps_native_grades(self):
        body = self.bind()
        query = self.choose(body, "ethics")
        original = copy.deepcopy(self.peer)
        # Another session changes the assignment while the assessment is read.
        self.after = lambda: self.assign(self.other,self.choice)
        self.post("compare",409,**query)
        self.after = None
        self.post("compare",409,**query)
        self.assertEqual(self.post("compare", **self.request(self.scope))["paths"],[])
        self.assertEqual(self.peer,original)
        self.assertEqual(self.methods()[0]["report"],"helped")

    @patch("teaching_transfer.inspect_source")
    def test_older_patterns_cannot_override_new_assistance_or_reopen_corrected_feedback(self, inspect):
        body = self.lesson()
        for day in (4,5):
            self.grade(day,"uncertain-"+str(day),"incorrect")
            self.progress["quiz_attempts"][-1]["error_type"]="deviation"
        self.grade(6,"latest")
        query = self.choose(body,"math")
        value = self.post("compare",**query)
        self.assertEqual(value["progress"],dict(recurring={"deviation":2}, independentRun=1,setback=False))
        self.assertEqual(value["report"],"helped")
        self.notes["private key"]["updated_at"] = 100+7*86400
        self.notes["private key"]["outcome"] = "not_helped"
        self.revision += 1
        self.progress["version"] = self.revision
        self.post("compare",409,**query)
        fresh = self.choose(body,"math")
        corrected = self.post("compare",**fresh)
        self.assertNotIn("report",corrected)
        self.assertEqual(corrected["progress"],value["progress"])
        self.progress["quiz_attempts"][-1]["visual_context"] = {"hints_used":1}
        assisted = self.post("compare",**fresh)
        for key in ("after","progress","method","report"):
            self.assertNotIn(key,assisted)

    def test_disallow_self_comparison_and_pause_while_reading(self):
        body = self.bind()
        self.post("compare", 409, **body, peer="math")
        self.post("compare", 400, **body, peer="ethics", point="shared")
        query = self.choose(body, "ethics")
        self.after = lambda: self.post("pause", **self.other, accessRevision=1, paused=True)
        self.post("compare", 409, **query)
        self.after = None
        self.calls.clear()
        self.assertEqual(self.post("compare", **self.request(self.scope))["paths"], [])
        self.assertFalse(any("ethics" in path for path in self.calls))

    def lesson(self):
        slide = dict(id="s", type="slide", content={})
        quiz = dict(id="quiz", type="quiz", content=dict(questions=[dict(id="1", type="single", question="Recall?")]))
        stage = NativePointer.from_payload(self.stage)
        self.doc = dict(stage=dict(id=stage.reference.id), scenes=[slide, quiz])
        version = "quiz-v1-"+digest([["1","single","Recall?",None,None,None,1,None,None]])
        claims = [dict(scene="s", stamp=scene_stamp(slide),
                       origin=dict(source=self.f.pointer("tutor","book","book-"+k,"study"))) for k in ("a","c")]
        saved = dict(claims=claims, quiz="quiz", quizStamp=scene_stamp(quiz), relation=None, stamp=lesson_stamp(self.doc))
        self.base.vault.put(self.base.owner, KIND, lesson_key(stage), saved, 0)
        return self.request(dict(recipient=self.stage), scene="quiz", version=version)

    @patch("teaching_transfer.inspect_source")
    def test_quiz_requires_same_book_and_a_recent_unassisted_path_result(self, inspect):
        body = self.lesson()
        preview = self.post("compare", **body, peer="math")
        self.assertEqual(preview["goals"], [dict(id="shared", name="Foundation")])
        query = dict(body, peer="math", scope=preview["scope"], point="shared")
        self.post("compare", 409, **dict(query, point="elsewhere"))
        value = self.post("compare", **query)
        self.assertEqual(value["books"], ["Book a"])
        self.assertTrue(value["additional"])
        self.assertEqual(value["after"], 86500000)
        self.assertEqual(value["method"], "worked")
        self.assertNotRegex(str(value),"secret|private|session_id|question_id|feedback|book-a")
        self.assertGreaterEqual(inspect.await_count, 4)
        self.grade(4, "later", hints=1)
        self.assertNotIn("after", self.post("compare", **query))
        self.grade(5, "mixed")
        self.grade(6, "mixed", objective="elsewhere")
        self.assertNotIn("after", self.post("compare", **query))
        self.books.pop(0)
        self.post("compare", 409, **query)

    @patch("teaching_transfer.inspect_source")
    def test_exclusion_and_lesson_pause_apply_to_both_ends(self, inspect):
        body = self.lesson()
        query = self.choose(body, "math")
        self.assertEqual(self.post("compare", **query)["method"], "worked")
        self.post("method-choice", **self.decision())
        self.post("compare", 409, **query)
        def fresh():
            return self.choose(self.request(dict(recipient=self.stage), scene="quiz",
                                            version=body["version"]), "math")
        updated = self.post("compare", **fresh())
        self.assertNotIn("method", updated)
        self.assertIn("after", updated)
        self.post("pause", recipient=self.stage, accessRevision=1, paused=True)
        self.post("pause", recipient=self.stage, accessRevision=2, paused=False)
        self.assertNotIn("after", self.post("compare", **fresh()))

    @patch("teaching_transfer.inspect_source")
    def test_reject_edited_scene_changed_quiz_or_lost_book_access(self, inspect):
        body = self.lesson()
        self.post("compare", 409, **dict(body, version="quiz-v1-"+"0"*64))
        self.doc["scenes"][0]["title"]="Edited"
        self.post("compare", 409, **body)
        self.doc["scenes"][0].pop("title")
        inspect.side_effect = HTTPException(403, "Unavailable")
        self.post("compare", 403, **body)
        self.post("pause", recipient=self.stage, accessRevision=1, paused=True)
        inspect.reset_mock()
        self.post("compare", 409, **body)
        inspect.assert_not_called()
