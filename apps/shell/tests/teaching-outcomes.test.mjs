import assert from "node:assert/strict";
import {createRequire} from "node:module";
import {readFileSync} from "node:fs";
import test from "node:test";
import {observation, outcomeChoice, reviewFingerprint} from "../continuous/learning-review.mjs";

function report(...events) {
  return {id:"same-objective",gate:"quantitative",attempts:events.map(([result,help],i)=>({
    question_id:"q"+i,at:1+i,answer:"private answer",independent:!help,is_correct:result==="correct"
  })),evidence:events.map(([result,help],i)=>({
    knowledge_point_id:"same-objective",question_id:"q"+i,timestamp:1+i,evidence_id:"",
    source:"mastery_path",assessment_type:"quiz",result,hints_used:help?1:0
  }))};
}
const win=["correct"], assisted=["correct",true], miss=["incorrect"], partial=["partial"];
const mixed=report(miss,assisted,win);
import {quizVersion} from "../continuous/quiz-version.mjs";
const quiz = {phase:"reviewing",stageId:"s",sceneId:"x",attemptId:"a",
  questions:[{id:"q",question:"Q"},{id:"r",question:"R"}],answers:{q:"a",r:"b"},
  results:[{questionId:"q",correct:true,status:"correct",earned:1},
    {questionId:"r",correct:false,status:"incorrect",earned:0}]};

test("explain uncertainty without treating individual questions as separate sessions",async()=>{
  const data=report(miss,win,assisted,win);
  assert.deepEqual(observation(data),{basis:"unverified",total:4,missed:1,
    independent:2,assisted:1,unknown:0});
  const read=current=>reviewFingerprint({report:data,pathId:"math",workspace:"study",
    readCurrent:async()=>({workspace:"study",report:current})});
  const original=await read(data);
  const updated=structuredClone(data);
  for(const row of updated.evidence) row.session_id="private session";
  assert.equal(await read(updated),null);
  for(const row of data.evidence) row.session_id="private session";
  assert.equal(observation(data).basis,"single");
  assert.equal(observation(data).unaided,0);
  assert.equal(await read(data),original);
  data.evidence[3].session_id="other";
  assert.equal(observation(data).basis,"sessions");
  assert.equal(observation(data).unaided,1);
  data.evidence[1].timestamp=5;
  assert.equal(observation(data).basis,"unverified");
  assert.doesNotMatch(JSON.stringify(observation(data)),/private|other|session_id|q[0-9]/);
  delete data.attempts[3].independent;
  assert.equal(observation(data).unknown,1);
  data.evidence.pop();
  assert.equal(observation(data),null);
});

test("quiz evidence identifies the current questions only and never assumes independence",()=>{
  assert.deepEqual(observation(null,quiz),{basis:"quiz",total:2,missed:1});
  assert.equal(observation(null,{...quiz,answers:{}}),null);
  assert.equal(observation(null,{...quiz,results:quiz.results.slice(1)}),null);
});

test("a later recovery and a later miss both retain the contrary evidence",()=>{
  assert.equal(outcomeChoice(mixed).reason,"recovery");
  assert.equal(outcomeChoice(report(win,win,miss)).reason,"mixed");
  assert.equal(outcomeChoice(report(assisted,assisted)).reason,"assisted");
  assert.equal(outcomeChoice(report(partial,miss)).reason,"revisit");
  assert.equal(outcomeChoice(report(win,win)).value,"transfer");
  assert.equal(outcomeChoice({...report(win,win),gate:"qualitative"}).reason,"recall");
  assert.equal(outcomeChoice(report(win,assisted)),null);
  assert.equal(outcomeChoice(report(miss)),null);
});

test("delayed grading keeps the conflict without claiming later independent recovery",async()=>{
  for (const timestamp of [3,4]) {
    const late=structuredClone(mixed);
    late.evidence[0].timestamp=timestamp;
    assert.equal(outcomeChoice(late).reason,"mixed");
    assert.equal(await reviewFingerprint({report:mixed,workspace:"study",pathId:"path",
      readCurrent:async()=>({workspace:"study",report:late})}),null);
  }
  const corrected=report(win,win);
  corrected.attempts[1].visual_context={hints_used:1};
  assert.equal(outcomeChoice(corrected),null);
});

test("incomplete, ambiguous or voided native attempts cannot create a proposal",()=>{
  for (const edit of [
    r=>r.evidence[0].voided=true, r=>r.evidence_count=20,
    r=>r.attempts[1].at=r.attempts[0].at, r=>r.evidence[0].assessment_type="qualitative",
    r=>r.evidence[0].knowledge_point_id="different", r=>r.attempts.reverse().pop(),
    r=>r.evidence.push(r.evidence[0]),r=>r.attempts.push(r.attempts[1]),
  ]) {
    const sample=structuredClone(mixed);
    edit(sample);
    assert.equal(outcomeChoice(sample),null);
  }
});

test("workspace/path and source versions isolate decisions without answers or prompt text",async()=>{
  const read=(now=mixed,pathId="math",workspace="study")=>reviewFingerprint({
    report:mixed,pathId,workspace,readCurrent:async()=>({workspace:"study",report:now})
  });
  const result=await read();
  assert.match(result,/^[a-f0-9]{64}$/);
  assert.notEqual(await read(mixed,"ethics"), result);
  assert.equal(await read(mixed,"math","other"),null);
  const updated=structuredClone(mixed);
  updated.attempts[0].answer="different private text";
  updated.evidence.reverse();
  assert.equal(await read(updated),result);
  assert.equal(await read(report(win,assisted,win)),null);
  assert.equal(await read({...mixed,evidence_count:80}),null);
  assert.equal(await read(null),null);
});

test("Classroom contrasts results without assigning independence, detects retries and changed grades",async()=>{
  const read=state=>reviewFingerprint({quiz,readCurrent:async()=>({answers:quiz.answers,results:quiz.results,
    phase:"reviewed",sessionId:"current",version:await quizVersion(quiz.questions),...state})});
  assert.equal(outcomeChoice(null,quiz).reason,"contrast");
  const key=await read({});
  assert.match(key,/^[a-f0-9]{64}$/);
  assert.notEqual(await read({sessionId:"retry"}),key);
  assert.equal(await read({phase:"draft"}),null);
  assert.equal(await read({version:null}),null);
  assert.equal(await read({answers:{}}),null);
  assert.equal(await read({results:[]}),null);
  for(const grade of [{correct:null},{earned:1},{earned:-1},{correct:true,status:"correct",earned:0}])
    assert.equal(await read({results:[quiz.results[0],{...quiz.results[1],...grade}]}),null);
});

test("the two objective hosts forward their native path and the quiz reads without grading",()=>{
  const loader=createRequire(import.meta.url)("../continuous/learning-review-loader.cjs");
  const adapt=file=>{
    const source=readFileSync(new URL("../../../upstream/"+file,import.meta.url),"utf8");
    return [source,loader.call({resourcePath:file},source)];
  };
  for (const name of ["LearningBoard","ModuleOutline"]) {
    const [source,result]=adapt("deeptutor/web/components/space/learning/"+name+".tsx");
    assert.equal(result.replace("<ObjectiveDetail pathId={pathId}", "<ObjectiveDetail"),source);
  }
  const [source,result]=adapt("openmaic/lib/quiz/runtime.ts");
  const adapter=result.slice(result.indexOf("export async function camusQuizSnapshot"));
  assert.match(adapter,/await readLatestQuizAttemptState/);
  assert.doesNotMatch(adapter,/recordQuizAttempt|migrateLegacy/);
  assert.match(result,/subAnchor:anchor/);
  assert.equal(result.split("store.appendRecord(").length,source.split("store.appendRecord(").length);
});
