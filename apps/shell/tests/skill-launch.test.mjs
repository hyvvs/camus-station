import test from "node:test";
import assert from "node:assert/strict";
import {studyPrompt} from "../lib/skill-launch.mjs";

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
