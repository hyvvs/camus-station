import test from "node:test";
import assert from "node:assert/strict";
import {quizHistory,sessionsForObjective,sessionsForQuiz,compareSessions} from "../continuous/session-review.mjs";
import {addReviewTask} from "../continuous/review-plan.mjs";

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

const quiz={questions:[{id:"q",points:2}],stageId:"st",sceneId:"sc",phase:"reviewing",attemptId:"a"};
const grade=correct=>({answers:{q:["a"]},phase:"reviewed",
  results:[{questionId:"q",correct,earned:correct?2:0,status:correct?"correct":"incorrect"}]});
const session=(id,t)=>({id,learnerKey:"me",stageId:"st",kind:"quizAttempt",
  status:"completed",createdAt:new Date(t).toISOString()});
const a=session("a",10), b=session("a:retry:1",20);
const record=(s,pass)=>({sessionId:s.id,seq:1,sceneId:"sc",createdAt:s.createdAt,payload:grade(pass)});
const history=(sessions,records)=>quizHistory({
  listSessions:async()=>sessions, listRecords:async id=>records[id] ?? assert.fail("out of scope")
},r=>r.payload,"st","sc","me","a",5);

test("only terminal grades for the current learner, stage and quiz after consent",async()=>{
  const results=await history([session("a:retry:3",1),session("aa",10),{...a,status:"active"},
    {...a,learnerKey:"other"},{...b,stageId:"different"},a,b],
    {a:[record(a,false)],[b.id]:[record(b,true)]});
  assert.equal(results.length,2);
  const compare=()=>sessionsForQuiz(quiz,results,b.id,5,30);
  assert.equal(compare().kind,"recovery");
  assert.equal(sessionsForQuiz(quiz,results,a.id,5,30).status,"incomplete");
  const props={quiz:{...quiz,...grade(true),phase:"reviewing"},
    readCurrent:async()=>({...grade(true),sessionId:b.id}),readHistory:async()=>results};
  const result=await compareSessions(props,5,30);
  assert.equal(result.item,1);
  assert.match(result.fingerprint,/^[a-f0-9]{64}$/);
  results[1].results[0].correct=null;
  assert.equal(compare().status,"incomplete");
  assert.equal(await history([a],{a:[record(a,true),{...record(a,false),seq:2,payload:{phase:"draft"}}]}),null);
  assert.equal(await history([a,a],{}),null);
  assert.equal(await history([a],{a:[record(a,true),record(a,false)]}),null);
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
    readCurrent:async()=>({...grade(true),sessionId:latest}),readHistory:async()=>{latest=b.id;return [];}},5,30);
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
