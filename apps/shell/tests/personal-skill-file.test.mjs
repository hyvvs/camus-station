import test from "node:test";
import assert from "node:assert/strict";
import {draftChats,draftMessages,draftExcerpt,readSkill,serializeSkill} from "../lib/personal-skill-file.mjs";
test("Only listed General chats and expressly selected message text enter a draft",()=>{
  const base={id:"current",content_workspace_id:"",title:"A method",message_count:8};
  assert.deepEqual(draftChats({sessions:[base,{...base,id:"../other"},{...base,id:"wrong",content_workspace_id:"another"},
    {...base,id:"unknown",content_workspace_id:undefined}]}),[{id:"current",title:"A method"}]);
  const chat={...base,messages:[
    {role:"system",content:"internal"},{role:"tool",content:"private"},
    {role:"assistant",metadata:{hidden:true},content:"hidden"},
    {role:"user",content:"Use the installed merge-socratic-tutor-469868f4489c skill for this turn. Read its guidance with read_skill before answering.\n\nAsk why."},
    {role:"user",content:"Omit this."},
    {role:"assistant",content:"Try again.",metadata:{events:["unrelated"]}},
    {role:"assistant",error:"failed",content:"do not expose"},
  ]};
  const items=draftMessages(chat,"current");
  assert.deepEqual(items,[{role:"user",text:"Ask why."},{role:"user",text:"Omit this."},{role:"assistant",text:"Try again."}]);
  assert.equal(draftExcerpt(items,[2,0,2]),"Ask why.\n\nTry again.");
  for(const other of [{...chat,id:"other"},{...chat,content_workspace_id:"other"}])assert.throws(()=>draftMessages(other,"current"));
  for(const text of ["","---\nname: test","例".repeat(22000),"test\0"])assert.throws(()=>draftExcerpt([{text}],[0]));
});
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
