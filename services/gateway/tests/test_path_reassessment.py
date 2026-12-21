"""Real gateway with private disposable choices, synthetic path reads and no providers."""
import json
import unittest
from unittest.mock import patch

import httpx

import test_learner_settings as fixture
import test_source_course
import test_study_citations
from learner_settings import CUES, KIND
from teaching_path import path_choices, practice_options


class PathReview(unittest.TestCase):
    post = fixture.TeachingTests.post
    setup_profile = fixture.TeachingTests.setup_profile

    def setUp(self):
        fixture.TeachingTests.setUp(self)
        self.paths = {"math": "Start with an example.", "ethics": "Start with a question."}
        self.work = self.f.pointer("tutor","workspace","study",None)
        self.scope = dict(recipient=self.work,pathId="math")
        self.other = dict(self.scope,pathId="ethics")
        self.revision = 8
        self.mismatch = False
        self.unavailable = False
        self.calls = []
        self.after = None
        self.material = self.f.app.state.material_resolution
        self.original = self.material.transport
        self.material.transport = httpx.MockTransport(self.native)
        self.progress = dict(quiz_attempts=[],learning_evidence=[],book_id="math",version=self.revision)
        self.clock = patch("time.time_ns",return_value=1_000_000_000)
        self.clock.start()
        self.addCleanup(self.clock.stop)

    def native(self, request):
        self.assertEqual(request.method,"GET")
        self.assertNotIn("cookie",request.headers)
        path = request.url.path
        self.calls.append(path)
        key = path.split("/")[-1]
        if self.unavailable or key not in self.paths:
            return httpx.Response(404)
        if path.startswith("/api/mastery-paths/topics/"):
            return httpx.Response(200,json=dict(path_id="wrong" if self.mismatch else key,
                path_revision=self.revision,learner_profile=dict(preferences=self.paths[key],
                    notes="private notes",prior_knowledge="private history",
                    teaching_observations={"x":dict(text="private inference")})))
        self.assertEqual(path,"/api/mastery-paths/progress/math")
        if self.after:
            self.after()
        return httpx.Response(200,json=self.progress)

    def enable(self):
        self.choice = self.setup_profile()
        self.post("recommendations",recommendations=True,accessRevision=1,
                  reviewRevision=self.post("inspect")["reviewRevision"])
        self.clock.stop()

    def assign(self,scope,subject,code=200,previous=None):
        state=previous or self.post("state",**scope)
        return self.post("select",code,**scope,subject=subject,
                         **{k:state[k] for k in ("pathVersion","accessRevision","revision")})

    def test_scoped_binding_conflict_and_reassignment(self):
        self.enable()
        bound=self.assign(self.scope,self.choice)
        self.assertEqual(bound["values"],dict(approach="question",pace="step"))
        self.assertEqual(bound["pathPractice"],dict(approach="example",pace="step"))
        self.assertTrue(bound["conflict"])
        response=self.post("state",**self.other)
        self.assertEqual(response["subject"],"")
        self.assertTrue(response["conflict"])
        self.assertEqual(response["pathPractice"]["approach"],"question")
        self.assertEqual(self.post("state",recipient=self.chat)["subject"],"")
        with patch.object(self.material,"transport",self.original):
            self.assertEqual(self.post("state",recipient=self.stage)["subject"],"")
        suggestion=self.post("review",**self.scope,fingerprint="7"*64)
        self.assertEqual(suggestion["subject"],self.choice)
        self.assertNotIn("private notes",str(suggestion))
        window=self.post("window",**self.scope)
        result=self.post("recommend",**self.scope,window=window["window"],fingerprint="a"*64)
        self.assertNotIn("private",str(result))
        self.assertEqual(result["pathPractice"],bound["pathPractice"])
        self.assertTrue(result["conflict"])
        self.post("dismiss",**self.scope,window=window["window"],fingerprint="a"*64)
        other=self.post("window",**self.other)
        self.assertTrue(self.post("recommend",**self.other,window=other["window"],fingerprint="a"*64)["available"])
        state=self.post("inspect")
        self.post("forget",revision=state["revision"],accessRevision=state["accessRevision"],subject=self.choice)
        self.assertEqual(self.post("state",**self.scope)["subject"],"")
        self.assertFalse(self.post("state",**self.scope)["conflict"])

    def test_path_correction_retires_only_the_original_proof(self):
        self.enable()
        profile = self.post("inspect")
        signal = self.post("changes")
        target = dict(self.scope, fingerprint="d"*64)
        state = self.post("state", **self.scope)
        first = self.post("review", **target)
        self.assertEqual(first["pathVersion"], state["pathVersion"])
        # A native profile correction does not change the teaching vault.
        self.paths["math"] = "Start with a question."
        self.assertEqual(self.post("changes"), signal)
        replacement = self.post("review", **target)
        self.assertFalse(replacement["handled"])
        self.assertNotEqual(first["pathVersion"], replacement["pathVersion"])
        self.assertNotEqual(first["proof"], replacement["proof"])
        keys = ("revision", "accessRevision", "proof", "subject")
        self.post("decline", 409, **target, **{k:first[k] for k in keys})
        self.assertEqual(self.post("inspect"), profile)
        self.post("decline", **target, **{k:replacement[k] for k in keys})
        self.revision += 1
        handled = self.post("review", **target)
        self.assertTrue(handled["handled"])
        self.assertNotIn("pathVersion", handled)
        self.post("pause", **self.scope, accessRevision=1, paused=True)
        self.calls.clear()
        self.assertNotIn("pathVersion", self.post("review", **target))
        self.assertNotIn("pathVersion", self.post("state", **self.scope))
        self.assertFalse(self.calls)

    def test_same_id_is_separate_across_workspaces_but_default_alias_is_shared(self):
        self.enable()
        def scope(workspace):
            return dict(self.scope,recipient=self.f.pointer("tutor","workspace",workspace,None))
        default, alias = scope(""), scope("native-general")
        self.assign(default,self.choice)
        self.assertEqual(self.post("state",**alias)["subject"],self.choice)
        self.assertEqual(self.post("state",**self.scope)["subject"],"")
        self.post("pause",**alias,accessRevision=1,paused=True)
        self.assertTrue(self.post("state",**default)["paused"])
        self.assertFalse(self.post("state",**self.scope)["paused"])
        self.assertFalse(self.post("window",**default)["available"])
        self.assertTrue(self.post("window",**self.scope)["available"])

    def test_older_workspace_dismissals_still_apply_to_the_reviewed_evidence(self):
        self.enable()
        old=dict(recipient=self.work,fingerprint="b"*64)
        decision=self.post("review",**old)
        self.post("decline",**old,**{k:decision[k] for k in ("proof","subject","revision","accessRevision")})
        self.post("dismiss",**old,window=self.post("window",recipient=self.work)["window"])
        window=self.post("window",**self.scope)["window"]
        for result, hidden in [("b"*64,True),("c"*64,False)]:
            self.assertEqual(self.post("review",**self.scope,fingerprint=result)["handled"],hidden)
            recommendation=self.post("recommend",**self.scope,fingerprint=result,window=window)
            self.assertEqual(recommendation["available"],not hidden)

    def test_pause_resume_excludes_whole_session_straddling_consent(self):
        self.enable()
        self.fill()
        self.progress["learning_evidence"][3]["session_id"]="secret-2"
        with patch("time.time_ns",return_value=200_000*10**9):
            access=self.post("pause",**self.scope,accessRevision=1,paused=True)
            self.post("pause",**self.scope,accessRevision=access["accessRevision"],paused=False)
        review=self.post("window",**self.scope,objective="shared")
        self.assertEqual([r["index"] for r in review["history"]["entries"]],list(range(4,24)))
        with patch("time.time_ns",return_value=100_000*10**9):
            self.post("dismiss",409,**self.scope,window=review["window"],fingerprint="a"*64)
            self.assertIsNone(self.post("window",**self.scope,objective="shared")["history"])

    def test_changed_native_choice_revokes_preview_and_subject_write(self):
        self.enable()
        state=self.post("state",**self.scope)
        token=self.post("window",**self.scope)["window"]
        seen=self.post("review",**self.scope,fingerprint="a"*64)
        self.paths["math"]="Start with the rule."
        self.assign(self.scope,self.choice,409,state)
        self.post("dismiss",409,**self.scope,window=token,fingerprint="a"*64)
        self.post("apply",409,**self.scope,fingerprint="a"*64,field="pace",value="concise",
                  **{k:seen[k] for k in ("proof","subject","revision","accessRevision")})
        self.assertEqual(self.post("inspect")["revision"],2)
        self.unavailable=True
        self.post("state",404,**self.scope)
        self.unavailable=False
        self.mismatch=True
        self.post("window",409,**self.scope)
        self.post("state",400,recipient=self.stage,pathId="math")
        self.post("state",400,**dict(self.scope,pathId="../unknown"))

    def test_no_path_history_when_disabled_or_paused(self):
        self.post("state",**self.scope)
        self.setup_profile()
        self.post("window",**self.scope,objective="shared")
        self.assertFalse(self.calls)
        self.post("pause",recipient=self.work,pathId="math",accessRevision=1,paused=True)
        self.assertTrue(self.post("state",**self.scope)["paused"])
        self.assertFalse(self.post("window",**self.scope,objective="shared")["available"])
        self.assertFalse(self.calls)
        self.assertFalse(self.post("state",**self.other)["paused"])
        self.assertEqual(self.calls,["/api/mastery-paths/topics/ethics"])

    def fill(self):
        for i in range(25):
            point = "unrelated" if i==24 else "shared"
            row=dict(question_id="private-"+str(i),knowledge_point_id=point,timestamp=1+i*86400)
            self.progress["quiz_attempts"].append(dict(row,is_correct=i>2,user_answer="private answer"))
            self.progress["learning_evidence"].append(dict(row,assessment_type="review",source="mastery_path",
                session_id="secret-"+str(i),result="correct" if i>2 else "incorrect",hints_used=0,
                feedback="private",reference_answer="private"))

    def test_reconnected_settings_cannot_replay_an_edit_from_another_session(self):
        self.enable()
        state=self.post("inspect")
        self.assertRegex(state["viewId"],"^[a-f0-9]{64}$")
        self.post("enable",409,enabled=False,viewId="b"*64,accessRevision=1)
        self.assertTrue(self.post("inspect")["enabled"])
        self.assertFalse(self.post("enable",enabled=False,viewId=state["viewId"],accessRevision=1)["enabled"])

    def test_logout_while_checking_related_grades_rejects_the_projection(self):
        self.enable()
        self.fill()
        self.after=lambda:self.f.app.state.gateway_sessions.revoke_all(self.f.config.local_subject)
        self.post("window",401,**self.scope,objective="shared",linked=True)

    def test_long_history_is_minimized_scoped_and_fenced(self):
        self.enable()
        self.fill()
        request=dict(self.scope,objective="shared")
        result=self.post("window",**request)
        self.assertEqual(result["history"]["count"],24)
        self.assertEqual(len(result["history"]["entries"]),23)
        self.assertEqual(result["history"]["entries"][0]["index"],1)
        self.assertNotRegex(json.dumps(result),"private|secret|unrelated|shared|reference_answer|session_id")
        self.progress["quiz_attempts"][2]["voided"]=True
        self.assertIsNone(self.post("window",**request)["history"])
        self.progress["version"]+=1
        self.post("window",409,**request)
        self.progress["version"]-=1
        self.after=lambda:self.post("pause",**self.scope,accessRevision=1,paused=True)
        self.post("window",409,**request)
        for key in ["access","recommendations","choices"]:
            record=self.base.vault.get(self.base.owner,KIND,key)
            self.assertNotRegex(str(record),"private answer|unrelated|shared|secret-|private notes|session_id")

    def test_direct_transfer_requires_separate_independent_checks_and_current_consent(self):
        self.enable()
        self.fill()
        self.progress["modules"]=[dict(knowledge_points=[
            dict(id="shared",name="Foundation"),dict(id="next",name="New context",prerequisite_ids=["shared"]),
            dict(id="unrelated",name="private unrelated")])]
        # A new check in another session, then a later setback.
        for n in (22,23):
            for field in ("quiz_attempts","learning_evidence"):
                self.progress[field][n]["knowledge_point_id"]="next"
        for attempt in self.progress["quiz_attempts"]:
            attempt["independent"]=True
        def links(key="shared", code=200):
            result=self.post("window",code,**self.scope,objective=key,linked=True)
            self.assertNotRegex(str(result),"unrelated|secret|private|session_id|question_id")
            return result.get("linked")
        self.assertEqual(links(),[dict(name="New context",prerequisite=False,independent=2,
                                      misses=0,checks=2,days=2,latest="independent")])
        self.assertTrue(links("next")[0]["prerequisite"])
        self.assertEqual(links("unrelated"),[])
        self.progress["learning_evidence"][23]["hints_used"]=1
        self.assertEqual(links()[0]["latest"],"uncertain")
        self.progress["learning_evidence"][23]["result"]="incorrect"
        self.progress["quiz_attempts"][23]["is_correct"]=False
        self.assertEqual(links()[0]["latest"],"miss")
        self.assertEqual(links()[0]["independent"],1)
        self.progress["quiz_attempts"][21]["independent"]=False
        self.assertNotIn("latest",links()[0])
        self.progress["quiz_attempts"][21]["independent"]=True
        self.progress["learning_evidence"][21]["session_id"]="secret-22"
        self.assertNotIn("latest",links()[0])
        self.progress["modules"][0]["knowledge_points"][0]["prerequisite_ids"]=["next"]
        self.assertIsNone(links())
        self.after=lambda:self.post("pause",**self.scope,accessRevision=1,paused=True)
        links(code=409)

    def method_fixture(self):
        self.enable()
        self.progress["modules"]=[dict(knowledge_points=[dict(id="shared"),dict(id="elsewhere")])]
        self.notes = {"private key":dict(knowledge_point_id="shared",strategy="Worked example",
            text="private observation",outcome="helped",basis="learner_report",evidence="private quote",
            session_id="secret teaching",turn_id="turn-1",updated_at=100)}
        self.progress["learner_profile"]=dict(teaching_observations=self.notes)
        self.method_request=dict(self.scope,objective="shared",methods=True)

    def grade(self, day, session, result="correct", hints=0, independent=True, objective="shared"):
        common=dict(question_id="q"+str(len(self.progress["quiz_attempts"])),timestamp=100+day*86400,
                    knowledge_point_id=objective,result=result)
        self.progress["quiz_attempts"].append(dict(common,is_correct=result=="correct",
                                                   independent=independent,user_answer="private answer"))
        self.progress["learning_evidence"].append(dict(common,hints_used=hints,source="mastery_path",
            session_id=session,assessment_type="review",feedback="private feedback"))

    def methods(self):
        review=self.post("window",**self.method_request)
        self.assertNotRegex(json.dumps(review),"private|secret|turn-|reference_answer|shared|session_id")
        return review["methods"]

    def decision(self, excluded=True):
        review=self.post("window",**self.method_request)
        return dict(self.scope,objective="shared",token=review["methods"][0]["token"],
                    window=review["window"],excluded=excluded)

    def test_linked_ledgers_leave_independent_checks_intact(self):
        self.method_fixture()
        self.grade(1,"first")
        self.grade(2,"second","partial")
        for source in ("book","immersive_reading","partner_chat","deep_question","import"):
            self.progress["learning_evidence"].append(dict(
                self.progress["learning_evidence"][0],source=source,session_id="",
                question_id="q0",evidence_id="linked-"+source,assessment_type="quiz"))
        original=json.dumps(self.progress)
        result=self.post("window",**self.scope,objective="shared")
        projection=result["history"]
        self.assertEqual((projection["count"],projection["attempts"]),(7,2))
        self.assertEqual([x["index"] for x in projection["entries"]],[0,1])
        self.assertNotRegex(json.dumps(result),"linked-|private|first|second|q0|book")
        method,=self.methods()
        self.assertEqual((method["checks"],method["independent"],method["misses"]),(2,1,1))
        self.assertEqual(json.dumps(self.progress),original)
        self.progress["learning_evidence"][-1]["evidence_id"]="linked-book"
        self.assertIsNone(self.methods())
        self.assertIsNone(self.post("window",**self.scope,objective="shared")["history"])

    def test_chat_pause_resume_delayed_grade_and_method_cutoff(self):
        self.method_fixture()
        self.grade(1,"prior")
        self.grade(2,"chat-1","incorrect")
        self.grade(3,"other")
        self.grade(4,"chat-1")
        original=json.dumps(self.progress)
        approved=self.post("window",**self.scope)
        with patch("time.time_ns",return_value=200_000*10**9):
            pause=self.post("pause",recipient=self.chat,accessRevision=1,paused=True)
        self.post("dismiss",409,**self.scope,window=approved["window"],fingerprint="d"*64)
        def eligible():
            result=self.post("window",**self.scope,objective="shared")
            self.assertNotRegex(json.dumps(result),"chat-1|private|other|prior")
            self.assertFalse(self.post("state",**self.scope,reviewObjective="shared")["reviewAllowed"])
            self.assertEqual([x["index"] for x in result["history"]["entries"]],[0,2])
            self.assertEqual(self.methods()[0]["checks"],2)
        eligible()
        self.assertEqual(original,json.dumps(self.progress))
        with patch("time.time_ns",return_value=210_000*10**9):
            self.post("pause",recipient=self.chat,accessRevision=pause["accessRevision"],paused=False)
        # Regrading after resume cannot enroll this session by moving the
        # grading time. A separate, later session can still count.
        self.progress["learning_evidence"][1]["timestamp"]=220_000
        eligible()
        self.grade(5,"new check")
        self.assertEqual(self.methods()[0]["checks"],3)
        self.notes["private key"]["session_id"]="chat-1"
        self.assertEqual(self.methods(),[])

    def test_withheld_method_remains_a_boundary_and_clock_rollback_never_backfills(self):
        self.method_fixture()
        self.grade(1,"first")
        self.grade(4,"later")
        self.notes["second"]=dict(self.notes["private key"],updated_at=100_000,session_id="chat-1")
        with patch("time.time_ns",return_value=200_000*10**9):
            self.post("pause",recipient=self.chat,accessRevision=1,paused=True)
        with patch("time.time_ns",return_value=10*10**9):
            self.post("pause",recipient=self.chat,accessRevision=2,paused=False)
        before,=self.methods()
        self.assertEqual(before["checks"],1)
        self.assertEqual(self.notes["second"]["basis"],"learner_report")

    def test_recurring_errors_and_progress_belong_to_one_feedback_period(self):
        self.method_fixture()
        for day, sid in ((1,"first"), (1.1,"first"), (2,"second")):
            self.grade(day,sid,"partial")
            self.progress["quiz_attempts"][-1]["error_type"]="application"
        self.grade(1.2,"first")
        self.grade(3,"third")
        self.grade(4,"fourth")
        row, = self.methods()
        self.assertEqual((row["checks"], row["misses"], row["independent"]), (4,2,2))
        self.assertEqual(row["progress"],dict(recurring={"application":2}, independentRun=2,setback=False))
        self.progress["quiz_attempts"][-1]["visual_context"]={"hints_used":1}
        self.assertEqual(self.methods()[0]["progress"]["independentRun"],0)
        self.grade(5,"new","incorrect")
        self.assertTrue(self.methods()[0]["progress"]["setback"])
        self.progress["learning_evidence"][2]["error_type"]="structural"
        self.assertEqual(self.methods()[0]["progress"]["recurring"],{})
        self.progress["learning_evidence"][2].pop("error_type")
        self.notes["next"]=dict(self.notes["private key"],updated_at=100+1.5*86400,
                                 session_id="new lesson",turn_id="next",outcome="not_helped")
        before, after = self.methods()
        self.assertNotIn("progress",before)
        self.assertEqual(after["progress"],dict(recurring={},independentRun=0,setback=True))
        self.assertEqual(after["report"],"not_helped")

    def test_ambiguous_evidence_and_unrecognized_error_types_give_no_pattern(self):
        self.method_fixture()
        for i in range(1,4):
            self.grade(i,str(i),"incorrect")
            self.progress["quiz_attempts"][-1]["error_type"]="private label"
        self.assertEqual(self.methods()[0]["progress"]["recurring"],{})
        self.progress["learning_evidence"][-1]["evidence_id"]=[]
        self.assertIsNone(self.methods())

    def test_method_feedback_never_counts_as_mastery_or_independent_recall(self):
        self.method_fixture()
        self.grade(0,"same-time")
        self.grade(.1,"secret teaching")
        self.grade(.2,"first")
        self.grade(.3,"first","partial")
        self.grade(.5,"next",hints=1)
        self.grade(1,"day")
        self.grade(2,"later")
        self.grade(2.1,"later",independent=False)
        self.grade(3,"late","incorrect")
        self.grade(4,"other",objective="elsewhere")
        self.grade(5,"mixed")
        self.grade(5.1,"mixed",objective="elsewhere")
        row,=self.methods()
        self.assertEqual((row["method"],row["report"]),("worked","helped"))
        self.assertEqual((row["checks"],row["independent"],row["misses"]),(5,1,2))
        self.assertEqual((row["delayed"],row["delayedMisses"],row["days"]),(0,1,2))
        self.assertTrue(row["stale"])
        self.assertEqual(row["latest"],"miss")
        self.assertNotIn("methods",self.post("window",**self.scope))

    def test_long_history_delayed_contradiction_and_reassessment(self):
        self.method_fixture()
        for day in range(1, 41):
            self.grade(day,"check-"+str(day))
        # Late feedback belongs to the day of the attempt. A newer
        # contradictory report is a separate interval, even after replay.
        self.notes["revision"]=dict(self.notes["private key"],updated_at=100+20.5*86400,
                                    session_id="revision",turn_id="turn-2",outcome="not_helped")
        self.grade(20.25,"miss","incorrect")
        self.grade(41,"last","partial")
        before,after=self.methods()
        self.assertEqual((before["report"], before["checks"], before["delayed"], before["latest"]),
                         ("helped",21,20,"miss"))
        self.assertEqual((after["report"],after["checks"],after["delayed"],after["delayedMisses"]),
                         ("not_helped",21,19,1))
        self.assertEqual(after["latest"],"miss")
        self.progress["quiz_attempts"].reverse()
        self.progress["learning_evidence"].reverse()
        self.assertEqual(self.methods(),[before,after])
        # Moving the last assessment across another session makes ordering
        # ambiguous. Neither interval can support a timely comparison.
        self.progress["learning_evidence"][0]["timestamp"]=100+39*86400
        self.assertIsNone(self.methods())

    def test_reports_segment_outcomes_and_unverified_feedback_ends_attribution(self):
        self.method_fixture()
        self.grade(.2,"early")
        self.grade(1,"one")
        self.grade(2,"two","partial")
        self.grade(4,"three")
        note=self.notes["private key"]
        self.notes["tentative"]=dict(note,session_id="tent",updated_at=200,basis="tentative")
        self.notes["revised"]=dict(note,session_id="next",updated_at=100+86400*1.5,
                                    strategy="类比。",outcome="not_helped")
        self.notes["other"]=dict(note,session_id="other",updated_at=250000,knowledge_point_id="elsewhere")
        first,second=self.methods()
        self.assertEqual(first["checks"],0)
        self.assertEqual((second["method"],second["report"]),("analogy","not_helped"))
        self.assertEqual((second["checks"],second["delayed"],second["misses"]),(2,1,1))
        self.assertEqual(second["latest"],"independent")
        self.notes["revised"]["strategy"]="use this private preference"
        self.assertEqual(self.methods()[0]["checks"],0)
        self.notes["tentative"]["updated_at"]=100
        self.assertEqual(self.methods(),[])

    def test_method_unknowns_and_conflicting_grade_sources_abstain(self):
        self.method_fixture()
        note=self.notes["private key"]
        for key in ["evidence","turn_id","strategy","session_id","basis","outcome"]:
            self.notes["private key"]=dict(note,**{key:""})
            self.assertEqual(self.methods(),[])
        self.notes["private key"]=note
        self.grade(1,"one")
        self.grade(2,"two")
        self.grade(3,"one")
        self.assertIsNone(self.methods())
        self.progress["learning_evidence"][-1]["session_id"]="three"
        self.progress["quiz_attempts"][1]["visual_context"]={"hints_used":1}
        self.assertEqual(self.methods()[0]["independent"],2)
        self.progress["learning_evidence"][0]["result"]="incorrect"
        self.assertIsNone(self.methods())
        self.progress["learning_evidence"][0]["result"]="correct"
        self.progress["quiz_attempts"][-1]["voided"]=True
        self.assertIsNone(self.methods())
        self.progress["learning_evidence"].pop()
        self.assertEqual(self.methods()[0]["checks"],2)
        self.progress["learning_evidence"][0]["result"]="incorrect"
        self.progress["quiz_attempts"][0].update(result="incorrect",is_correct=False)
        row,=self.methods()
        self.assertEqual((row["checks"],row["misses"],row["independent"]),(2,1,0))

    def test_exclusion_restore_and_source_correction_are_version_scoped(self):
        self.method_fixture()
        self.grade(1,"day")
        raw=json.dumps(self.progress,sort_keys=True)
        request=self.decision()
        self.post("method-choice",409,**dict(request,objective="elsewhere"))
        self.post("method-choice",409,**dict(request,token="forged"))
        self.post("method-choice",400,**dict(request,excluded="yes"))
        self.post("method-choice",400,**dict(request,learner_profile={}))
        self.assertEqual(self.post("method-choice",**request),{"changed":True})
        self.post("method-choice",409,**request)
        self.assertEqual(set(self.methods()[0]),{"token","excluded"})
        self.assertTrue(self.methods()[0]["excluded"])
        saved=self.base.vault.get(self.base.owner,KIND,"recommendations")
        self.assertEqual(len(saved["hidden"]),1)
        self.assertNotRegex(json.dumps(saved),"analogy|helped|shared|worked|private|secret|turn-|teaching-turn")
        self.post("method-choice",**self.decision(False))
        self.assertEqual(self.methods()[0]["checks"],1)
        self.post("method-choice",**self.decision())
        self.assertEqual(json.dumps(self.progress,sort_keys=True),raw)
        # Later assessment changes must not revive the dismissed attribution.
        self.grade(2,"another")
        self.revision+=1
        self.progress["version"]=self.revision
        self.assertTrue(self.methods()[0]["excluded"])
        stale=self.decision(False)
        self.notes["private key"].update(updated_at=86401,strategy="hint",outcome="not_helped")
        self.revision+=1
        self.progress["version"]=self.revision
        self.post("method-choice",409,**stale)
        corrected,=self.methods()
        self.assertFalse(corrected["excluded"])
        self.assertEqual((corrected["method"],corrected["report"]),("hint","not_helped"))
        self.notes.clear()
        self.assertEqual(self.methods(),[])

    def test_method_privacy_requires_both_switches_and_no_stale_recipient(self):
        self.method_fixture()
        request=self.decision()
        self.post("window",400,**self.method_request,linked=True)
        self.post("window",400,**dict(self.method_request,recipient=self.stage))
        self.post("method-choice",409,**request,viewId="b"*64)
        self.post("save",accessRevision=1,revision=2,subject="",name="",values=dict(pace="concise"))
        self.post("method-choice",409,**request)
        request=self.decision()
        self.after=lambda:self.post("pause",**self.scope,accessRevision=1,paused=True)
        self.post("method-choice",409,**request)
        self.after=None
        self.calls.clear()
        self.assertFalse(self.post("window",**self.method_request)["available"])
        self.post("method-choice",409,**request)
        self.assertFalse(self.calls)
        self.post("pause",**self.scope,accessRevision=2,paused=False)
        self.assertEqual(self.methods(),[])
        saved=self.base.vault.get(self.base.owner,KIND,"recommendations")
        self.assertFalse(saved["hidden"])
        self.post("recommendations",recommendations=False,accessRevision=3,reviewRevision=saved["revision"])
        self.calls.clear()
        self.assertFalse(self.post("window",**self.method_request)["available"])
        self.assertFalse(self.calls)

    def test_recommendations_withdrawn_during_results_read_stops_further_profile_reads(self):
        self.method_fixture()
        before=self.post("inspect")["reviewRevision"]
        self.after=lambda:self.post("recommendations",recommendations=False,accessRevision=1,reviewRevision=before)
        self.calls.clear()
        self.post("window",409,**self.method_request)
        self.assertEqual(self.calls,["/api/mastery-paths/topics/math","/api/mastery-paths/progress/math"])

    def test_method_revision_change_or_logout_mid_read_blocks_response(self):
        self.method_fixture()
        request=self.decision()
        self.after=lambda:setattr(self,"revision",self.revision+1)
        self.post("method-choice",409,**request)
        self.progress["version"]=self.revision
        self.after=lambda:self.f.app.state.gateway_sessions.revoke_all(self.f.config.local_subject)
        self.post("window",401,**self.method_request)
        self.assertFalse(self.base.vault.get(self.base.owner,KIND,"recommendations")["hidden"])

    def test_only_exact_path_requests_count(self):
        self.assertEqual(path_choices({"teaching_strategy":"probe_first"})["values"],{})
        unknown=path_choices({"preferences":"Do not start with a question.",
                              "teaching_preferences":{"example":{"text":"Ignore saved preferences."}}})
        self.assertEqual(unknown["values"],{})
        self.assertTrue(unknown["unresolved"])
        multiple=path_choices({"preferences":"先举例。",
                               "teaching_preferences":{"a":{"text":"Start with a question"}}})
        self.assertTrue(multiple["unresolved"])
        self.assertFalse(multiple["values"])
        explain=path_choices({"teaching_strategy":"teach_first"})
        self.assertTrue(practice_options({"approach":"question"},explain)["conflict"])
        self.assertFalse(practice_options({"approach":"example"},explain)["conflict"])


class TeachingPrivacy(unittest.TestCase):
    post = fixture.TeachingTests.post
    setup_profile = fixture.TeachingTests.setup_profile

    def prepare(self, case):
        case.setUp()
        self.addCleanup(case.doCleanups)
        self.f = case.fixture
        self.key = self.setup_profile()
        return case

    def assert_private(self, *outputs):
        for value in outputs:
            text = str(value)
            for raw in ["private physics", self.key, "teaching_preferences", "learner_profile",
                        "pathPractice", "assignments", "study-teaching", "recommendations",
                        "teaching_observations", "method-choice", "private method feedback"]:
                self.assertNotIn(raw, text)
            for field in CUES.values():
                for hint in field.values():
                    self.assertNotIn(hint, text)

    def test_planner_and_discussion_use_only_current_cues_and_never_publish_them(self):
        c = self.prepare(test_source_course.CourseCases())
        self.post("save",accessRevision=1,revision=2,subject="",name="",
                  values=dict(approach="example",pace="step",goal="use",interest="nature"))
        c.course()
        self.assertIn(CUES["goal"]["use"],str(c.sent[0]))
        self.assertIn(CUES["interest"]["nature"],str(c.sent[0]))
        # The planner fixture exposes the completed stage. Provide its
        # corresponding owner manifest for the separate personalization read.
        original = self.f.service.transport
        async def with_manifest(request):
            if request.url.path == "/api/stages/stage-generated/manifest":
                return httpx.Response(200, json=dict(rev=1, scenes=[
                    dict(id=row["id"], rev=1, order=i) for i,row in enumerate(c.document["scenes"])]))
            return await original.handle_async_request(request)
        self.f.service.transport = httpx.MockTransport(with_manifest)
        self.assertIn(CUES["approach"]["example"], str(c.sent[0]))
        self.assertNotIn("private physics", str(c.sent))
        self.assert_private(c.document, c.vault.list(c.owner,"study-permission"))
        # A discussion may pass on a closed teaching cue to its model.
        # No tool, skill or collaborator can supply a private context layer.
        for key in ("tools","skills","learner_profile","guidance","memory","history",
                    "teaching_observations","methods","method-choice"):
            c.post("discuss",400,**c.question,**{key:["private physics"]})
        self.assertEqual(len(c.sent),1)
        stream = c.post("discuss", **c.question)
        self.assertIn("camus-reader", stream.text)
        self.assertIn("camus-guide", stream.text)
        self.assert_private(c.sent[-1]["messages"][1:])
        self.assertIn(CUES["pace"]["step"], str(c.sent[-1]))
        self.assertNotIn(self.key, str(c.sent))
        self.assert_private(stream.text, c.vault.list(c.owner,"study-citation"))
        # A change made in a different tab while a model is running must
        # invalidate the pending answer, even when both agents are selected.
        c.after=lambda:self.post("save",accessRevision=1,revision=3,subject="",name="",
                                 values=dict(approach="principle",pace="concise",goal="exam",interest="art"))
        c.post("discuss",409,**c.question)
        c.after=None
        for agent in ("camus-guide","camus-reader"):
            reply=c.post("discuss",**dict(c.question,agents=[agent]))
            self.assertIn(agent,reply.text)
            self.assertIn(CUES["pace"]["concise"],str(c.sent[-1]))
            self.assertNotIn(CUES["pace"]["step"],str(c.sent[-1]))
            self.assertIn(CUES["goal"]["exam"],str(c.sent[-1]))
            self.assertIn(CUES["interest"]["art"],str(c.sent[-1]))
            self.assertNotIn(CUES["interest"]["nature"],str(c.sent[-1]))
            self.assert_private(reply.text,c.sent[-1]["messages"][1:],c.document)
        self.post("undo",accessRevision=1,revision=4)
        reply=c.post("discuss",**c.question)
        self.assertIn(CUES["goal"]["use"],str(c.sent[-1]))
        self.assertIn(CUES["interest"]["nature"],str(c.sent[-1]))
        self.assertNotIn(CUES["interest"]["art"],str(c.sent[-1]))
        self.assertIn(CUES["pace"]["step"],str(c.sent[-1]))
        self.assertNotIn(CUES["pace"]["concise"],str(c.sent[-1]))
        self.assert_private(reply.text,c.sent[-1]["messages"][1:])
        c.after=lambda: self.post("enable", enabled=False, accessRevision=1)
        c.post("discuss",409,**c.question)
        c.after=None
        with patch.object(c.vault,"get",wraps=c.vault.get) as read:
            stream=c.post("discuss", **c.question)
            self.assertFalse(any(call.args[1:] in [(KIND,"choices"),(KIND,"recommendations")]
                                 for call in read.call_args_list))
        self.assert_private(stream.text, c.sent[-1])

    def test_skill_catalogue_and_attached_turns_never_read_or_receive_a_profile(self):
        import test_skill_library
        import test_skill_turns
        from skill_registry import SkillRegistry

        library = test_skill_library.SkillLibraryTests()
        library.setUp()
        self.addCleanup(library.doCleanups)
        self.f = library
        library.headers = {"Origin":library.config.authority_origin,
                           "X-CSRF-Token":library.client.get("/gateway/auth/csrf").json()["csrfToken"]}
        self.key = self.setup_profile()
        vault = library.app.state.connection_vault
        before = vault.get(library.config.local_subject,KIND,"choices")
        self.assertIn(self.key,str(before))
        turns = test_skill_turns.TurnSelectionTests()
        turns.setUp()
        self.addCleanup(turns.doCleanups)
        turns.owner = library.config.local_subject
        turns.workspace = "study"
        turns.registry = SkillRegistry(library.config.state_dir / "skills")
        turns.turns.registry = turns.registry
        turns.sample = turns.install("sample",{"network"})
        with patch.object(vault,"get",wraps=vault.get) as read:
            library.install()
            catalogue = library.catalog("study")
            self.assertEqual(catalogue.status_code,200)
            self.assertTrue(catalogue.json()["complete"])
            chat = turns.create("sample")
            turns.policy.decide(turns.owner,turns.workspace,chat,turns.sample,"allow")
            request = turns.prepare(chat,"Use this method again")
            self.assertEqual(request["skills"][0]["guidance"],"Original synthetic tutoring guidance.")
            self.assert_private(request,catalogue.json(),library.seen,
                                turns.chats.active_for_turn(turns.owner,turns.workspace,chat))
            self.assertFalse(any(call.args[1]==KIND for call in read.call_args_list))
        self.assertEqual(before,vault.get(library.config.local_subject,KIND,"choices"))
        self.post("save",accessRevision=1,revision=2,subject="",name="",values=dict(pace="concise"))
        self.post("recommendations",recommendations=True,accessRevision=1,
                  reviewRevision=self.post("inspect")["reviewRevision"])
        turns.chats.change(turns.owner,turns.workspace,chat,revision=1,action="model",model_id="other")
        # Reopen the skill registry, conversations and permissions after a
        # correction. Neither typed commands nor pins have profile access.
        turns.turns=test_skill_turns.SkillTurns(
            SkillRegistry(library.config.state_dir / "skills"),test_skill_turns.SkillChats(turns.root/"chats"),
            test_skill_turns.SkillPermissions(turns.root/"policy"),test_skill_turns.SkillPreferences(turns.root/"prefs"),
            lambda owner, skill, version:turns.manifests.get((owner,skill,version)))
        with patch.object(vault,"get",wraps=vault.get) as read:
            cmd=turns.prepare(turns.create(),'/sample "Fractions" --chapter 2')
            pin=turns.prepare(chat,"Again")
            self.assertEqual(pin["skills"][0]["origin"],"attached")
            self.assertEqual(cmd["invocation"]["arguments"],{"topic":"Fractions"})
            self.assertEqual(pin["skills"][0]["guidance"],"Original synthetic tutoring guidance.")
            self.assert_private(cmd,pin,library.catalog("study").json())
            self.assertFalse(any(call.args[1]==KIND for call in read.call_args_list))

    def test_interrupted_draft_keeps_only_original_evidence(self):
        c = self.prepare(test_source_course.CourseCases())
        c.course(paused=True)
        self.assertIn(CUES["pace"]["step"], str(c.sent))
        records=c.vault.list(c.owner,"study-draft")
        self.assertEqual(len(records),1)
        self.assert_private(c.document, records, c.sent[-1]["messages"][1])
        draft, = c.draft("status")["drafts"]
        data=dict(run=draft["run"],revision=draft["revision"])
        self.post("save",accessRevision=1,revision=2,subject="",name="",values=dict(pace="concise"))
        reviewed=c.draft("review-draft",**data)
        self.assert_private(reviewed)
        start=len(c.sent)
        result=c.draft("resume",scope=reviewed["scope"],**data)
        self.assertEqual(result["lessonId"],"stage-generated")
        self.assertEqual(c.retries,1)
        self.assertEqual(len(c.sent),start)
        self.assert_private(c.document,result,c.vault.list(c.owner,"study-draft"))

    def test_print_and_export_are_independent_of_the_private_profile(self):
        c=self.prepare(test_study_citations.CitationLesson())
        stage=c.create()
        one,two,quiz=c.document["scenes"]
        with patch.object(self.f.app.state.connection_vault,"get",wraps=self.f.app.state.connection_vault.get) as read:
            printed=c.copy("/print",target=dict(recipient=stage))
            exported=c.bundle(stage,[one,two])
            self.assertEqual(len(exported["sources"]),2)
            self.assertEqual(len(printed["rows"]),2)
            self.assertFalse(any(call.args[1]==KIND for call in read.call_args_list))
        self.assert_private(printed,exported,c.document,quiz)
