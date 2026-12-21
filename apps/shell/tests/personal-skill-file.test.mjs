import test from "node:test";
import assert from "node:assert/strict";
import {readSkill,serializeSkill} from "../lib/personal-skill-file.mjs";
const file=text=>new File([text],"SKILL.md");
test("Personal Markdown preserves quotes, accents and exact instructions",async()=>{
  const text={handle:"my-study",description:'Résumé: "why?" #1',instructions:"Compare.\n\n---\n例"};
  assert.deepEqual(await readSkill(file(serializeSkill(text).replaceAll("\n","\r\n"))),{...text,handle:"study"});
  assert.deepEqual(await readSkill(file("  Say hello.  ")),{handle:"",description:"",instructions:"Say hello."});
});
test("No tools, duplicate keys, invalid UTF-8 or excess bytes in personal drafts",async()=>{
  for(const entry of ["tools: read","name: other","permissions: true","  extra: field"]){
    await assert.rejects(readSkill(file("---\nname: study\ndescription: x\n"+entry+"\n---\nbody")));
  }
  for(const item of [file("例".repeat(22000)),file(new Uint8Array([0xff])),file("x".repeat(72000)),file("---\nx")])
    await assert.rejects(readSkill(item));
});
