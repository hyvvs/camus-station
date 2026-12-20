import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { classroomReview, objectiveReview } from "../continuous/learning-review.mjs";

const load = createRequire(import.meta.url)("../continuous/learning-review-loader.cjs");
const attempt = { question_id:"q", independent:true, is_correct:true, at:55, answer:"private text" };
const event = { question_id:"q", knowledge_point_id:"math", source:"mastery_path", timestamp:55,
  assessment_type:"quiz", result:"correct", hints_used:0, evidence_id:"e", feedback:"private text" };
const report = { id:"math", attempts:[attempt], evidence:[event] };
const quiz = { phase:"reviewing", stageId:"s", sceneId:"q", attemptId:"a", questions:[{id:"one"}],
  answers:{one:"private text"},results:[{questionId:"one", status:"correct", correct:true, earned:1}] };

test("both pinned native views retain their original anchors and mount only one review",()=>{
  for (const [path,anchor] of [
    ["deeptutor/web/components/space/learning/ObjectiveDetail.tsx","<GateBar "],
    ["openmaic/components/scene-renderers/quiz-view.tsx","<ScoreBanner "],
  ]) {
    const source=readFileSync(new URL("../../../upstream/"+path,import.meta.url),"utf8");
    const apply=s=>load.call({resourcePath:path},s);
    const built=apply(source);
    assert.equal(built.split("<LearningReview ").length,2);
    assert.equal(built.split(anchor).length,source.split(anchor).length);
    assert.throws(()=>apply(source.replace(anchor,"")),/placement/);
    assert.throws(()=>apply(source+source),/placement/);
  }
});

test("voided, unsupported, mismatched and unconfirmed attempts never become evidence",()=>{
  for(const row of [{voided:true},{is_correct:false},{at:NaN},{question_id:"elsewhere"}])
    assert.equal(objectiveReview({...report,attempts:[{...attempt,...row}]}).matched,0);
  for(const row of [{source:"chat"},{result:"canceled"},{knowledge_point_id:"other"},
    {assessment_type:"qualitative"},{timestamp:null},{question_id:""}])
    assert.equal(objectiveReview({...report,evidence:[{...event,...row}]}).matched,0);
  assert.equal(objectiveReview({...report,evidence:[]}).matched,0);
  assert.equal(objectiveReview({attempts:[attempt]}),null);
  assert.equal(objectiveReview({...report,evidence_count:70}).incomplete,true);
});

test("a hint outweighs the attempt default, a retry count alone is not assistance",()=>{
  const read=row=>objectiveReview({...report,evidence:[{...event,...row}]}).counts;
  assert.equal(read({attempt_count:12}).independent,1);
  assert.equal(read({visual_context:{hints_used:1}}).assisted,1);
  assert.equal(read({hints_used:1}).assisted,1);
  assert.equal(read({hints_used:undefined}).unknown,1);
  assert.equal(objectiveReview({...report,attempts:[{...attempt,independent:false}]}).counts.assisted,1);
  assert.equal(objectiveReview(report).recovery,false);
});

test("replay does not accumulate and conflicting keys cannot vote twice",()=>{
  const before=JSON.stringify(report);
  const review=objectiveReview(report);
  assert.deepEqual(review,objectiveReview(report));
  assert.equal(review.matched,1);
  assert.ok(!JSON.stringify(review).includes("private text"));
  assert.equal(JSON.stringify(report),before);
  assert.equal(objectiveReview({...report,attempts:[attempt,attempt]}).matched,0);
  assert.equal(objectiveReview({...report,evidence:[event,{...event,result:"incorrect"}]}).matched,0);
  assert.equal(objectiveReview({...report,evidence:[event,{...event,question_id:"other"}]}).matched,0);
});

test("an isolated partial answer does not imply a diagnosis or permanent learning pattern",()=>{
  const out=objectiveReview({...report,attempts:[{...attempt,is_correct:false}],evidence:[{...event,result:"partial"}]});
  assert.equal(out.counts.partial,1);
  assert.equal(out.counts.revisit,0);
  assert.equal(out.recovery,false);
});

test("only the current completed classroom review is eligible",()=>{
  for(const phase of ["not_started","submitting","answering","grading","failed","canceled"])
    assert.equal(classroomReview({...quiz,phase}),null);
  for(const field of ["stageId","sceneId","attemptId"]) assert.equal(classroomReview({...quiz,[field]:null}),null);
  const out=classroomReview(quiz);
  assert.deepEqual(out,{revisit:[],partial:[],skipped:[],ungraded:[]});
  assert.ok(!JSON.stringify(out).includes("private text"));
});

test("a grading failure, partial credit and a skipped answer are separate from a miss",()=>{
  const failed={questionId:"one",correct:null,status:"incorrect",earned:0.5};
  for (const results of [[],[failed],[failed,quiz.results[0]],[{...failed,correct:true}],[{...failed,earned:NaN}]]) {
    const out=classroomReview({...quiz,results});
    assert.deepEqual(out.ungraded,[1]);
    assert.deepEqual(out.revisit,[]);
  }
  const missed={...failed,correct:false,earned:0};
  assert.deepEqual(classroomReview({...quiz,results:[missed]}).revisit,[1]);
  assert.deepEqual(classroomReview({...quiz,results:[{...missed,earned:.5}]}).partial,[1]);
  assert.deepEqual(classroomReview({...quiz,results:[missed],answers:{}}).skipped,[1]);
});
