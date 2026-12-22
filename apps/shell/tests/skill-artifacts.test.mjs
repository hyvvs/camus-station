import test from "node:test";
import assert from "node:assert/strict";
import {draftMessages} from "../lib/personal-skill-file.mjs";
import {artifacts,openArtifact} from "../lib/skill-artifacts.mjs";

const root="/files/outputs/workspace/";
const ref=root+"chat/chat/sample/exec/";
const reply=text=>({role:"assistant",text});
const signal=new AbortController().signal;
const messages=[reply("[Doc]("+ref+"chapter%201.md)"),reply("~~~html\n<h2>Ice</h2>\n~~~")];
const session={id:"a_7",content_workspace_id:"",messages:messages.map(({text})=>({role:"assistant",content:text}))};
const lookup=async index=>{
  const {kind,artifactId}=(await artifacts(messages))[index];
  return {kind,artifactId,sourceId:session.id};
};

test("only expose native generated links and explicitly fenced HTML from replies",async()=>{
  const results=await artifacts([...messages,...messages,{role:"user",text:ref+"private.txt"},
    reply(root+"outputs/chat/a/b/cli/notes.pdf"),
    reply(root+"chat/video_lesson/a/artifacts/lesson.html"),
    reply(root+"chat/deep_solve/a/artifacts/知识.txt"),
    reply(root+"chat/chat/a/media/audio.mp3"),
    reply("~~~other\n"+ref+"data.md\n~~~")]);
  assert.deepEqual(results.map(r=>r.name),["chapter 1.md","Chat page.html","notes.pdf","lesson.html","知识.txt","audio.mp3"]);
  assert.equal(results[1].inline,"<h2>Ice</h2>");
  assert.equal(results[3].kind,"page");
});
test("private, external, noncanonical and unsupported links stay out of Saved",async()=>{
  const bad=["..","%2e%2e","%252e%252e","%2F","other%5cname","a%0db","a%00","path%3Fa","%u1","."];
  const inputs=[...bad.map(s=>ref+s+"/part.md"),...["secret.py","a.html?query","a.html#x",".env.txt","a.svg","a.exe"].map(s=>ref+s),
    "https://host"+ref+"file.txt","//bad"+ref+"file.txt",root+"chat/video_lesson/a/artifacts/hidden.html",
    root+"chat/a/secret.txt",root+"config/a.md"];
  assert.deepEqual(await artifacts(inputs.map(reply)),[]);
});
test("recheck the visible reply and authenticated original every time",async()=>{
  const item=await lookup(0);
  let downloads=0;
  const read=async(url,options)=>{
    assert.equal(options.cache,"no-store");
    assert.equal(options.redirect,"error");
    if(url.includes("/api/sessions/"))return Response.json(session);
    assert.equal(url,"/native/tutor"+ref+"chapter%201.md?dt_workspace=");
    downloads++;
    return new Response("Chapter "+downloads);
  };
  assert.equal((await openArtifact(item,signal,read)).text,"Chapter 1");
  assert.equal((await openArtifact(item,signal,read)).text,"Chapter 2");
  const inline=await lookup(1);
  assert.equal((await openArtifact(inline,signal,read)).text,"<h2>Ice</h2>");
  for(const changed of [{id:"other"},{content_workspace_id:"private"},{messages:[]},
    ...[{hidden:true},{metadata:{internal:true}},{status:"failed"},{role:"user"}].map(o=>({messages:[{...session.messages[0],...o}]}))]){
    let calls=0;
    await assert.rejects(openArtifact(item,signal,async()=>{calls++;return Response.json({...session,...changed});}));
    assert.equal(calls,1);
  }
  assert.equal(downloads,2);
});
test("retain only generated attachments in visible General assistant replies",async()=>{
  const base={role:"assistant",content:"",attachments:[
    {generated:true,url:ref+"deck.pptx?dt_workspace="},
    {generated:true,url:ref+"other.md?dt_workspace=private"},
    {generated:true,url:ref+"private.txt",workspace_id:"elsewhere"},
    {generated:true,url:ref+"hidden.txt",hidden:true},
    {generated:false,url:ref+"upload.png"},
    {generated:true,url:ref+"private.json"},
  ]};
  const items=draftMessages({...session,messages:[base,{...base,role:"user"},{...base,hidden:true}]},session.id);
  assert.equal(items.length,1);
  assert.deepEqual((await artifacts(items)).map(row=>row.name),["deck.pptx"]);
});
test("deny stale content, cancellation, oversize and missing originals",async()=>{
  const item=await lookup(0);
  const once=async()=>Response.json(session);
  await assert.rejects(openArtifact({...item,sourceId:"../x"},signal,once));
  await assert.rejects(openArtifact({...item,kind:"page"},signal,once));
  await assert.rejects(openArtifact(item,AbortSignal.abort(),once));
  for(const bad of [new Response("",{status:404}),new Response("x",{headers:{"content-length":"8388609"}}),
    new Response(new Uint8Array(8388609))]){
    await assert.rejects(openArtifact(item,signal,async url=>url.includes("/api/sessions/")?once():bad));
  }
});
