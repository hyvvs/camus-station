import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createRequire} from 'node:module';
import adapt from '../continuous/chat-controls-loader.cjs';

const native = new URL('../../../upstream/deeptutor/web/', import.meta.url);
const ts=createRequire(new URL('package.json',native))('typescript');

test('Classroom checks consumed personal skills by owner, identity and exact instructions',async()=>{
  const text=readFileSync(new URL('../continuous/classroom-skill-guard.ts',import.meta.url),'utf8');
  const js=ts.transpileModule(text,{compilerOptions:{target:ts.ScriptTarget.ES2022,
    module:ts.ModuleKind.CommonJS}}).outputText;
  const api={};
  new Function("exports",js)(api);
  const a={id:"usk_one",source:"user",name:"guide",content:"original",virtualFileContent:"exact"};
  const b={...a,id:"usk_two",name:"check"};
  let live=[a,b],reads=0;
  const lease=api.guardPersonalSkills(async()=>{reads++;return live;});
  lease.track({...a,source:"builtin"});
  await lease.check();
  assert.equal(reads,0);
  [a,b].forEach(lease.track);
  await lease.check();
  for(const edited of [{id:"usk_new"},{virtualFileContent:"edit"},{content:"edited"},{name:"renamed"},
                         {description:"new"},{source:"builtin"}]){
    live=[a,{...b,...edited}];
    if(live[1].id===b.id)lease.track(live[1]);
    await assert.rejects(lease.check(),/Review it in Skills/);
  }
  live=[b];
  await assert.rejects(lease.check(),/Review it in Skills/);
  live=[a,b];
  await lease.check();
});

test('Classroom worker receipts isolate owners, fail closed on partial writes and preserve later messages',async t=>{
  const fs=await import('node:fs/promises');
  const dir=await fs.mkdtemp((await import('node:os')).tmpdir()+'/camus-receipts-');
  t.after(()=>fs.rm(dir,{recursive:true,force:true}));
  const text=readFileSync(new URL('../continuous/classroom-skill-receipts.ts',import.meta.url),'utf8');
  const js=ts.transpileModule(text,{compilerOptions:{target:ts.ScriptTarget.ES2022,
    module:ts.ModuleKind.CommonJS}}).outputText;
  const api={};
  new Function("exports","require","process",js)(api,createRequire(import.meta.url),{cwd:()=>dir});
  const first={id:"usk_one",source:"user",name:"guide",content:"original",virtualFileContent:"exact"};
  const edited={...first,content:"edited"};
  let seq=40;
  const open=(owner="owner")=>api.skillReceipts(owner,"session",()=>seq);
  await open().record([first]);
  await open().record([first]);
  assert.deepEqual(await open().restore([first]),[first]);
  assert.deepEqual(await open("another").restore([]),[]);
  for(const copy of [[],[edited],[{...first,id:"usk_two"}],[first,first]]){
    await assert.rejects(open().restore(copy),/Review it in Skills/);
  }
  await assert.rejects(open().record([edited]),/Review it in Skills/);
  const base=dir+'/data/.camus-skill-jobs/';
  const [scope]=await fs.readdir(base);
  const [file]=await fs.readdir(base+scope);
  const path=base+scope+'/'+file;
  for(const value of [scope,file,await fs.readFile(path,'utf8')])assert.match(value,/^[a-f0-9]{64}$/);
  await fs.writeFile(path,'partial');
  await assert.rejects(open().restore([first]),/Review it in Skills/);
  await assert.rejects(open().record([first]),/Review it in Skills/);
  assert.equal(await fs.readFile(path,'utf8'),'partial');
  seq++;
  await open().record([edited]);
  assert.deepEqual(await open().restore([edited]),[edited]);
});

test('Classroom command topics preserve text on either side of the native insertion',async()=>{
  const {insertCommandTopic}=await import('../continuous/classroom-choices.mjs');
  const end={draft:"Topic /read ",caret:12};
  assert.equal(insertCommandTopic(end,{camusTopic:"untrusted"}),end);
  assert.equal(insertCommandTopic(end,{camusPackage:true,camusTopic:""}),end);
  const option={camusPackage:true,camusTopic:"Book\nChapter six"};
  const expected="Topic /read Book\nChapter six";
  assert.deepEqual(insertCommandTopic(end,option),{draft:expected,caret:expected.length});
  assert.deepEqual(insertCommandTopic({draft:"Topic /read with notes",caret:11},option),
    {draft:expected+" with notes",caret:expected.length});
});

test("Exclusive Classroom send claims survive restart and reject changed materials or destination",async t=>{
  const fs=await import("node:fs/promises");
  const dir=await fs.mkdtemp((await import("node:os")).tmpdir()+"/camus-submit-");
  t.after(()=>fs.rm(dir,{recursive:true,force:true}));
  const text=readFileSync(new URL("../continuous/classroom-skill-receipts.ts",import.meta.url),"utf8");
  const js=ts.transpileModule(text,{compilerOptions:{target:ts.ScriptTarget.ES2022,
    module:ts.ModuleKind.CommonJS}}).outputText;
  function reopen(){
    const api={};
    new Function("exports","require","process",js)(api,createRequire(import.meta.url),{cwd:()=>dir});
    return Object.assign(api.claimSkillSend,{locate:api.locateSkillSend});
  }
  const body={camusAttempt:crypto.randomUUID(),prompt:"private question",materialIds:["private file"]};
  const claim=()=>reopen()("owner",null,body);
  const claims=await Promise.all([claim(),claim(),claim()]);
  assert.deepEqual(claims.map(c=>c.kind).sort(),["start","uncertain","uncertain"]);
  const locate=(owner,ids)=>reopen().locate(owner,body.camusAttempt,ids.map(id=>({id})));
  assert.deepEqual(await locate("owner",["my session"]),{state:"unconfirmed"});
  await claims.find(c=>c.kind==="start").complete("my session");
  assert.deepEqual(await locate("owner",["other"]),{state:"unconfirmed"});
  assert.deepEqual(await locate("other",["my session"]),{state:"missing"});
  assert.deepEqual(await locate("owner",["other","my session"]),{state:"accepted",id:"my session"});
  const saved=await claim();
  assert.ok(saved.matches("my session") && !saved.matches("other"));
  assert.equal((await reopen()("owner","session",body)).kind,"uncertain");
  assert.equal((await reopen()("owner",null,{...body,materialIds:["other"]})).kind,"uncertain");
  assert.equal((await reopen()("owner",null,{...body,camusAttempt:"bad"})).kind,"uncertain");
  assert.equal((await reopen()("other",null,body)).kind,"start");
  const base=dir+"/data/.camus-skill-jobs/";
  for(const scope of await fs.readdir(base)){
    for(const name of await fs.readdir(base+scope)){
      for(const value of [scope,name,await fs.readFile(base+scope+"/"+name,"utf8")])assert.match(value,/^[a-f0-9]{64}$/);
    }
  }
});

test("Classroom retries preserve exact materials and pins across tab reload and acknowledgement loss",async t=>{
  const {classroomSender}=await import("../continuous/classroom-choices.mjs");
  const data=new Map(), posts=[];
  const old=Object.getOwnPropertyDescriptor(globalThis,"sessionStorage");
  Object.defineProperty(globalThis,"sessionStorage",{configurable:true,value:{
    getItem:key=>data.get(key),setItem:(key,value)=>{
      // Only a legacy opaque attempt fits this tab.
      if(key.startsWith("camus.delivery."))throw Error("quota");
      data.set(key,value);
    },removeItem:key=>data.delete(key)
  }});
  t.after(()=>{if(old)Object.defineProperty(globalThis,"sessionStorage",old);else delete globalThis.sessionStorage;});
  let scope="mine", status=0, refresh=0;
  const make=()=>classroomSender({context:async()=>({draftContext:scope}),changed:()=>refresh++,
    transport:async(url,init)=>{
      posts.push(JSON.parse(init.body));
      if(!status)throw Error("lost");
      if(status===200)return new Response("broken");
      return Response.json({id:"lesson"},{status});
    }});
  const body={text:"private",materialIds:["ref"],camusSkillChoices:[{id:"alias",versionRef:"exact"}]};
  const post=()=>make()("/messages",{body:JSON.stringify(body)});
  await assert.rejects(post(),/unconfirmed/);
  const token=posts[0].camusAttempt;
  assert.ok(token);
  for(const [key,value] of data){assert.match(key,/^camus\.send\.[0-9a-f]{64}$/);assert.equal(value,token);}
  status=409;
  assert.equal((await post()).status,409);
  assert.equal(refresh,1);
  status=200;
  await assert.rejects(post(),/unconfirmed/);
  scope="someone else";
  status=202;
  await post();
  assert.notEqual(posts.pop().camusAttempt,token);
  scope="mine";
  await post();
  assert.equal(data.size,0);
  assert.deepEqual(posts,Array(4).fill({...body,camusAttempt:token}));
  await post();
  assert.notEqual(posts.at(-1).camusAttempt,token);
  await make()("/messages",{body:'{"text":"ordinary"}'});
  assert.deepEqual(posts.at(-1),{text:"ordinary"});
});

test("A course-bound skill draft reuses its idle session until the first message succeeds",async()=>{
  const {classroomSender}=await import("../continuous/classroom-choices.mjs");
  const messages=[];
  let release;
  const send=classroomSender({context:async()=>({draftContext:null}),
    transport:async(url,init)=>{
      messages.push(JSON.parse(init.body).camusAttempt);
      if(messages.length===2)await new Promise(resolve=>release=resolve);
      return Response.json({id:"same-session"},{status:202});
    }});
  const topic="/cs-a-"+"7".repeat(20);
  const open=()=>send("/sessions",{body:JSON.stringify({prompt:topic,existingCourse:true})});
  const post=()=>send("/messages",{body:JSON.stringify({text:topic})});
  await open();
  const first=post();
  while(!release)await new Promise(resolve=>setImmediate(resolve));
  await assert.rejects(post(),/already sending/);
  await open();
  assert.equal(messages[0],messages[2]);
  release();
  await first;
  await open();
  assert.notEqual(messages[0],messages.at(-1));
});

test("Confirmed retry removes only unavailable packages and rehydrates surviving decisions after reload",async()=>{
  const {retryWithoutUnavailable}=await import("../continuous/skill-choices.mjs");
  const gone="cs-old-"+"1".repeat(20), live="cs-other-"+"2".repeat(20);
  const pins=[{id:gone,layer:"package",versionRef:"retired"},{id:live,layer:"package",versionRef:"current"},
    {id:"personal",layer:"account",versionRef:"approved"}];
  const snapshot={resourceSelection:{skills:[gone,live,"personal"],mcp:["native"]},
    attachments:[{filename:"lesson.txt",base64:"bGVzc29u"}],readingReferences:["book"],
    submissionRequest:{client_submission_id:"original",config:{_camus_skill_choices:pins}}};
  const before=structuredClone(snapshot);
  assert.equal(retryWithoutUnavailable(snapshot,[{id:live},{id:gone}]),null);
  const {names,next}=retryWithoutUnavailable(snapshot,[{id:live}]);
  assert.deepEqual(names,["old"]);
  assert.deepEqual(next.resourceSelection,{skills:[live,"personal"],mcp:["native"]});
  assert.deepEqual(next.attachments,snapshot.attachments);
  assert.deepEqual(next.readingReferences,snapshot.readingReferences);
  assert.equal(next.submissionRequest,undefined);
  assert.deepEqual(skillTurnCommand({},next.resourceSelection.skills).config._camus_skill_choices,pins.slice(1));
  assert.deepEqual(skillTurnCommand({},snapshot.resourceSelection.skills,snapshot).config._camus_skill_choices,pins);
  assert.deepEqual(snapshot,before);
});

test("Workbench settles only its submitted skill draft, preserving newer typing, picks and staged files",async()=>{
  const {classroomChoices,skillMessage}=await import("../continuous/classroom-choices.mjs");
  const path="components/workbench/WorkbenchChat.tsx";
  const original=readFileSync(new URL("../../../upstream/openmaic/"+path,import.meta.url),"utf8");
  const source=adapt.call({resourcePath:path},original);
  const a=source.indexOf("  async function send() {");
  const b=source.indexOf("\n  }\n",a);
  assert.ok(a>0 && b>a);
  const js=ts.transpileModule(source.slice(a,b+4),{compilerOptions:{target:ts.ScriptTarget.ES2022}}).outputText;
  for(const [accepted,newer,superseded] of [[false,false,false],[false,true,false],[true,true,false],
      [true,false,false],[false,true,true],[true,true,true],[true,'course',false],[true,'retyped',false]]){
    const ownerSessionId="original", draft="/example Explain this";
    const pickedSkills=classroomChoices(), latestDraft={current:{text:draft}};
    pickedSkills.remember({name:"example",id:"my-example",camusVersion:"approved"});
    const sent={materialId:"first"}, next={materialId:"second"};
    const materials={materials:[sent],removeSent(items){this.materials=this.materials.filter(m=>!items.includes(m));}};
    const staged={ownerSessionId,refs:[]};
    const refs={getState:()=>staged};
    const courses={getState:()=>({...staged})};
    let resume,cleared=false;
    const noop=()=>{};
    const params={camusDraft:{blocked:false},draft,inlineMentions:{mentions:[],reset:()=>{cleared=true;}},
      expandMentions:v=>v,stripMentions:v=>v,materials,busy:false,canSend:true,awaitingMaterial:false,
      openMenu:null,sessionId:"current",composerOwnerId:ownerSessionId,useElementRefsStore:refs,
      useCourseRefsStore:courses,skillMessage,pickedSkills,latestDraft,
      replaceDraft:value=>{latestDraft.current={text:value};},setSlashDismissed:noop,setMentionDismissed:noop,
      setMentionOpen:noop,setOpeningMessage:noop,settleSentCourseRefs:noop,settleSentElementRefs:noop,
      submit:(text,attached)=>new Promise(resolve=>{
        assert.equal(text,draft);
        assert.deepEqual(attached,[sent]);
        resume=()=>resolve({accepted,superseded});
      })};
    const pending=new Function(...Object.keys(params),js+";return send();")(...Object.values(params));
    assert.equal(latestDraft.current.text,draft);
    if(newer==="course")staged.refs=[{stageId:"later"}];
    else if(newer)latestDraft.current={text:newer==="retyped"?draft:"Another question"};
    materials.materials=[sent,next];
    resume();
    await pending;
    const settled=accepted && !superseded;
    assert.equal(latestDraft.current.text,newer===true?"Another question":settled && !newer?"":draft);
    assert.deepEqual(materials.materials,settled?[next]:[sent,next]);
    assert.equal(cleared,settled && !newer);
    if(!newer && !accepted)assert.equal(pickedSkills.forMessage(latestDraft.current.text).camusSkillChoices[0].versionRef,"approved");
  }
});

test("Reload keeps full Chat attachments in the original tab when only text fits across tabs",()=>{
  const text=readFileSync(new URL("lib/failed-submissions.ts",native),"utf8");
  const js=ts.transpileModule(text,{compilerOptions:{target:ts.ScriptTarget.ES2022,
    module:ts.ModuleKind.CommonJS}}).outputText;
  const local=new Map(),session=new Map();
  function open(owner,tab){
    const areas={local,session:tab};
    const browserStorage={
      listRaw:(scope,prefix)=>[...areas[scope]].filter(([k])=>k.startsWith(prefix)),
      readRaw:(scope,key)=>areas[scope].get(key)??null,
      removeRaw:(scope,key)=>areas[scope].delete(key),
      writeRaw(scope,key,value){
        if(scope==="local" && value.length>1024)return false;
        areas[scope].set(key,value);
        return true;
      }
    };
    const api={};
    new Function("exports","require",js)(api,()=>({browserStorage,recoveryPrincipal:()=>owner}));
    return api;
  }
  const id="cs-a-"+"7".repeat(20), pin={id,layer:"package",versionRef:"sha256:"+"7".repeat(64)};
  const attachments=[{filename:"example.txt",type:"file",base64:"Ym9vaw==".padStart(4096,"Y")}];
  const wire={client_submission_id:"a",config:{_camus_skill_choices:[pin]},attachments,skills:[id]};
  const snapshot={resourceSelection:{skills:[id],mcp:[]},attachments,submissionRequest:wire};
  const first=open("one",session);
  assert.equal(first.storeFailedSubmission("draft",{content:"Question",requestSnapshot:snapshot,submissionId:"a"}),"a");
  const recovered=open("one",session).readFailedSubmission("draft");
  assert.deepEqual(recovered.requestSnapshot,snapshot);
  assert.deepEqual(skillTurnCommand({},[id],recovered.requestSnapshot).config,wire.config);
  const remote=open("one",new Map()).readFailedSubmission("draft");
  assert.ok(remote.retryRequiresReview);
  assert.equal(remote.requestSnapshot.attachments,undefined);
  assert.equal(open("another",session).readFailedSubmission("draft"),null);
  assert.equal(first.storeFailedSubmission("draft",{content:"",requestSnapshot:snapshot,submissionId:"b"}),"b");
  assert.equal(open("one",new Map()).readFailedSubmissions("draft").length,1);
  assert.deepEqual(open("one",session).readFailedSubmissions("draft").map(x=>x.requestSnapshot.attachments),[attachments,attachments]);
});

test("Reopened Chat checks the live workspace, replacement and the latest owner record before retry",async()=>{
  const {belongsToWorkspace,currentSubmission}=await import("../continuous/skill-choices.mjs");
  const original={workspace_id:"one",client_submission_id:"a",attachments:[{base64:"Ym9vaw=="}]};
  const snapshot={workspaceId:"one",submissionRequest:original};
  const record={submissionId:"a",content:"Question",requestSnapshot:snapshot};
  const row={...record,failedSubmissionId:"a"};
  assert(currentSubmission(row,[structuredClone(record)],"one"));
  assert(!currentSubmission(row,[record],"two"));
  assert(!belongsToWorkspace({...snapshot,workspaceId:"two"},"two"));
  assert(!belongsToWorkspace({submissionRequest:{workspace_id:null}},"one"));
  assert(!currentSubmission(row,[],"one"));
  assert(!currentSubmission(row,[{...record,content:"Another question"}],"one"));
  assert(!currentSubmission(row,[{...record,retryRequiresReview:true}],"one"));
  assert(!currentSubmission(row,[{...record,requestSnapshot:{...snapshot,
    replacementRequest:{...original,client_submission_id:"b"}}}],"one"));
  assert(currentSubmission({...row,failedSubmissionNotSaved:true},[],"one"));
});

test("Chat checks only local attachment references and preserves bytes on expiry or interruption",async()=>{
  const {checkChatFiles}=await import("../continuous/skill-choices.mjs");
  const path="/files/attachments/session/id/lesson%20one.pdf";
  const urls=[];
  const validate=(file,status=206)=>{
    const attachments=[file];
    return checkChatFiles({attachments,submissionRequest:{attachments}},async(url,init)=>{
      urls.push(url);
      assert.equal(init.headers.Range,"bytes=0-0");
      assert.equal(init.redirect,"error");
      if(!status)throw Error("offline");
      return new Response("a",{status});
    });
  };
  assert.equal(await validate({url:path,base64:"Ym9vaw=="}),"ready");
  assert.equal(await validate({url:"https://example.invalid/private"}),"ready");
  assert.equal(await validate({url:"blob:expired"}),"missing");
  assert.equal(await validate({url:path+"/../other"}),"review");
  assert.equal(await validate({url:path.replace("lesson%20one.pdf","%2E%2E")}),"review");
  assert.equal(urls.length,0);
  assert.equal(await validate({url:path}),"ready");
  for(const status of [403,404,410])assert.equal(await validate({url:path},status),"missing");
  for(const status of [0,503])assert.equal(await validate({url:path},status),"offline");
  assert.deepEqual(urls,Array(6).fill(path));
});

test("Classroom keeps recovery scoped to owner, workspace and destination with no cross-tab file or text copy",async t=>{
  const {classroomSender,deliveryQueue}=await import("../continuous/classroom-choices.mjs");
  const store=()=>Object.create({getItem(k){return this[k]??null;},removeItem(k){delete this[k];},setItem(k,v){this[k]=v;}});
  for(const key of ["sessionStorage","localStorage"]){
    const original=Object.getOwnPropertyDescriptor(globalThis,key);
    Object.defineProperty(globalThis,key,{configurable:true,writable:true,value:store()});
    t.after(()=>original ? Object.defineProperty(globalThis,key,original) : delete globalThis[key]);
  }
  const context=async()=>({draftContext:"mine"});
  const url="/api/agent/sessions";
  const body={prompt:"/alias private",materialIds:["original"],camusSkillChoices:[{id:"name",versionRef:"v1"}]};
  const init={body:JSON.stringify(body)};
  const posts=[];
  const transport=async(path,args)=>{
    posts.push(JSON.parse(args.body));
    if(posts.length===1)throw Error("lost");
    return Response.json({id:"lesson",stageId:"stage"},{status:202});
  };
  const submit=()=>classroomSender({context,transport})(url,init,"first");
  await assert.rejects(submit(),/unconfirmed/);
  const queue=await deliveryQueue("mine","first",url);
  const pending=queue.newest();
  assert.equal(pending.attempt,posts[0].camusAttempt);
  assert.deepEqual(await queue.draft(pending),body);
  for(const args of [["other","first",url],["mine","second",url],["mine","",url],["mine","first",url+"/session/messages"]]){
    assert(!(await deliveryQueue(...args)).newest());
  }
  assert.equal(await deliveryQueue(null,"first",url),null);
  for(const [key,value] of Object.entries(localStorage)){
    assert.match(key,/^camus\.delivery\.camus\.send\.[0-9a-f]{64}\.camus\.send\.[0-9a-f]{64}$/);
    assert.match(value,/^[0-9a-f-]{36}\/\d+$/);
  }
  const original=sessionStorage;
  globalThis.sessionStorage=store();
  const next=await deliveryQueue("mine","first",url);
  assert.deepEqual(next.newest(),pending);
  assert.equal(await next.draft(pending),null);
  const also=classroomSender({context,transport:async()=>{throw Error("offline");}});
  await assert.rejects(also(url,{body:JSON.stringify({...body,prompt:"/alias newer"})},"first"));
  const later=next.newest();
  assert.notEqual(later.key,pending.key);
  const secondary=sessionStorage;
  globalThis.sessionStorage=original;
  assert.deepEqual(queue.newest(),pending);
  assert.equal(await queue.draft(later),null);
  globalThis.sessionStorage=secondary;
  next.done(later.key,later.attempt);
  assert.deepEqual(next.newest(),pending);
  assert.equal((await submit()).status,202);
  assert.deepEqual(posts[0],posts[1]);
  globalThis.sessionStorage=original;
  assert.equal(Object.keys(localStorage).length,0);
  assert.equal(queue.newest().attempt,pending.attempt);
  assert.deepEqual(await queue.draft(pending),body);
  await submit();
  assert.deepEqual(posts[0],posts[2]);
  assert(!queue.newest());
  assert.equal(Object.keys(original).length,0);
  queue.save(pending.key,pending.attempt,init.body+" ");
  assert.equal(await queue.draft(pending),null);
  for(const area of [sessionStorage,localStorage])area.setItem(queue.prefix+pending.key,pending.attempt+"/1");
  assert(!queue.newest());
  assert.equal(Object.keys(original).length,0);
  assert.equal(Object.keys(localStorage).length,0);
});

test("Classroom keeps uncertain attempts separate across workspaces and handles blocked storage",async t=>{
  const {classroomSender,deliveryQueue}=await import("../continuous/classroom-choices.mjs");
  const url="/api/agent/sessions/chat/messages";
  const init={body:JSON.stringify({text:"/skill private",camusSkillChoices:[{id:"s",versionRef:"v"}]})};
  const items=Object.create({getItem(k){return this[k]??null;},removeItem(k){delete this[k];},setItem(k,v){this[k]=v;}});
  const denied=()=>{throw Error("blocked");};
  for(const key of ["sessionStorage","localStorage"]){
    const original=Object.getOwnPropertyDescriptor(globalThis,key);
    Object.defineProperty(globalThis,key,{configurable:true,get:key==="sessionStorage"?denied:()=>items});
    t.after(()=>original ? Object.defineProperty(globalThis,key,original) : delete globalThis[key]);
  }
  let owner="one";
  const context=async()=>({draftContext:owner});
  const ids=[];
  const send=classroomSender({context,changed:()=>{},transport:async(_,init)=>{
    ids.push(JSON.parse(init.body).camusAttempt);
    return Response.json({errorCode:"CAMUS_UNCONFIRMED"},{status:409});
  }});
  const submit=async workspace=>assert.equal((await send(url,init,workspace)).status,409);
  await submit("");
  await submit("other");
  owner="two";
  await submit("");
  owner="one";
  await submit("");
  assert.equal(new Set(ids).size,3);
  assert.equal(ids[0],ids[3]);
  const queue=await deliveryQueue(owner,"",url);
  const row=queue.newest();
  assert.equal(row.attempt,ids[0]);
  assert.equal(await queue.draft(row),null);
  assert.equal(Object.keys(items).length,3);
  Object.defineProperty(globalThis,"localStorage",{configurable:true,get:denied});
  await submit("memory only");
  await submit("memory only");
  assert.equal(ids[4],ids[5]);
  assert.notEqual(ids[4],ids[0]);
  assert(!queue.newest());
});

test("An unavailable Classroom attachment needs a separate choice and a connection error never omits a file",async()=>{
  const {recoverMaterials}=await import("../continuous/classroom-choices.mjs");
  const read=async url=>{
    const id=url.split("/").pop();
    if(id==="kept")return Response.json({material:{materialId:id,originalName:"lesson",bytes:3,mime:"text/plain"}});
    return new Response(null,{status:Number(id)});
  };
  const ids=["404","kept","410"];
  await assert.rejects(recoverMaterials(ids,read),{code:"missing-file"});
  assert.deepEqual(await recoverMaterials(ids,read,true),[{materialId:"kept",name:"lesson",bytes:3,mimeType:"text/plain"}]);
  for(const id of ["503","403","../kept"])await assert.rejects(recoverMaterials([id],read,true));
  assert.deepEqual(ids,["404","kept","410"]);
});

test("After a lost final receipt, only the matching committed session or native message resolves a send",async t=>{
  const fs=await import("node:fs/promises");
  const dir=await fs.mkdtemp((await import("node:os")).tmpdir()+"/camus-delivery-");
  t.after(()=>fs.rm(dir,{recursive:true,force:true}));
  const text=readFileSync(new URL("../continuous/classroom-skill-receipts.ts",import.meta.url),"utf8");
  const js=ts.transpileModule(text,{compilerOptions:{target:ts.ScriptTarget.ES2022,
    module:ts.ModuleKind.CommonJS}}).outputText;
  const host={};
  function restart(){
    const api={};
    new Function("exports","require","process","globalThis",js)(api,createRequire(import.meta.url),{cwd:()=>dir},host);
    return api;
  }
  const session={id:"owned",ownerId:"one"};
  const events=[];
  const store={listSessionsByOwner:async()=>[session],readEventsAfter:async(id,after,n)=>{
    assert.equal(id,"owned");return events.slice(after,after+n);
  }};
  const body={prompt:"Private request",materialIds:["one"],camusAttempt:crypto.randomUUID()};
  // Crash after reservation, before opening a native transaction. Even
  // an already running first request can race the explicit retry.
  for(const destination of [null,session.id]){
    const guarded={...body,camusAttempt:crypto.randomUUID()};
    const claim=(input=guarded)=>restart().claimSkillSend("one",destination,input,store,true);
    const lookup=()=>restart().locateSkillSend("one",guarded.camusAttempt,[session],store);
    const initial=await claim();
    assert.equal((await lookup()).state,"retryable");
    assert.equal((await claim({...guarded,materialIds:["other"]})).kind,"uncertain");
    assert.equal((await restart().locateSkillSend("two",guarded.camusAttempt,[session],store)).state,"missing");
    assert.equal((await restart().claimSkillSend("one",destination,guarded,store)).kind,"uncertain");
    const rivals=[initial,await claim(),await claim()];
    let writes=0;
    const racing=await Promise.allSettled(rivals.map(async request=>{
      assert.equal(request.kind,"start");
      await request.run(async()=>{
        writes++;
        await restart().recordSkillCommit(session,destination?"other-native-id":undefined);
      });
      return request;
    }));
    assert.equal(writes,1);
    assert.equal(racing.filter(r=>r.status==="fulfilled").length,1);
    assert.equal((await lookup()).state,"unconfirmed");
    assert.equal((await claim()).kind,"uncertain");
    const winner=racing.find(r=>r.status==="fulfilled").value;
    if(!destination)await winner.run(()=>restart().recordSkillCommit(session,"other-native-id"));
    assert.equal((await lookup()).state,"unconfirmed");
    await winner.complete(session.id);
    assert.deepEqual(await lookup(),{state:"accepted",id:"owned"});
    assert.equal((await claim()).kind,"accepted");
  }
  const attempt=await restart().claimSkillSend("one",null,body);
  const check=()=>restart().locateSkillSend("one",body.camusAttempt,[session],store);
  // Creating an idle session is insufficient when the opening message has files.
  await attempt.run(()=>restart().recordSkillCommit(session));
  assert.equal((await check()).state,"unconfirmed");
  await attempt.run(()=>restart().recordSkillCommit(session,"native-message-id"));
  assert.equal((await check()).state,"unconfirmed");
  for(let id=1;id<=64;id++)events.push({id,type:"user_message",data:{clientRequestId:"other",text:body.prompt}});
  assert.equal((await check()).state,"unconfirmed");
  events.push({id:65,type:"user_message",data:{clientRequestId:"native-message-id"}});
  assert.deepEqual(await check(),{state:"accepted",id:"owned"});
  const found=await restart().claimSkillSend("one",null,body,store);
  assert(found.matches("owned") && !found.matches("foreign"));
  assert.equal((await restart().claimSkillSend("one",null,{...body,prompt:"edit"},store)).kind,"uncertain");
  assert.equal((await restart().locateSkillSend("one",body.camusAttempt,[],store)).state,"unconfirmed");
  const idle={existingCourse:true,stageId:"course",camusAttempt:crypto.randomUUID()};
  const open=await restart().claimSkillSend("one",null,idle);
  await open.run(()=>restart().recordSkillCommit(session));
  assert.equal((await restart().locateSkillSend("one",idle.camusAttempt,[],store)).state,"unconfirmed");
  assert.deepEqual(await restart().locateSkillSend("one",idle.camusAttempt,[session],store),{state:"accepted",id:"owned"});
});

test("Classroom rotates live HTTP streams through native reconnect and cancels queued reads",async t=>{
  const module=await import("../continuous/classroom-streams.mjs");
  const source=readFileSync(new URL("../../../upstream/openmaic/lib/utils/fetch-event-source.ts",import.meta.url),"utf8");
  const patched=adapt.call({resourcePath:"fetch-event-source.ts"},source);
  const api={}, timers=[], intervals=new Set(), calls=[], waiters=new Map();
  const locks={
    query:async()=>({pending:[...waiters].flatMap(([name,row])=>row.queue.map(()=>({name})))}),
    async request(name,{signal},start){
      signal.throwIfAborted();
      const slot=waiters.get(name)??{busy:false,queue:[]};
      waiters.set(name,slot);
      if(slot.busy)await new Promise((resolve,reject)=>{
        slot.queue.push(resolve);
        signal.addEventListener("abort",()=>{
          slot.queue=slot.queue.filter(x=>x!==resolve);
          reject(signal.reason);
        },{once:true});
      });
      slot.busy=true;
      try{await start();}finally{
        const next=slot.queue.shift();
        if(next)next();else slot.busy=false;
      }
    },
  };
  const loader=ts.transpileModule(patched,{compilerOptions:{target:ts.ScriptTarget.ES2022,
    module:ts.ModuleKind.CommonJS}}).outputText;
  const mockFetch=async(url,{signal,headers})=>{
    calls.push({url,signal,headers});
    return new Response(new ReadableStream({start(stream){
      stream.enqueue(new TextEncoder().encode("id: 42\ndata: event\n\n"));
      signal.addEventListener("abort",()=>stream.close(),{once:true});
    }}),{headers:{"Content-Type":"text/event-stream"}});
  };
  // Only the clock, locks and loopback transport are simulated. Exercise
  // the original parser, Last-Event-ID and close logic on every read.
  const events=new EventTarget();
  for(const name of ["addEventListener","removeEventListener"]){
    const original=Object.getOwnPropertyDescriptor(globalThis,name);
    Object.defineProperty(globalThis,name,{value:events[name].bind(events),configurable:true});
    t.after(()=>original ? Object.defineProperty(globalThis,name,original) : delete globalThis[name]);
  }
  const real=globalThis.setInterval,clear=globalThis.clearInterval;
  globalThis.setInterval=fn=>{intervals.add(fn);return fn;};
  globalThis.clearInterval=fn=>intervals.delete(fn);
  t.after(()=>{globalThis.setInterval=real;globalThis.clearInterval=clear;});
  new Function("exports","require","fetch","location","setTimeout",loader)(
    api,()=>({withClassroomStream:(...args)=>module.withClassroomStream(...args,locks)}),
    mockFetch,new URL("http://localhost/"),fn=>{timers.push(fn);return timers.length;});
  const tick=()=>new Promise(resolve=>setImmediate(resolve));
  const sources=Array.from({length:6},(_,i)=>new api.FetchEventSource("/"+i));
  t.after(()=>sources.forEach(source=>source.close()));
  await tick();
  assert.equal(calls.length,4);
  sources[5].close();
  await [...intervals][0]();
  await tick();
  assert.equal(calls.length,5);
  assert.equal(calls.filter(x=>!x.signal.aborted).length,4);
  assert(calls[4].url.endsWith("/4"));
  sources[4].close();
  await tick();
  timers.shift()();
  await tick();
  assert.equal(calls[5].headers["last-event-id"],"42");
  events.dispatchEvent(new Event("beforeunload"));
  await tick();
  assert(calls.every(x=>x.signal.aborted));
  assert.equal(intervals.size,0);
  assert.equal(timers.length,4);
  // A cancelled navigation remains on the original page.
  for(const restart of timers.splice(0))restart();
  await tick();
  assert.equal(calls.length,10);
  assert(calls.slice(6).every(x=>x.headers["last-event-id"]==="42"));
  for(const s of sources)s.close();
  await tick();
  assert.equal(intervals.size,0);
  assert(calls.every(x=>x.signal.aborted));
  assert.deepEqual((await locks.query()).pending,[]);
  for(const denied of [{},{query:()=>{},request:async()=>{throw Error();}}]){
    let count=0;
    await module.withClassroomStream(new AbortController().signal,async()=>count++,()=>assert.fail(),denied);
    assert.equal(count,1);
  }
});

test("Native course handoff resumes after idle creation and after the message reply is lost",async t=>{
  const choices=await import("../continuous/classroom-choices.mjs");
  const path="lib/workbench/first-message-session.ts";
  const load=path=>adapt.call({resourcePath:path},readFileSync(new URL("../../../upstream/openmaic/"+path,import.meta.url),"utf8"));
  const compile=source=>ts.transpileModule(source,{compilerOptions:{target:ts.ScriptTarget.ES2022,
    module:ts.ModuleKind.CommonJS}}).outputText;
  const store=()=>Object.create({getItem(k){return this[k]??null;},removeItem(k){delete this[k];},setItem(k,v){this[k]=v;}});
  for(const key of ["sessionStorage","localStorage"]){
    const original=Object.getOwnPropertyDescriptor(globalThis,key);
    Object.defineProperty(globalThis,key,{configurable:true,writable:true,value:store()});
    t.after(()=>original ? Object.defineProperty(globalThis,key,original) : delete globalThis[key]);
  }
  const context=async()=>({draftContext:"mine"});
  const input={text:"@Lesson /personal review",stageId:"abc",materials:[{materialId:"file",name:"lesson.txt"}],
    elementRefs:[{stageId:"abc",sceneId:"s",elementId:"i",elementType:"text",kind:"slide-element",label:"Text"}],
    courseRefs:[{stageId:"abc",title:"Lesson",kind:"course"}],camusSkillChoices:[{id:"usk_one",versionRef:"exact"}]};
  const openings=[],posts=[];
  const transport=async(path,init)=>{
    assert(!Object.hasOwn(init,"recovery"));
    const data=JSON.parse(init.body);
    assert.deepEqual(data.camusSkillChoices,input.camusSkillChoices);
    if(path==="/api/agent/sessions"){
      openings.push(data);
      assert(data.existingCourse && data.stageId==="abc");
      if(openings.length===1)throw Error("lost idle response");
      return Response.json({id:"durable",stageId:"abc"},{status:202});
    }
    assert.equal(path,"/api/agent/sessions/durable/messages");
    posts.push(data);
    assert.deepEqual(data.elementRefs,input.elementRefs);
    assert.deepEqual(data.courseRefs,input.courseRefs);
    assert.deepEqual(data.materialIds,["file"]);
    if(posts.length===1)throw Error("lost post response");
    return Response.json({id:"durable",elementRefsAccepted:true,courseRefsAccepted:true},{status:202});
  };
  function reload(){
    const session=load("lib/workbench/session-store.ts");
    const segment=name=>{
      const i=session.indexOf("export async function "+name+"(");
      assert(i>0);
      return session.slice(i,session.indexOf("\n}\n",i)+2)+"\n";
    };
    const prepare=session.slice(session.indexOf("const sendClassroomSkill="),session.indexOf("\n};",session.indexOf("const sendClassroomSkill="))+3);
    const api={};
    const scope=()=>"";
    new Function("exports","sendScoped","activeWorkspaceId","interfaceLocale",
      compile(prepare+"\n"+segment("createWorkbenchSession")+segment("postWorkbenchMessage")))(
      api,choices.classroomSender({context,transport}),scope,()=>({}));
    const entry={};
    new Function("exports","require",compile(load(path)))(entry,name=>{
      if(name==="./session-store")return api;
      if(name.endsWith("workspace-scope"))return {activeWorkspaceId:scope};
      if(name.endsWith("classroom-choices.mjs"))return {...choices,beginCourseMessage:(input,w)=>choices.beginCourseMessage(input,w,context)};
      if(name==="./existing-course")return {};
      throw Error(name);
    });
    return entry.startConversationWithFirstMessage(input);
  }
  await assert.rejects(reload(),/unconfirmed/);
  const queue=await choices.deliveryQueue("mine","",choices.courseDestination(input.stageId));
  const pending=queue.newest();
  assert.deepEqual((await queue.draft(pending)).elementRefs,input.elementRefs);
  await assert.rejects(reload(),/unconfirmed/);
  assert.equal(queue.newest().attempt,pending.attempt);
  assert.deepEqual(await reload(),{sessionId:"durable",courseRefsAccepted:true,elementRefsAccepted:true});
  assert.deepEqual(openings,[openings[0],openings[0],openings[0]]);
  assert.deepEqual(posts,[posts[0],posts[0]]);
  assert.equal(posts[0].camusAttempt,pending.attempt);
  assert.notEqual(openings[0].camusAttempt,pending.attempt);
  assert(!queue.newest());
});

test("Recovery waits for all courses and refuses a late withdrawal without changing the saved request",async()=>{
  const {recoverReferences}=await import("../continuous/classroom-choices.mjs");
  const draft={text:"Compare @First and @Second",courseRefs:[
    {stageId:"first",title:"First",kind:"course"},{stageId:"second",title:"Second",kind:"course"}
  ]};
  const original=structuredClone(draft);
  for(const problem of ["partial","duplicate","withdrawn","unstable","ok"]){
    let reads=0;
    const recover=recoverReferences(draft,()=>"",async path=>{
      const [, , ,id,view]=path.split("/");
      const scene={id:"one",order:0.5,rev:4};
      if(view==="manifest"){
        if(id==="second" && ++reads===2 && problem==="withdrawn")return new Response(null,{status:403});
        const rev=id==="second" && reads===2 && problem==="unstable" ? 6 : 5;
        return Response.json({rev,scenes:id==="second" && problem==="duplicate"?[scene,scene]:[scene]});
      }
      const stage={id,name:draft.courseRefs.find(c=>c.stageId===id).title};
      return Response.json({stage,scenes:id==="second" && problem==="partial"?[]:[{...scene,content:{type:"slide"}}]});
    });
    if(problem==="ok")assert.deepEqual((await recover).mentions.map(m=>m.id),["first","second"]);
    else await assert.rejects(recover,{code:problem==="withdrawn"?"reference":"pending"});
    assert.deepEqual(draft,original);
  }
});

test("An interrupted course restores its pins and current slide, never an edited target or interactive selector",async t=>{
  const {recoverReferences,deliveryQueue,courseDestination,beginCourseMessage,classroomSender}=await import("../continuous/classroom-choices.mjs");
  const store=()=>Object.create({getItem(k){return this[k]??null;},removeItem(k){delete this[k];},setItem(k,v){
    if(v.length>2500)throw Error("quota");
    this[k]=v;
  }});
  for(const key of ["sessionStorage","localStorage"]){
    const original=Object.getOwnPropertyDescriptor(globalThis,key);
    Object.defineProperty(globalThis,key,{configurable:true,writable:true,value:store()});
    t.after(()=>original ? Object.defineProperty(globalThis,key,original) : delete globalThis[key]);
  }
  sessionStorage.setItem("other","keep");
  // No room left in shared storage. The compressed copy lives in this tab.
  Object.defineProperty(localStorage,"setItem",{value(){throw Error("full");}});
  const context=async()=>({draftContext:"mine"});
  const course={kind:"course",stageId:"abc",title:"Lesson"};
  const element={kind:"slide-element",stageId:"abc",sceneId:"a",elementId:"i",elementType:"text",snapshotText:"Old",label:"Text"};
  const input={stageId:"abc",text:"@Lesson /skill "+"例📚".repeat(33000),materials:[{materialId:"file"}],
    courseRefs:[course],elementRefs:[element],camusSkillChoices:[{id:"s",versionRef:"v1"}]};
  let rev=9;
  const manifest=()=>Response.json({rev,scenes:[{id:"a",order:1,rev:4}]});
  const interrupted=await beginCourseMessage(input,"general",context,manifest);
  assert(interrupted.saved);
  assert(Object.values(sessionStorage).some(x=>x.startsWith("gzip:")));
  assert(!JSON.stringify(localStorage).includes("Lesson"));
  const reopen=await deliveryQueue("mine","general",courseDestination(input.stageId));
  const draft=await reopen.draft(reopen.newest());
  assert.equal(draft.text,input.text);
  assert.deepEqual(draft.materialIds,["file"]);
  assert.deepEqual(draft.camusSkillChoices,input.camusSkillChoices);
  assert(!(await deliveryQueue("mine","general",courseDestination("other"))).newest());
  let content="Old",partial=false,changeDuringRead=false,order=1;
  const get=async path=>{
    if(path==="/api/stages/abc/manifest")return manifest();
    assert.equal(path,"/api/stages/abc");
    if(changeDuringRead)rev++;
    return Response.json({stage:{id:"abc",name:"Lesson"},outline:{generationComplete:!partial},
      scenes:[{id:"a",order,content:{type:"slide",
      canvas:{elements:[{id:"i",type:"text",content}]}}}]});
  };
  const pin=reopen.revision(reopen.newest());
  assert.match(pin,/^camus\.send\.[0-9a-f]{64}$/);
  const recover=(d=draft)=>recoverReferences(d,e=>e.content,get,pin);
  partial=true;
  await assert.rejects(recover(),{code:"pending"});
  partial=false;
  order=2;
  await assert.rejects(recover(),{code:"pending"});
  order=1;
  changeDuringRead=true;
  await assert.rejects(recover(),{code:"pending"});
  changeDuringRead=false;
  // Same title and slide text after a second device saved other edits.
  await assert.rejects(recover(),{code:"reference"});
  assert.deepEqual(await reopen.draft(reopen.newest()),draft);
  assert.equal(reopen.revision(reopen.newest()),pin);
  rev=9;
  assert.deepEqual(await recover(),{courses:[course],elements:[element],mentions:[{kind:"course",id:"abc",name:"Lesson",label:"@Lesson"}]});
  content="Edited";
  await assert.rejects(recover(),{code:"reference"});
  await assert.rejects(recover({...draft,elementRefs:[{...element,kind:"interactive-element"}]}),{code:"reference"});
  await assert.rejects(recover({...draft,courseRefs:[{...course,title:"Renamed"}]}),{code:"reference"});
  await assert.rejects(recoverReferences(draft,()=>"",async()=>new Response(null,{status:404})),{code:"reference"});
  const restored=await beginCourseMessage(input,"general",context);
  assert.equal(restored.attempt,interrupted.attempt);
  const posts=[];
  const send=classroomSender({context,transport:async(_,init)=>{
    posts.push(JSON.parse(init.body));
    return Response.json({id:"lesson"},{status:202});
  }});
  const submit=workspace=>send("/api/agent/sessions/lesson/messages",{body:JSON.stringify(draft)},workspace,restored);
  await assert.rejects(submit("other"),/changed/);
  assert.equal(posts.length,0);
  await submit("general");
  assert.equal(posts[0].camusAttempt,interrupted.attempt);
  assert(!reopen.newest());
  assert.deepEqual(Object.keys(sessionStorage),["other"]);
});

test('Classroom keeps choices inside one draft, prunes removed handles and preserves explicitly renewed versions',async()=>{
  const {classroomChoices}=await import('../continuous/classroom-choices.mjs');
  const first=classroomChoices(),second=classroomChoices();
  const skill={name:"my-one",id:"usk_1",camusVersion:"v1"};
  first.remember(skill);
  first.remember({name:"my-two",id:"usk_2",camusVersion:"v2"});
  second.remember({...skill,camusVersion:"new"});
  const text="/my-one and /my-two /my-one";
  assert.deepEqual(first.forMessage(text).camusSkillChoices,[{id:"usk_1",versionRef:"v1"},{id:"usk_2",versionRef:"v2"}]);
  assert.deepEqual(second.forMessage(text).camusSkillChoices,[{id:"usk_1",versionRef:"new"}]);
  first.prune("intro /my-one");
  assert.deepEqual(first.forMessage("/my-two"),{});
  assert.deepEqual(first.forMessage("/my-one-more"),{});
  first.prune("");
  assert.deepEqual(first.forMessage(text),{});
  first.remember({name:"pdf",source:"builtin"});
  assert.deepEqual(first.forMessage("/pdf"),{});
});

test('Both Classroom composers and first and subsequent requests carry only their own decisions',()=>{
  for(const [path,point] of [
    ["components/workbench/ProLaunchPanel.tsx","pickedSkills.forMessage(text)"],
    ["components/workbench/WorkbenchChat.tsx","refs, courses, pickedSkills.forMessage(text)"],
    ["lib/workbench/first-message-session.ts","camusSkillChoices: input.camusSkillChoices"],
    ["lib/workbench/session-store.ts","camusSkillChoices: picked.camusSkillChoices"]]){
    const src=readFileSync(new URL('../../../upstream/openmaic/'+path,import.meta.url),'utf8');
    const changed=adapt.call({resourcePath:path},src);
    assert.ok(changed.includes(point));
    const result=ts.transpileModule(changed,{fileName:path,reportDiagnostics:true,
      compilerOptions:{target:ts.ScriptTarget.ES2022,jsx:ts.JsxEmit.ReactJSX}});
    assert.deepEqual(result.diagnostics,[]);
  }
});

test('Classroom chips use current package titles without caching them or renaming native skills',()=>{
  const resourcePath='lib/workbench/use-skill-chip-names.ts';
  const original=readFileSync(new URL('../../../upstream/openmaic/'+resourcePath,import.meta.url),'utf8');
  const js=ts.transpileModule(adapt.call({resourcePath},original),{compilerOptions:{
    target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.CommonJS}}).outputText;
  const native=[{name:"practice",title:"Practice"}];
  const current=[{id:"practice",title:"Shadow"},{id:"cs-selected",title:"Guided study"}];
  const api={},saved=[];
  const modules={
    react:{useMemo:fn=>fn(),useEffect:fn=>fn()},
    "@/lib/i18n/workbench":{},
    "@camus/continuous/skill-selection.jsx":{useClassroomGuidance:()=>current},
    "./agent-skills":{useAgentSkills:()=>({skills:native}),skillTitle:row=>row.title},
    "./remembered-skills":{rememberSkills:rows=>saved.push(...rows)}
  };
  new Function("exports","require",js)(api,name=>modules[name]);
  assert.deepEqual([...api.useSkillChipNames()],[[native[0].name,"Practice"],["cs-selected","Guided study"]]);
  assert.deepEqual(saved,native);
  current.length=0;
  assert.equal(api.useSkillChipNames().has("cs-selected"),false);
});

test('Classroom pointer and keyboard selection share review and preserve the original callback',()=>{
  const resourcePath='components/workbench/compose-extras.tsx';
  const original=readFileSync(new URL('../../../upstream/openmaic/'+resourcePath,import.meta.url),'utf8');
  const changed=adapt.call({resourcePath},original);
  for(const marker of ['useSkillSelection("classroom", filter, chooseNativeSkill)', 'onPick(skill)',
    'onPick(matches[highlightedIndex] ?? matches[0]);', 'workbench-skill-menu','onDismiss','{notice}']){
    assert.ok(changed.includes(marker),marker);
  }
  const result=ts.transpileModule(changed,{fileName:resourcePath,reportDiagnostics:true,
    compilerOptions:{target:ts.ScriptTarget.ES2022,jsx:ts.JsxEmit.ReactJSX}});
  assert.deepEqual(result.diagnostics.map(item=>ts.flattenDiagnosticMessageText(item.messageText,' ')),[]);
  assert.throws(()=>adapt.call({resourcePath},original+original),/Review changed/);
});
import {addSkillSelection, retainSkillChoices, skillTurnCommand, packageHandles,
  packageLabel, unavailablePackages, removePackageHandles} from '../continuous/skill-choices.mjs';

test("A new activation never replaces a retired pick, including rollback with the same title",()=>{
  const retired="cs-example-"+"b".repeat(20);
  const current="cs-example-"+"a".repeat(20);
  const rows=[{id:current,title:"Example"}];
  assert.equal(packageLabel(retired),"example");
  assert.deepEqual(unavailablePackages([current,retired,"practice",retired],rows),[retired]);
  for(const key of ["name","id"])assert.deepEqual(unavailablePackages([retired],rows,[{[key]:retired}]),[]);
  const before=addSkillSelection([], {id:retired,source:"package"},{versionRef:"previous"});
  const both=addSkillSelection(before,{id:current,source:"package"},{versionRef:"today"});
  const clean=retainSkillChoices(both,both.filter(id=>!unavailablePackages(both,rows).includes(id)));
  assert.equal(skillTurnCommand({},clean).config._camus_skill_choices[0].versionRef,"today");
  assert.equal(skillTurnCommand({},before).config._camus_skill_choices[0].versionRef,"previous");
});

test("Classroom detaches only complete withdrawn handles and keeps all other text",()=>{
  const old="cs-lesson-"+"0".repeat(20), live="cs-lesson-"+"1".repeat(20);
  const rest="@Unit1  /"+old+".\n\t/"+live+" /my-notes a/"+old+" /"+old+"-x";
  const draft="/"+old+"  "+rest+"\n/"+old;
  assert.deepEqual(packageHandles(draft),[old,live,old]);
  assert.equal(removePackageHandles(draft,[old,"my-notes"]),"  "+rest+"\n");
  assert.equal(removePackageHandles(rest,[old]),rest);
});

test("A stale skill blocks both send paths without disabling native stop or editing",()=>{
  for(const [engine,file,marker] of [
    ["deeptutor/web","components/chat/home/ChatComposer.tsx","if (camusDraft.blocked) return false;"],
    ["openmaic","components/workbench/ProLaunchPanel.tsx","!seededText && camusDraft.blocked"],
    ["openmaic","components/workbench/WorkbenchChat.tsx","if (camusDraft.blocked) return;"]]){
    const src=readFileSync(new URL("../../../upstream/"+engine+"/"+file,import.meta.url),"utf8");
    const result=adapt.call({resourcePath:file},src);
    assert.ok(result.includes(marker));
    assert.ok(result.includes("{camusDraft.notice}"));
    assert.ok(result.match(/camusDraft\.blocked/g).length>=2);
  }
});

test("Classroom keeps a readable chip when access ends and round-trips the exact original text",()=>{
  const base=new URL("../../../upstream/openmaic/",import.meta.url);
  const modules=new Map([["@camus/continuous/skill-choices.mjs",{packageHandles,packageLabel}]]);
  function local(name){
    if(modules.has(name))return modules.get(name);
    assert.ok(name.startsWith("./"));
    const resourcePath="lib/workbench/"+name.slice(2)+".ts";
    const source=readFileSync(new URL(resourcePath,base),"utf8");
    let code=source;
    if(name==="./composer-doc"){
      // Run the real text renderer in compiler-only CI. Browser acceptance
      // exercises the editable ProseMirror document with the same renderer.
      const doc=ts.createSourceFile(resourcePath,adapt.call({resourcePath},source),ts.ScriptTarget.Latest);
      const names=["composerTextRuns","composerChipAttrs","runsOfLine","namesOf","labelsOf"];
      const imports=["@camus/continuous/skill-choices.mjs","./composer-skills","./composer-mentions"];
      code=doc.statements.filter(node=>ts.isFunctionDeclaration(node)?names.includes(node.name.text):
        ts.isImportDeclaration(node) && imports.includes(node.moduleSpecifier.text)
      ).map(node=>node.getText(doc)).join("\n");
    }
    const api={};
    modules.set(name,api);
    const js=ts.transpileModule(code,{compilerOptions:{
      target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.CommonJS}}).outputText;
    new Function("exports","require",js)(api,local);
    return api;
  }
  const doc=local("./composer-doc");
  const id="cs-my-study-"+"e".repeat(20);
  const text="Study /"+id+" with me.\nSecond line";
  const source={skills:new Map([[id,"Current package"]]),mentions:new Map()};
  const empty={...source,skills:new Map()};
  const runs=doc.composerTextRuns(text,empty);
  assert.equal(runs.map(run=>run.text).join(""),text);
  assert.equal(runs.find(run=>run.chip).chip.label,"my-study");
  assert.equal(doc.composerTextRuns(text,source).find(run=>run.chip).chip.label,"Current package");
  assert.equal(empty.skills.size,0);
});
test('each draft sends only its own surviving decisions, including on replay',()=>{
  const pick=(ids,id,versionRef)=>addSkillSelection(ids,{id,source:'account'},{versionRef});
  const first=pick([], 'my-one', 'v1');
  const second=pick([], 'my-one', 'v2');
  const both=pick(first, 'my-two', 'v3');
  const replay=retainSkillChoices(both,[...both]);
  const command={config:{other:true}};
  const versions=ids=>skillTurnCommand(command,ids).config._camus_skill_choices.map(item=>item.versionRef);
  assert.deepEqual(versions(replay),['v1','v3']);
  assert.deepEqual(versions(retainSkillChoices(both,['my-two'])),['v3']);
  assert.deepEqual(versions(retainSkillChoices(first,second)),['v2']);
  assert.equal(skillTurnCommand(command,retainSkillChoices(first,[])),command);
  assert.equal(skillTurnCommand(command,['my-one']),command);
  assert.deepEqual(JSON.parse(JSON.stringify(both)),['my-one','my-two']);
  assert.deepEqual(skillTurnCommand(command,first).config,{other:true,
    _camus_skill_choices:[{id:'my-one',layer:'account',versionRef:'v1'}]});
});
for (const [file, markers] of Object.entries({
  'features/chat/ChatStateAdapter':['retainSkillChoices(session.resourceSelection.skills', 'skillTurnCommand(command, effectiveResources.skills, replaySnapshot)', 'retryWithoutUnavailable(message.requestSnapshot, catalog)', 'retrySkillRow.current(liveLastUser.id)', 'originalRequest?.client_submission_id'],
  'features/chat/components/ChatWorkspace':['<MainComposer>', 'focusInputRef={focusComposerRef}', 'queueWhileStreaming', 'inputPlaceholderCompletion={askHint}'],
  'components/chat/home/ComposerResources':['data-camus-materials', 't("Materials")','onOpenChange(true)', 'selectedCount'],
  'components/chat/home/ChatComposer':['useDraftInput(inputHandleRef)','handleInputChange','collectDraft'],
  'components/chat/home/ComposerTray':['ConversationSkillPicker','resources.selection.skills', 'resources.onChange', 'fallback={<SkillsMenu', 'TrayReuse', 'ConnectorsMenu'],
  'components/chat/home/AnswerModeMenu':['t("Personalization")','t("Preferences")','persona.onChange','PartnerLinkMenu'],
})) {
  test('adapt primary composer while preserving '+file,()=>{
    const resourcePath=file+'.tsx';
    const original=readFileSync(new URL(resourcePath,native),'utf8');
    const changed=adapt.call({resourcePath},original);
    const result=ts.transpileModule(changed,{
      fileName:resourcePath,reportDiagnostics:true,
      compilerOptions:{target:ts.ScriptTarget.ES2022,jsx:ts.JsxEmit.ReactJSX},
    });
    assert.deepEqual(result.diagnostics.map(item=>ts.flattenDiagnosticMessageText(item.messageText,' ')),[]);
    assert.ok(result.outputText.length>0);
    for(const marker of markers)assert.ok(changed.includes(marker),marker);
    assert.throws(()=>adapt.call({resourcePath},original+original),/Review changed/);
  });
}
