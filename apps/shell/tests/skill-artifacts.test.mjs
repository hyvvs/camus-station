import test from "node:test";
import assert from "node:assert/strict";
import {draftMessages} from "../lib/personal-skill-file.mjs";
import {artifacts,matchOutputs,openArtifact,outputIndex} from "../lib/skill-artifacts.mjs";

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

test("filter visible outputs by file, answer and page without opening originals",()=>{
  const answers=[reply("Start"),...messages,reply("[Doc]("+ref+"chapter%201.md) "+ref+"chapter%201.md")];
  const index=outputIndex(answers);
  const hits=(kind,query)=>matchOutputs(index,answers,kind,query).map(row=>row.index);
  assert.deepEqual(hits("file","CHAPTER 1.md"),[1,3]);
  assert.equal(index[3].files.length,1);
  assert.deepEqual(hits("page","Ice"),[2]);
  assert.deepEqual(hits("","start"),[0]);
  assert.deepEqual(hits("file","start"),[]);
  assert.deepEqual(outputIndex(answers,"named").map(row=>row.files.length),[0,0,1,0]);
});

test("Verify native publications against the visible reply, active scope and file contents",async()=>{
  const workspace_id="ws_"+"1".repeat(32), workspace_item_id="wsi_"+"2".repeat(32);
  const bytes="A new result";
  const sha256=Buffer.from(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(bytes))).toString("hex");
  const path="/files/workspace-items/"+workspace_id+"/"+workspace_item_id;
  for(const scope of ["","course_7"]){
    const query="?dt_workspace="+scope;
    const file={origin:"workspace",generated:true,workspace_id,workspace_item_id,sha256,filename:"Study.md",url:path+query};
    const invalid=[{hidden:true},{internal:true},{generated:false},{url:path+"?dt_workspace=other"},
      {workspace_item_id:"wsi_"+"3".repeat(32)},{data_workspace_id:"other"},{filename:"../Study.md"},
      {origin:"upload"},{sha256:""},{url:"https://example.org"+path+query}];
    const draft={id:"lesson",content_workspace_id:scope,messages:[
      {role:"assistant",content:"",attachments:invalid.map(change=>({...file,...change}))},
      {id:27,role:"assistant",content:"",attachments:[file]},
      {role:"assistant",content:"withdrawn",hidden:true,attachments:[file]}
    ]};
    const rows=draftMessages(draft,"lesson",scope);
    const session={...draft,content_workspace_id:undefined,preferences:{workspace_id:scope}};
    assert.deepEqual(draftMessages(session,"lesson",scope),rows);
    assert.throws(()=>draftMessages({...session,content_workspace_id:"other"},"lesson",scope));
    assert.equal(rows.length,1);
    const refs=await artifacts(rows,signal,scope);
    assert.deepEqual(refs.map(r=>r.name),["Study.md"]);
    const item={kind:"file",artifactId:refs[0].artifactId,sourceId:"lesson",scope};
    let text=bytes, revoked=false;
    const request=async(url,opts)=>{
      assert.equal(opts.redirect,"error");
      if(url==="/native/tutor/api/sessions/lesson"+query)return Response.json(draft);
      assert.equal(url,"/native/tutor"+path+query);
      return new Response(text,{status:revoked?403:200});
    };
    assert.equal((await openArtifact(item,signal,request)).text,bytes);
    assert.deepEqual(outputIndex(rows,scope)[0].files,[{name:"Study.md",kind:"file"}]);
    if(scope){
      assert.equal(rows[0].messageId,27);
      const anchored={...item,messageId:27};
      assert.equal((await openArtifact(anchored,signal,request)).text,bytes);
      draft.messages[1].id=28;
      await assert.rejects(openArtifact(anchored,signal,request));
      draft.messages[1].id=27;
    }
    text="another edition";
    await assert.rejects(openArtifact(item,signal,request));
    text=bytes;
    // The file service may finish a permitted read after the reply was hidden.
    // Recheck the session after the last byte, before showing any of the text.
    let delivered=false;
    await assert.rejects(openArtifact(item,signal,async(url,options)=>{
      if(delivered)return Response.json({...draft,messages:[]});
      if(!url.includes("/api/sessions/"))delivered=true;
      return request(url,options);
    }));
    assert(delivered);
    revoked=true;
    await assert.rejects(openArtifact(item,signal,request));
    if(scope)assert.deepEqual(await artifacts(messages.slice(0,1),signal,scope),[]);
    draft.messages=[];
    await assert.rejects(openArtifact(item,signal,request));
  }
});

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
  let received=false;
  await assert.rejects(openArtifact(item,signal,async url=>{
    if(url.includes("/api/sessions/"))return Response.json(received?{...session,messages:[]}:session);
    received=true;
    return new Response("No longer visible");
  }));
  assert(received);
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
