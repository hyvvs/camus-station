import test from "node:test";
import assert from "node:assert/strict";
import {draftChats,draftMessages,draftExcerpt,exportReplies,readSkill,serializeSkill,versionDraft} from "../lib/personal-skill-file.mjs";
test("Reply downloads use only selected visible responses, in order, as plain text",()=>{
  const messages=draftMessages({id:"test",content_workspace_id:"",messages:[
    {role:"user",content:"private prompt"},{role:"assistant",content:"A"},
    {role:"assistant",content:"hidden",metadata:{internal:true}},
    {role:"assistant",content:"tool",tool_call_id:"t"},
    {role:"assistant",content:"failed",status:"error"},
    {role:"assistant",content:"<img src=example>"},
    {role:"assistant",content:"unselected"}]},"test");
  assert.equal(exportReplies(messages,[2,1,1,0]),"A\n\n<img src=example>\n");
  assert.throws(()=>exportReplies(messages,[0]));
  assert.throws(()=>exportReplies([{role:"assistant",text:"é".repeat(530000)}],[0]));
});
test("Version drafts are separate copies with a bounded handle and no inherited authority",()=>{
  const row={review:"personal-instructions",name:"my-compare",versionRef:"sha256:"+"e".repeat(64)};
  const skill={handle:row.name,description:"Check",instructions:"One question",destinations:["tutor"],grant:"private"};
  const draft=versionDraft(skill,row,[{handle:"my-compare-v2"},{native:{id:"my-compare-v3"}}]);
  assert.equal(draft.handle,"compare-v4");
  assert.deepEqual(draft.original,{handle:row.name,description:"Check",instructions:"One question",versionRef:row.versionRef});
  assert.equal(draft.destinations,undefined);
  assert.equal(draft.grant,undefined);
  assert.equal(versionDraft({...skill,handle:"my-check-v7"},{...row,name:"my-check-v7"},[]).handle,"check-v8");
  const name="my-"+"a".repeat(57)+"-xyz";
  assert.equal(versionDraft({...skill,handle:name},{...row,name},[]).handle,"a".repeat(57)+"-v2");
  for(const change of [{review:"changed"},{package:{}},{versionRef:"v2"},{name:"my-other"}])
    assert.throws(()=>versionDraft(skill,{...row,...change},[]));
});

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
