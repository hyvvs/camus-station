import test from "node:test";
import assert from "node:assert/strict";
import {originals,outputMessages,runPage,timeline} from "../lib/skill-history.mjs";
import {pageRequest,plainReply,studyDocument} from "../lib/study-page.mjs";

test("A workspace edit on another client removes the old branch and its publications",async t=>{
  const scope="ws_a",signal=new AbortController().signal;
  const messages=[
    {id:1,parent_message_id:null,role:"user",content:"First"},
    {id:2,parent_message_id:1,role:"assistant",content:"Old"},
    {id:3,parent_message_id:2,role:"assistant",content:"Old detail"},
    {id:4,parent_message_id:1,role:"assistant",content:"New"}
  ];
  let selected_branches={"1":4};
  t.mock.method(globalThis,"fetch",async()=>Response.json({id:"s",messages,
    preferences:{workspace_id:scope,selected_branches}}));
  const read=async()=>(await outputMessages("s",signal,scope)).map(r=>r.text);
  assert.deepEqual(await read(),["New"]);
  selected_branches={"1":2};
  assert.deepEqual(await read(),["Old","Old detail"]);
  selected_branches={"1":3};
  assert.deepEqual(await read(),["Old","Old detail","New"]);
  selected_branches={"1":4};
  for(let id=5;id<16000;id++)messages.push({id,parent_message_id:id===5?3:id-1,role:"assistant",content:"Old"});
  assert.deepEqual(await read(),["New"]);
});

test("Only selected workspace originals are loaded, including earlier chat pages",async t=>{
  const scope="class_a", signal=new AbortController().signal,calls=[];
  t.mock.method(globalThis,"fetch",async url=>{
    calls.push(url);
    if(url.includes("notebooks"))return Response.json({notebooks:[{id:"field",name:"Fieldwork"},
      {id:"old",content_workspace_id:"",name:"General"}]});
    if(url.includes("/sessions/c?"))return Response.json({id:"c",content_workspace_id:"",
      messages:[{role:"assistant",content:"Wrong workspace"}]});
    return Response.json({sessions:[scope,undefined,"","class_b"].map((id,i)=>({
      id:i?"other"+i:"c",title:"Chat",content_workspace_id:id,message_count:1
    }))});
  });
  const result=await originals("chats",32,signal,scope);
  assert.deepEqual(result.rows.map(row=>row.href),["/chat/c?dt_workspace=class_a"]);
  const notes=await originals("notes",0,signal,scope);
  assert.deepEqual(notes.rows.map(row=>row.href),["/notebooks/field?dt_workspace=class_a"]);
  await assert.rejects(outputMessages("c",signal,scope));
  for(const kind of ["sessions","skills","lessons"])await assert.rejects(originals(kind,0,signal,scope));
  assert.equal(calls.length,3);
  assert(calls.every(url=>url.includes("dt_workspace=class_a")));
  assert(calls[0].endsWith("&offset=32"));
});

test("Original sessions stay scoped, linked skill chats appear once, and runs remain reopenable",async()=>{
  const session={id:"abc",content_workspace_id:"",message_count:2,title:"Sample"};
  const chats=runPage("chats",{sessions:[session,{...session,id:"other",content_workspace_id:"other"},
    {...session,id:"unscoped",content_workspace_id:undefined},{...session,id:"../other"}]});
  const skills=runPage("skills",{chats:[{chatId:"one",nativeSessionId:"abc"}]});
  assert.equal(chats.length,1);
  assert.equal(timeline({chats,skills}).length,1);
  assert.equal(timeline({skills,chats})[0].chatId,"abc");
  const sessions=runPage("sessions",[...["queued","failed","cancelled","succeeded"].map((status,i)=>({
    id:"run"+i,status,updatedAt:i+1})),{id:"run&x=1"}]);
  assert.deepEqual(timeline({sessions}).map(row=>row.detail),["Completed","Cancelled","Failed","Queued"]);
  assert.equal(sessions[0].href,"/workspace?session=run0");
  const run={...sessions[0],stageId:"abc"};
  assert(!timeline({sessions:[run]})[0].lesson);
  const lesson={key:"lessons/abc",group:"lessons",id:"abc",title:"Lesson",updated:0};
  assert.equal(timeline({sessions:[run],lessons:[lesson]})[0].lesson,lesson);
  assert.throws(()=>runPage("sessions",{}));
  await assert.rejects(outputMessages("../x"));
});
test("Older pages retain the General scope and a withdrawn session no longer supplies replies",async t=>{
  const signal=new AbortController().signal;
  const calls=[];
  let revoked=false;
  t.mock.method(globalThis,"fetch",async(url,options)=>{
    calls.push(url);
    assert.equal(options.cache,"no-store");
    assert.equal(options.credentials,"same-origin");
    assert.equal(options.signal,signal);
    if(url.includes("/sessions/a32?"))return Response.json(revoked?{}:{
      id:"a32",content_workspace_id:"",messages:[
        {role:"user",content:"Question"},
        {role:"assistant",hidden:true,content:"Hidden"},
        {role:"assistant",status:"failed",content:"Not saved"},
        {role:"assistant",content:"Answer"},
      ]
    },{status:revoked?404:200});
    const offset=Number(new URL(url,"https://example.invalid").searchParams.get("offset"));
    return Response.json({sessions:Array.from({length:offset?1:32},(_,i)=>({
      id:"a"+(offset+i),content_workspace_id:"",message_count:2,title:"Chat "+(offset+i)
    }))});
  });
  const a=await originals("chats",0,signal),b=await originals("chats",32,signal);
  assert(a.more && !b.more);
  assert.equal(timeline({chats:[...a.rows,...b.rows,...a.rows]}).length,33);
  assert.deepEqual(await outputMessages(b.rows[0].id,signal),[{role:"assistant",text:"Answer"}]);
  revoked=true;
  await assert.rejects(outputMessages("a32",signal));
  assert.deepEqual(calls,[
    "/native/tutor/api/sessions?limit=32&dt_workspace=&offset=0",
    "/native/tutor/api/sessions?limit=32&dt_workspace=&offset=32",
    "/native/tutor/api/sessions/a32?dt_workspace=",
    "/native/tutor/api/sessions/a32?dt_workspace="
  ]);
});

test("A page has no authority beyond a short reply or copy proposal for this viewer",()=>{
  const frame={},data={tag:"camus-study",token:"abc",action:"reply",text:" Recall "};
  const event={source:frame,origin:"null",data};
  assert.deepEqual(pageRequest(event,frame,"abc"),{action:"reply",text:"Recall"});
  for(const change of [{source:{}},{origin:"https://example.org"},{data:{...data,extra:"x"}},
    {data:{...data,action:"send"}},{data:{...data,text:"X".repeat(1501)}},{data:{...data,token:"old"}}])
    assert.equal(pageRequest({...event,...change},frame,"abc"),null);
  for(const text of [""," /command","Read\n@partner question","x\u0000","x".repeat(1501)])assert(!plainReply(text));
  assert(plainReply("Why did this work?"));
});
test("Cards keep raw model output inert and use a fresh frame capability each time",()=>{
  const input="</pre><script>test()</script><img src=x>";
  const first=studyDocument(input,true,true),next=studyDocument(input,true,false);
  assert.notEqual(first.token,next.token);
  assert(!first.html.includes(input));
  assert(first.html.includes("&lt;script&gt;"));
  assert(first.html.includes("default-src 'none'"));
  assert.throws(()=>studyDocument("x".repeat(524289),true,true),RangeError);
});
