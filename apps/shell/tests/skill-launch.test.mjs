import test from "node:test";
import assert from "node:assert/strict";
import {commandPrompt,studyPrompt} from "../lib/skill-launch.mjs";

test("pinned skill form and typed arguments are identical draft text",()=>{
  const launcher={"commands":[{"name":"review","label":"Review chapter","fields":[{"name":"chapter","label":"Chapter","type":"number","required":true},{"name":"focus","label":"Focus","type":"choice","options":["Practice","Review"]}]}]};
  const form=commandPrompt("Ice",launcher,"review",{chapter:"3",focus:"Review"});
  assert.equal(form.text,"Review chapter (review)\nIce\nChapter: 3\nFocus: Review");
  assert.deepEqual(commandPrompt("/review Ice --focus Review --chapter 3",launcher),form);
  assert.equal(commandPrompt("Ice",launcher),null);
  for(const raw of ["/other","/review","/review --chapter -1","/review --chapter 1 --chapter 2",
     "/review --chapter 1 --focus Other","/review --chapter 1 --url test","/review @bot --chapter 3"]){
    assert.ok(commandPrompt(raw,launcher).error,raw);
  }
});
test("plain draft requests stay optional and unchanged",()=>{
  for(const text of ["","Ice and water","A/B","Long -- note","¿Qué pasa?"])
    assert.equal(studyPrompt(text).text,text);
});
test("form and typed options produce identical plain guidance",()=>{
  assert.deepEqual(studyPrompt('Ice --mode compare --with "liquid water" --level=beginner --format table'),
    studyPrompt("Ice",{mode:"compare",with:"liquid water",level:"beginner",format:"table"}));
  assert.equal(studyPrompt("Ice --mode quiz --count 10").text,"Ice\nActivity: Quiz\nQuestions: 10");
});
test("reject ambiguous, oversized and misrouted launches",()=>{
  for(const value of ["A --mode compare","A --mode compare --with /other","A --count 1",
    "A --mode quiz --count 11","A --mode practice --count 0","A --mode quiz --mode practice",
    "A --mode constructor","A --unknown yes","--mode quiz","A --with ice","A --mode /mode",
    "A --mode compare --with @agent","A\nB","A @bot","A"+"a".repeat(1500)]){
    assert.ok(studyPrompt(value).error,value);
  }
  assert.ok(studyPrompt("A --mode quiz",{level:"advanced"}).error);
  assert.ok(studyPrompt("A",{mode:"compare",with:"a".repeat(251)}).error);
});
