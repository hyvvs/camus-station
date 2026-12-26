import test from "node:test";
import assert from "node:assert/strict";
import {conversationOutputs,originals,outputMessages,runPage,timeline,watchWorkspace} from "../lib/skill-history.mjs";
import {pageRequest,plainReply,studyDocument} from "../lib/study-page.mjs";

test("Skill changes supersede open reads and only visible connected sessions poll",async t=>{
  const win=new EventTarget(),doc=new EventTarget(),timers=new Map();
  globalThis.window=win;
  globalThis.document=doc;
  t.mock.method(globalThis,"setTimeout",(fn,ms)=>{timers.set(fn,ms);return fn;});
  t.mock.method(globalThis,"clearTimeout",fn=>timers.delete(fn));
  const idle=()=>new Promise(resolve=>setImmediate(resolve));
  const calls=[],shown=[];
  const unsubscribe=watchWorkspace(signal=>new Promise(resolve=>{
    const value=calls.length;
    calls.push({signal,finish(){if(!signal.aborted)shown.push(value);resolve();}});
  }),()=>shown.push(null),{shared:true,skills:true});
  t.after(()=>{unsubscribe();delete globalThis.window;delete globalThis.document;});
  await idle();
  win.dispatchEvent(new Event("camus:skills-changed"));
  await idle();
  assert(calls[0].signal.aborted);
  calls[1].finish();
  calls[0].finish();
  await idle();
  assert.deepEqual(shown,[1]);
  assert.deepEqual([...timers.values()],[15000]);
  [...timers.keys()][0]();
  await idle();
  assert.equal(calls.length,3);
  win.dispatchEvent(new Event("offline"));
  calls[2].finish();
  win.dispatchEvent(new Event("focus"));
  win.dispatchEvent(new Event("camus:skills-refresh"));
  await idle();
  assert.deepEqual(shown,[1,null]);
  assert.equal(timers.size,0);
  doc.hidden=true;
  win.dispatchEvent(new Event("online"));
  await idle();
  assert.equal(calls.length,3);
  doc.hidden=false;
  doc.dispatchEvent(new Event("visibilitychange"));
  await idle();
  assert.equal(calls.length,4);
  calls[3].finish();
  await idle();
  assert.deepEqual(shown,[1,null,3]);
  unsubscribe();
  win.dispatchEvent(new Event("pageshow"));
  await idle();
  assert.equal(calls.length,4);
  assert.equal(timers.size,0);
});

test("Cross-chat pages read distinct scoped originals with bounded concurrency and isolate denials",async t=>{
  const scope="ws_a",signal=new AbortController().signal;
  const ids=["first","second","other","first","gone","moved","third","fourth","next"];
  let active=0,peak=0,revoked=false;
  const calls=[];
  t.mock.method(globalThis,"fetch",async(url,options)=>{
    const {pathname,searchParams}=new URL(url,"https://camus.test");
    assert.equal(searchParams.get("dt_workspace"),scope);
    assert.equal(options.cache,"no-store");
    if(pathname.endsWith("/sessions")){
      assert.equal(searchParams.get("limit"),"9");
      return Response.json({sessions:ids.slice(Number(searchParams.get("offset"))).map(id=>({
        id,title:"Chat "+id,content_workspace_id:id==="other"?"ws_b":scope,message_count:4
      }))});
    }
    const id=pathname.split("/").pop();
    calls.push(id);
    peak=Math.max(peak,++active);
    await new Promise(resolve=>setTimeout(resolve,id==="first"?12:1));
    active--;
    if(id==="gone" || (revoked && id==="second"))return new Response("",{status:403});
    return Response.json({id,preferences:{workspace_id:id==="moved"?"ws_b":scope,selected_branches:{"1":3}},
      messages:[{role:"user",id:1,content:"Question"},
        {role:"assistant",id:2,parent_message_id:1,content:"Other branch"},
        {role:"assistant",id:3,parent_message_id:1,content:"Visible "+id},
        {role:"assistant",id:4,parent_message_id:3,hidden:true,content:"Internal"}]});
  });
  const first=await conversationOutputs(0,signal,scope);
  assert.equal(peak,3);
  assert.deepEqual(calls.sort(),["first","fourth","gone","moved","second","third"]);
  assert(first.more && first.unavailable);
  assert.deepEqual(first.rows.map(r=>r.id),["first","second","third","fourth"]);
  assert(!/Question|Internal|Other branch|gone|moved/.test(JSON.stringify(first)));
  for(const row of first.rows)assert.deepEqual(row.results.map(r=>r.text),["Visible "+row.id]);
  revoked=true;
  assert(!JSON.stringify(await conversationOutputs(0,signal,scope)).includes("second"));
  const last=await conversationOutputs(8,signal,scope);
  assert(!last.more && !last.unavailable);
  assert.deepEqual(last.rows.map(r=>r.href),["/chat/next?dt_workspace=ws_a"]);
});

test("A denied or changed reply is reported before a slower chat finishes",async t=>{
  const scope="ws_a",signal=new AbortController().signal;
  const events=[];
  let release,deny,updated;
  const hold=new Promise(resolve=>{release=resolve;});
  const first=new Promise(resolve=>{deny=resolve;});
  const second=new Promise(resolve=>{updated=resolve;});
  t.mock.method(globalThis,"fetch",async url=>{
    if(url.includes("limit="))return Response.json({sessions:["slow","gone","edited"].map(id=>({
      id,content_workspace_id:scope,message_count:1
    }))});
    const id=url.split("?")[0].split("/").pop();
    if(id==="slow")await hold;
    if(id==="gone")return new Response("",{status:403});
    return Response.json({id,content_workspace_id:scope,messages:[{role:"assistant",content:"Revised"}]});
  });
  const result=conversationOutputs(0,signal,scope,change=>{
    events.push(change);
    if(change.id==="gone")deny(change.row);
    if(change.id==="edited")updated(change.row);
  });
  try{
    assert.equal(await first,null);
    assert.equal((await second).results[0].text,"Revised");
    assert.deepEqual(events[0].listed,["slow","gone","edited"]);
    assert.equal(events.length,3);
  }finally{release();}
  assert.deepEqual((await result).rows.map(r=>r.id),["slow","edited"]);
});

test("An expired workspace session invalidates the entire results page",async t=>{
  const scope="ws_a",signal=new AbortController().signal;
  t.mock.method(globalThis,"fetch",async url=>{
    if(url.includes("limit="))return Response.json({sessions:["one","two"].map(id=>({
      id,content_workspace_id:scope,message_count:1
    }))});
    if(url.includes("/two?"))return new Response("",{status:401});
    return Response.json({id:"one",content_workspace_id:scope,messages:[{role:"assistant",content:"Earlier"}]});
  });
  await assert.rejects(conversationOutputs(0,signal,scope),{status:401});
});

test("An interrupted cross-chat search drops late results and cancels outstanding work",async t=>{
  const controller=new AbortController();
  let requests=0;
  t.mock.method(globalThis,"fetch",async url=>{
    if(url.includes("limit="))return Response.json({sessions:Array.from({length:8},(_,i)=>({
      id:"c"+i,content_workspace_id:"",message_count:1
    }))});
    requests++;
    controller.abort();
    return Response.json({id:"c0",messages:[{role:"assistant",content:"Late reply"}]});
  });
  await assert.rejects(conversationOutputs(0,controller.signal),{name:"AbortError"});
  await assert.rejects(conversationOutputs(0,controller.signal),{name:"AbortError"});
  assert.equal(requests,1);
});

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
