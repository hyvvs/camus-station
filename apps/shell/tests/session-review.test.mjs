import test from "node:test";
import assert from "node:assert/strict";
import {laterQuiz,progressText,priorReport,subjectPairs,quizHistory,compareMethods,sessionsForObjective,sessionsForQuiz,compareSessions,extendedReport,exercise} from "../continuous/session-review.mjs";
import {needsRecheck,REVIEW_AFTER,linkedChecks} from "../continuous/learning-review.mjs";
import {fields,labelChoices} from "../lib/teaching-fields.mjs";
import {addReviewTask} from "../continuous/review-plan.mjs";

const methodReport={method:"analogy",report:"helped",checks:2,independent:1,misses:0,
  delayed:1,delayedMisses:0,days:2,latest:"independent",token:"a"};
const later={...methodReport,report:"not_helped",checks:1,independent:0,misses:1,delayed:0,
  delayedMisses:1,days:3,latest:"miss",token:"b"};

test("contrary evidence remains visible across reports, with no transfer between methods",()=>{
  const [analogy,hint]=compareMethods([methodReport,{...later,method:"hint",token:"h"},later]);
  assert.deepEqual([analogy.mixedFeedback,analogy.mixedChecks,analogy.disagrees],[true,true,true]);
  assert.deepEqual([analogy.checks,analogy.independent,analogy.misses,analogy.uncertain],[3,1,1,1]);
  assert.deepEqual([analogy.latest,analogy.delayed,analogy.delayedMisses],["miss",1,1]);
  assert.deepEqual([hint.disagrees,hint.checks],[false,1]);
});

test("preview corrections regroup a report without modifying it or replaying an exclusion",()=>{
  const entries=[Object.freeze(methodReport),Object.freeze(later),{excluded:true,token:"z"}];
  const [first,second]=compareMethods(entries,{b:{method:"step",report:"helped"},z:methodReport});
  assert.equal(first.checks,2);
  assert.equal(second.method,"step");
  assert.equal(second.disagrees,true);
  assert.equal(second.mixedFeedback,false);
  assert.equal(compareMethods(entries).length,1);
  assert.equal(compareMethods(entries)[0].mixedFeedback,true);
  assert.equal(compareMethods([methodReport],{a:{report:"not_helped"}})[0].disagrees,true);
});

test("an older success never supplies the latest result or establishes an unassisted check",()=>{
  const untested={...methodReport,checks:0,independent:0,delayed:0,latest:undefined,token:"c"};
  const [mixed]=compareMethods([methodReport,untested]);
  assert.equal(mixed.latest,undefined);
  assert.equal(mixed.checks,2);
  const [assisted]=compareMethods([{...untested,report:"not_helped",checks:2,latest:"uncertain",stale:true}]);
  assert.equal(assisted.uncertain,2);
  assert.equal(assisted.stale,true);
  assert.equal(assisted.disagrees,false);
  assert.deepEqual(compareMethods([{excluded:true,token:"x"}]),[]);
});

test("all four exercise choices remain effective together, including reassessment",()=>{
  for (const kind of ["support","mixed","refresh","transfer","recovery","recall","retry"]) {
    const practice={approach:"principle",pace:"concise",support:"hint",challenge:"foundation"};
    const run=(changes={},lang=en=>en)=>exercise({kind,practice:{...practice,...changes}},lang);
    const initial=run();
    assert.match(initial,/Read the rule.*first step.*one hint.*one sentence/);
    for (const change of [{approach:"example"},{pace:"step"},{support:"worked"},{challenge:"transfer"}]) {
      assert.notEqual(run(change),initial);
      const zh=(en,cn)=>cn;
      assert.notEqual(run(change,zh),run({},zh));
    }
    assert.match(run({challenge:"transfer"}),/same level/);
  }
});

test("mixed sessions count once, and only completely unassisted sessions extend progress",()=>{
  const mixed=[["a",false],["a",true],["a",false],["b",false],["c",true,true],["d",true],["e",true]];
  const view=evaluate(...mixed);
  assert.deepEqual([view.count,view.independent,view.helped,view.misses],[5,2,1,2]);
  assert.deepEqual(view.progress,{recurring:{application:2},independentRun:2,setback:false});
  assert.deepEqual(evaluate(...mixed,["f",true,true]).progress,
    {recurring:{application:2},independentRun:0,setback:false});
  assert.deepEqual(evaluate(...mixed,["f",false]).progress,
    {recurring:{application:3},independentRun:0,setback:true});
  assert.deepEqual(evaluate(...mixed.slice(0,3),["d",true]).progress.recurring,{});
  assert.equal(evaluate(["a",false],["a",true],["b",false]).progress.setback,false);
  const fresh=evaluate(...mixed,["f",false]);
  assert.match(exercise(fresh,en=>en),/one new example/);
  assert.doesNotMatch(exercise(view,en=>en),/one new example/);
  assert.match(exercise({...fresh,practice:{challenge:"foundation"}},en=>en),/Explain the first step/);
  assert.match(progressText(view.progress,en=>en),/Flagged for review in 2 sessions.*Applying the idea.*last 2/);
  assert.match(progressText(view.progress,(_,zh)=>zh),/运用概念.*独立答对/);
});

test("disputed and free-form classifications are never used as recurring patterns",()=>{
  const data=report(["a",false],["b",false],["c",false],["d",false]);
  data.evidence[0].error_type="deviation";
  data.attempts[2].error_type=data.attempts[3].error_type="private";
  const review=()=>sessionsForObjective(data,1000,20000);
  assert.deepEqual(review().progress.recurring,{});
  assert.doesNotMatch(JSON.stringify(review()),/private/);
  data.attempts[2].error_type=data.attempts[3].error_type="metacognitive";
  assert.deepEqual(review().progress.recurring,{metacognitive:2});
  assert.deepEqual(sessionsForObjective(data,4000,20000),{status:"few"});
});

test("method progress is local to the latest report included in that review",()=>{
  const prior={...methodReport,progress:{recurring:{structural:2},independentRun:1,setback:false}};
  assert.equal(compareMethods([prior,later])[0].progress,undefined);
  assert.deepEqual(compareMethods([prior,{excluded:true,token:"z"}])[0].progress,prior.progress);
  assert.match(priorReport(later,en=>en),/Analogy.*didn’t find it helpful/);
});

function report(...events) {
  return {id:"point",gate:"quantitative",
    attempts:events.map(([session,pass,help],i)=>({question_id:"q"+i,is_correct:pass,at:i+2,
      error_type:pass?"":"application",independent:!help,answer:"private answer"})),
    evidence:events.map(([session,pass,help],i)=>({knowledge_point_id:"point",session_id:session,
      timestamp:i+2,source:"mastery_path",assessment_type:"quiz",question_id:"q"+i,
      result:pass?"correct":"incorrect",hints_used:help?1:0}))};
}
const evaluate=(...events)=>sessionsForObjective(report(...events),1000,20000);

test("count sessions, preserve conflicts, qualify success and avoid a vote by question count",()=>{
  assert.equal(evaluate(["A",true],["A",true]).status,"few");
  assert.equal(evaluate(["A",true],["B",true]).kind,"transfer");
  assert.equal(evaluate(["A",false],["B",true]).kind,"recovery");
  assert.equal(evaluate(["A",true,true],["B",true,true]).kind,"support");
  const mixed=evaluate(["A",true],["A",true],["A",true],["B",false],["C",false]);
  assert.equal(mixed.kind,"mixed");
  assert.equal(mixed.wins,1);
  assert.equal(mixed.misses,2);
  assert(mixed.repeated && mixed.recent);
  assert.equal(evaluate(["A",false],["B",true,true]).kind,"mixed");
  assert.equal(evaluate(["A",true],["B",true],["A",false]).status,"unclear");
  const r=report(["A",true],["B",true]);
  r.gate="qualitative";
  assert.equal(sessionsForObjective(r,1000,4000).kind,"recall");
});

test("no backfill, ambiguous grades, missing session ids, latest corrections and stale context",async()=>{
  for (const change of [r=>r.evidence[0].voided=true,r=>r.evidence[0].knowledge_point_id="elsewhere",
    r=>r.evidence[0].session_id="",r=>r.evidence_count=99,r=>r.evidence[0].timestamp=100,
    r=>r.attempts.push(r.attempts[0]),r=>r.evidence[1].assessment_type="qualitative"]) {
    const r=report(["A",false],["B",true]);
    change(r);
    assert.equal(sessionsForObjective(r,1000,4000).status,"incomplete");
  }
  const r=report(["A",false],["A",true],["B",true]);
  assert.equal(sessionsForObjective(r,2500,6000).status,"few");
  let current=structuredClone(r);
  const props={pathId:"p",workspace:"study",report:r,
    readCurrent:async()=>({workspace:"study",report:current})};
  const first=await compareSessions(props,1000,6000);
  assert.equal(first.status,"ready");
  assert.doesNotMatch(JSON.stringify(first),/private|point|study/);
  assert.equal((await compareSessions({...props,workspace:"other"},1000,6000)).status,"changed");
  current=report(["A",true],["A",true],["B",true]);
  assert.equal((await compareSessions(props,1000,6000)).status,"changed");
  const second=await compareSessions({...props,report:current},1000,6000);
  assert.equal(second.source,first.source);
  assert.notEqual(second.fingerprint,first.fingerprint);
});

import {quizVersion} from "../continuous/quiz-version.mjs";
const quiz={questions:[{id:"q",type:"single",question:"Which?",answer:["a"],points:2}],stageId:"st",sceneId:"sc",phase:"reviewing",attemptId:"a"};
const version=await quizVersion(quiz.questions);
const grade=correct=>({answers:{q:["a"]},phase:"reviewed",
  results:[{questionId:"q",correct,earned:correct?2:0,status:correct?"correct":"incorrect"}]});
const session=(id,t)=>({id,learnerKey:"me",stageId:"st",kind:"quizAttempt",
  status:"completed",createdAt:new Date(t).toISOString()});
const a=session("a",10), b=session("a:retry:1",20);
const record=(s,pass)=>({sessionId:s.id,subAnchor:version,seq:1,sceneId:"sc",createdAt:s.createdAt,payload:grade(pass)});
const complete=(s,pass)=>[{...record(s,pass),seq:0,payload:{phase:"submitted",answers:{q:["a"]}}},record(s,pass)];
const history=(sessions,records)=>quizHistory({
  listSessions:async()=>sessions, listRecords:async id=>records[id] ?? assert.fail("out of scope")
},r=>r.payload,"st","sc","me","a",5);

test("a recurring quiz item requires later attempts on the same version and says nothing about help",async()=>{
  const c=session("a:retry:2",30);
  const saved=await history([a,b,c],{a:complete(a,false),[b.id]:complete(b,false),[c.id]:complete(c,true)});
  const props={quiz:{...quiz,...grade(true),phase:"reviewing"},
    readCurrent:async()=>({...grade(true),version,sessionId:c.id}),readHistory:async()=>saved};
  const run=after=>laterQuiz(props,{since:5,now:35,after});
  const result=await run(7);
  assert.deepEqual(result.recurringItem,{item:1,misses:2,resolved:true});
  assert.equal("independent" in result,false);
  assert.equal((await run(10)).recurringItem,undefined);
  saved[0].version="another-quiz";
  assert.equal((await run(7)).recurringItem,undefined);
});

test("only terminal grades for the current learner, stage and quiz after consent",async()=>{
  const results=await history([session("a:retry:3",1),session("aa",10),{...a,status:"active"},
    {...a,learnerKey:"other"},{...b,stageId:"different"},a,b],
    {a:complete(a,false),[b.id]:complete(b,true)});
  assert.equal(results.length,2);
  const compare=()=>sessionsForQuiz(quiz,results,b.id,5,30);
  assert.equal(compare().kind,"recovery");
  assert.equal(sessionsForQuiz(quiz,results,a.id,5,30).status,"incomplete");
  const props={quiz:{...quiz,...grade(true),phase:"reviewing"},
    readCurrent:async()=>({...grade(true),version,sessionId:b.id}),readHistory:async()=>results};
  const result=await compareSessions(props,5,30);
  assert.equal(result.item,1);
  assert.match(result.fingerprint,/^[a-f0-9]{64}$/);
  results[1].results[0].correct=null;
  assert.equal(compare().status,"incomplete");
  assert.equal(await history([a],{a:[record(a,true),{...record(a,false),seq:2,payload:{phase:"draft"}}]}),null);
  assert.equal(await history([a,a],{}),null);
  assert.equal(await history([a],{a:[record(a,true),record(a,false)]}),null);
});

test("cross-engine review counts only later verified retries for the visible quiz",async()=>{
  const saved=await history([a,b],{a:complete(a,false),[b.id]:complete(b,true)});
  const props={quiz:{...quiz,...grade(true),phase:"reviewing"},
    readCurrent:async()=>({...grade(true),version,sessionId:b.id}),readHistory:async()=>saved};
  const run=(after,overrides)=>laterQuiz({...props,...overrides},{since:5,now:30,after});
  assert.deepEqual(await run(7),{checks:2,misses:1,latest:true,days:0});
  assert.equal((await run(10)).checks,1);
  assert.equal(await run(20),null);
  assert.equal(await run(7,{readHistory:async()=>[...saved,saved[1]]}),null);
  assert.equal(await run(7,{readHistory:async()=>[saved[0],{...saved[1],version:"edited"}]}),null);
  assert.equal(await run(7,{readCurrent:async()=>({...grade(false),version,sessionId:b.id})}),null);
  let live=true;
  assert.equal(await run(7,{readCurrent:async()=>live ? await props.readCurrent() : null,
    readHistory:async()=>{live=false;return saved;}}),null);
});

test("subject comparison never pools different methods or treats corrections as extra checks",()=>{
  const [pair]=subjectPairs([methodReport],[later]);
  assert.equal(pair.differing,true);
  assert.equal(pair.a.checks,2);
  assert.equal(pair.b.checks,1);
  assert.equal(pair.mixed,false);
  assert.equal(subjectPairs([methodReport,later],[methodReport])[0].mixed,true);
  assert.deepEqual(subjectPairs([methodReport],[{...later,excluded:true}]),[]);
  assert.deepEqual(subjectPairs([methodReport],[{...later,method:"question"}]),[]);
});

test("edits under reused quiz IDs never mix attempts, even with identical grades",async()=>{
  const question=quiz.questions[0];
  const saved=await history([a,b],{a:complete(a,false),[b.id]:complete(b,true)});
  const review={quiz:{...quiz,...grade(true),phase:"reviewing"},
    readCurrent:async()=>({...grade(true),version,sessionId:b.id}),readHistory:async()=>saved};
  const source=(await compareSessions(review,5,30)).source;
  for (const edit of [{question:"Which one?"},{type:"multiple"},{options:[{label:"New",value:"a"}]},
    {answer:["b"]},{points:3},{commentPrompt:"Grade differently"},{hasAnswer:false},{analysis:"new"}]) {
    const questions=[{...question,...edit}],v=await quizVersion(questions);
    assert.notEqual(v,version);
    assert.equal((await compareSessions({...review,quiz:{...review.quiz,questions}},5,30)).status,"revision");
  }
  for(const old of [null,await quizVersion([{...question,question:"Older wording"}])]){
    const older=complete(a,false);
    older[0].subAnchor=old;
    const mixed=await history([a,b],{a:older,[b.id]:complete(b,true)});
    assert.equal(mixed[0].version,null);
    assert.equal((await compareSessions({...review,readHistory:async()=>mixed},5,30)).status,"revision");
    const filtered=await compareSessions({...review,readHistory:async()=>[...mixed.slice(0,1),...saved]},5,30);
    assert.equal(filtered.count,2);
    assert.equal(filtered.filtered,true);
    assert.equal(filtered.source,source);
  }
  let count=0;
  const replaced=await compareSessions({...review,readCurrent:async()=>({...await review.readCurrent(),
    version:count++ ? null : version})},5,30);
  assert.equal(replaced.status,"changed");
});

test("long gaps, fresh contrary evidence and due reviews qualify the exercise",()=>{
  const day=86400;
  const assess=(pass,help,age=0,due=false)=>{
    const data=report(["earlier",true],["later",pass,help]);
    data.attempts[1].at=data.evidence[1].timestamp=2+day*14;
    if (due) data.review={due_at:day*13};
    return sessionsForObjective(data,1000,(day*(14+age)+3)*1000);
  };
  assert.equal(assess(false,false).followup,"setback");
  assert.equal(assess(false,false).kind,"mixed");
  assert.equal(assess(true,true).followup,"uncertain");
  assert.equal(assess(true,false).gapDays,14);
  assert.equal(assess(true,false).followup,"independent");
  assert.equal(assess(true,false,30).kind,"refresh");
  assert.equal(assess(true,false,0,true).kind,"refresh");
  assert.equal(assess(true,false,0,true).due,true);
  const review=sessionsForQuiz(quiz,[
    {...grade(true),first:10,last:11,id:"first"},
    {...grade(true),first:day*1000+12,last:day*1000+13,id:"last"}],"last",1,day*1000+14);
  assert.equal(review.followup,"correct");
  assert.equal(review.gapDays,1);
  assert.equal(review.kind,"recall");
});

test("explicit goals and example interests stay optional, usable together and bilingual",()=>{
  const base={kind:"recall"};
  for (const language of [en=>en,(_en,zh)=>zh]) {
    const run=practice=>exercise({...base,practice},language);
    const plain=run({});
    const goals=Object.keys(fields.goal[1]), interests=Object.keys(fields.interest[1]);
    assert.equal(new Set(goals.map(goal=>run({goal}))).size,goals.length);
    assert.equal(new Set(interests.map(interest=>run({interest}))).size,interests.length);
    assert.equal(run({goal:"lesson",interest:"material"}),plain);
    assert.equal(run({interest:"private name",goal:"private text"}),plain);
    for (const goal of goals) for (const interest of interests) {
      const both=labelChoices({goal,interest},true);
      assert.equal(both.split(" · ").length,2);
      assert.doesNotMatch(both,/undefined/);
    }
  }
  assert.match(exercise({...base,practice:{interest:"music",goal:"exam"}},en=>en),/cost a mark.*material about music/);
});

test("assistance changes one step at a time and never silently replaces an explicit choice",()=>{
  const miss=["first",false], later=["later",false], win=["own",true];
  assert.equal(evaluate(["a",true],miss).assistance,"hint");
  const pair=evaluate(miss,later);
  assert.equal(pair.assistance,"worked");
  assert.equal(evaluate(miss,later,win).assistance,"hint");
  assert.equal(evaluate(miss,later,win,["again",true]).assistance,"try");
  assert.equal(evaluate(miss,later,["help",true,true]).assistance,"worked");
  assert.equal(evaluate(["help",true,true],["again",true,true]).assistance,"hint");
  const unknown=report(miss,later,win);
  delete unknown.attempts.at(-1).independent;
  assert.equal(sessionsForObjective(unknown,1000,20000).assistance,"worked");
  // Two misses in one sitting affect only one level.
  assert.equal(evaluate(win,miss,miss).assistance,"hint");
  const practice={support:"hint"};
  assert.match(exercise(pair,en=>en),/worked example/);
  assert.match(exercise({...pair,practice},en=>en),/one hint/);
  assert.match(exercise({...pair,practice,override:"try"},en=>en),/on your own/);
  assert.deepEqual(practice,{support:"hint"});
});

test("a fresh baseline after a long gap does not borrow old difficulty or earlier success",async()=>{
  const data=report(["old",false],["old2",false],["new",true]);
  const now=REVIEW_AFTER+5000;
  data.attempts[2].at=data.evidence[2].timestamp=now/1000;
  const one=sessionsForObjective(data,1000,now);
  assert.deepEqual([one.count,one.currentCount,one.kind,one.assistance],[3,1,"refresh","try"]);
  assert.equal(one.progress.recurring.application,2);
  assert.equal(one.repeated,false);
  assert.equal(one.recheckIn,REVIEW_AFTER);
  data.attempts[2].is_correct=false;
  data.attempts[2].error_type="application";
  data.evidence[2].result="incorrect";
  const recent=sessionsForObjective(data,1000,now);
  assert.equal(recent.assistance,"hint");
  assert.equal(recent.reviewArea,undefined);
  const props={pathId:"p",workspace:"study",report:data,readCurrent:async()=>({workspace:"study",report:data})};
  const before=await compareSessions(props,1000,now);
  const after=await compareSessions(props,1000,now+REVIEW_AFTER);
  assert.equal(before.fingerprint,after.fingerprint);
  assert.equal(after.currentCount,0);
  assert.equal(after.assistance,undefined);
  assert.equal(after.kind,"refresh");
  assert.match(exercise(after,en=>en),/fresh example/);
  assert.equal(after.recheckIn,undefined);
});

test("assessment edits cannot rejuvenate the underlying attempt or preselect a stale choice",()=>{
  const data=report(["old",true],["later",true]);
  assert.equal(needsRecheck(data,REVIEW_AFTER+1999),false);
  assert.equal(needsRecheck(data,REVIEW_AFTER+2000),true);
  assert.equal(needsRecheck(data,2400),true);
  data.review={due_at:5};
  assert.equal(needsRecheck(data,5000),true);
  assert.equal(sessionsForObjective(data,1000,4000).recheckIn,1000);
  assert.equal(sessionsForObjective(data,1000,5000).kind,"refresh");
  delete data.review;
  data.evidence[1].timestamp=REVIEW_AFTER/1000+3;
  const aged=sessionsForObjective(data,1000,REVIEW_AFTER+3000);
  assert.equal(aged.currentCount,0);
  assert.equal(aged.ageDays,30);
  assert.equal(aged.assistance,undefined);
});

test("quiz retries never establish unassisted recall, including a return after 30 days",()=>{
  const history=[false,false,true].map((pass,i)=>({...grade(pass),first:i+5,last:i+5,id:String(i)}));
  const result=sessionsForQuiz(quiz,history,"2",1,100);
  assert.equal(result.assistance,"worked");
  assert.equal(result.independent,undefined);
  assert.equal(result.followup,"correct");
  const late=sessionsForQuiz(quiz,history,"2",1,REVIEW_AFTER+6);
  assert.equal(late.currentCount,1);
  assert.equal(late.assistance,undefined);
  assert.equal(late.kind,"refresh");
  assert.equal(late.itemMisses,2);
  const stale=sessionsForQuiz(quiz,history,"2",1,REVIEW_AFTER+7);
  assert.equal(stale.currentCount,0);
  assert.equal(stale.assistance,undefined);
});

test("a late grade cannot refresh a Classroom proposal, and a draft keeps its question",()=>{
  const now=Date.UTC(2026,11,1);
  const review={submittedAt:new Date(now-REVIEW_AFTER).toISOString(),reviewedAt:new Date(now).toISOString()};
  assert.equal(needsRecheck(null,now,review),true);
  assert.equal(needsRecheck(null,now,{...review,submittedAt:new Date(now-10).toISOString()}),false);
  assert.equal(needsRecheck(null,now,{...review,submittedAt:"unknown"}),true);
  const paper={...quiz,questions:[...quiz.questions,{...quiz.questions[0],id:"second"}]};
  const attempts=[false,true].map((pass,i)=>({...grade(true),first:i+5,last:i+5,id:String(i),
    answers:{q:["a"],second:["a"]},
    results:[grade(true).results[0],{...grade(pass).results[0],questionId:"second"}]}));
  const open=sessionsForQuiz(paper,attempts,"1",1,100);
  assert.equal(open.item,2);
  assert.equal(sessionsForQuiz(paper,attempts,"1",1,REVIEW_AFTER+5).item,1);
  assert.equal(sessionsForQuiz(paper,attempts,"1",1,REVIEW_AFTER+5,open.item).item,2);
});

test("an existing dismissal still matches the same sessions after the progress upgrade",async()=>{
  const data=report(["first",false],["second",true,true]);
  const props={pathId:"math",workspace:"study",report:data,readCurrent:async()=>({workspace:"study",report:data})};
  const result=await compareSessions(props,1000,20000);
  assert.equal(result.fingerprint,"607c7bebd21e718b65a42f430758ae4e07099a3f9daaacbe9f262d0682cd3f6f");
  data.evidence[1].hints_used=0;
  data.attempts[1].independent=true;
  const corrected=await compareSessions(props,1000,20000);
  assert.notEqual(corrected.fingerprint,result.fingerprint);
  assert.equal(corrected.progress.independentRun,1);
});

test("read-only linked checks stay outside personal practice and preserve native positions",async()=>{
  const data=report(["first",false],["paused",false],["last",true]);
  const extra=(source,identity)=>({...data.evidence[0],source,evidence_id:identity,feedback:"private"});
  data.evidence.push(extra("book","b"),extra("immersive_reading","r"),extra("partner_chat","c"));
  data.evidence_count=6;
  const before=JSON.stringify(data);
  assert.equal(needsRecheck(data,6000,null,2000),true);
  assert.equal(needsRecheck(data,6000,null,1999),false);
  const recent={submittedAt:new Date(3).toISOString(),reviewedAt:new Date(9).toISOString()};
  assert.equal(needsRecheck(null,10,recent,3),true);
  assert.equal(needsRecheck(null,10,recent,2),false);
  assert.deepEqual(linkedChecks(data),[{source:"book",count:1,correct:0},
    {source:"immersive_reading",count:1,correct:0}]);
  const projection={scoped:true,count:6,attempts:3,entries:[0,2].map((index,group)=>({
    index,group,at:index+2,assessed:index+2,result:data.evidence[index].result,hints:0}))};
  const props={pathId:"math",workspace:"study",report:data,readCurrent:async()=>({workspace:"study",report:data})};
  const compare=history=>compareSessions(props,1000,30000,undefined,history);
  assert.equal((await compare(null)).status,"incomplete");
  const result=await compare(projection);
  const plain={...data,evidence:[data.evidence[0],data.evidence[2]],
    attempts:[data.attempts[0],data.attempts[2]],evidence_count:2};
  const prior=await compareSessions({...props,report:plain,readCurrent:async()=>({workspace:"study",report:plain})},1000,30000);
  assert.equal(result.fingerprint,prior.fingerprint);
  assert.equal(result.scoped,true);
  assert.equal(result.expanded,false);
  assert.deepEqual([result.count,result.misses,result.independent],[2,1,1]);
  assert.equal(JSON.stringify(data),before);
  data.evidence.push(extra("book","b"));
  assert.deepEqual(linkedChecks(data),[{source:"immersive_reading",count:1,correct:0}]);
});

test("replayed and inconsistent Classroom phases never contribute another vote",async()=>{
  const edited=complete(a,false);
  edited.push({...record(a,true),seq:2});
  const read=async rows=>(await history([a],{a:rows}))?.[0];
  const saved=await read(edited);
  assert.equal(saved.version,version);
  assert.equal(saved.results[0].correct,true);
  assert.equal(sessionsForQuiz(quiz,[saved,saved],a.id,5,30).status,"incomplete");
  edited[0].payload.answers.q=["other"];
  assert.equal((await read(edited)).version,null);
  edited[0].createdAt=new Date(4).toISOString();
  assert.equal(await read(edited),undefined);
  const old=complete(a,false);
  old[0].createdAt=new Date(15).toISOString();
  assert.equal(await read(old),undefined);
});

test("extended windows reconcile attempt order without hiding a distant contradiction",async()=>{
  const data=report(...Array.from({length:24},(_,i)=>["visit"+i,i!==1]));
  const history={count:24,entries:data.evidence.map((r,index)=>({at:r.timestamp,assessed:r.timestamp,
    index,group:index,result:r.result,hints:r.hints_used}))};
  data.evidence_count=24;
  data.evidence.splice(0,4);
  const props={pathId:"math",workspace:"study",report:data,readCurrent:async()=>({workspace:"study",report:data})};
  const compare=async h=>compareSessions(props,1000,30000,undefined,h);
  assert.equal((await compare()).status,"incomplete");
  const reviewed=await compare(history);
  assert.equal(reviewed.misses,1);
  assert.equal(reviewed.kind,"recovery");
  assert(reviewed.expanded);
  for (const edit of [h=>h.count++, h=>h.entries[0].at++, h=>h.entries[1].index=0,
    h=>h.entries[1].result="correct",h=>h.entries[1].group=-1]) {
    const next=structuredClone(history);
    edit(next);
    assert.equal(extendedReport(data,next),null);
  }
  const different=await compareSessions({...props,pathId:"ethics"},1000,30000,undefined,history);
  assert.notEqual(different.source,reviewed.source);
  assert.notEqual(different.fingerprint,reviewed.fingerprint);
});

test("a privacy change cancels a scan and stale retries invalidate the review",async()=>{
  const token=new AbortController();
  const read=[];
  await assert.rejects(quizHistory({
    listSessions:async()=>[a,b],listRecords:async id=>{
      read.push(id);token.abort();return [record(a,true)];
    }
  },r=>r.payload,"st","sc","me","a",5,token.signal),{name:"AbortError"});
  assert.deepEqual(read,[a.id]);
  let latest=a.id;
  const result=await compareSessions({quiz:{...quiz,...grade(true),phase:"reviewing"},
    readCurrent:async()=>({...grade(true),version,sessionId:latest}),readHistory:async()=>{latest=b.id;return [];}},5,30);
  assert.equal(result.status,"changed");
});

test("plan additions preserve completed and unrelated items and refuse stale, full or damaged storage",()=>{
  let state=null;
  const storage={getItem:()=>state,setItem:(key,v)=>{assert.equal(key,"merge-kit.home-plan.v1:me");state=v;}};
  const add=()=>addReviewTask(storage,"me","a".repeat(64),"Revisit algebra");
  assert.equal(add(),"added");
  assert.equal(add(),"exists");
  const [one]=JSON.parse(state);
  one.completedAt=1;
  state=JSON.stringify([one]);
  assert.equal(add(),"added");
  assert.deepEqual(JSON.parse(state)[0],one);
  for (const raw of [[one,one],[{}],{},Array.from({length:100},(_,i)=>({...one,id:""+i}))]) {
    const before=state=JSON.stringify(raw);
    assert(["blocked","full"].includes(add()));
    assert.equal(state,before);
  }
  let reads=0;
  storage.getItem=()=>reads++ ? "[{}]" : "[]";
  assert.equal(add(),"blocked");
});
