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
    return api.claimSkillSend;
  }
  const body={camusAttempt:crypto.randomUUID(),prompt:"private question",materialIds:["private file"]};
  const claim=()=>reopen()("owner",null,body);
  const claims=await Promise.all([claim(),claim(),claim()]);
  assert.deepEqual(claims.map(c=>c.kind).sort(),["start","uncertain","uncertain"]);
  await claims.find(c=>c.kind==="start").complete("my session");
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
    getItem:key=>data.get(key),setItem:(key,value)=>data.set(key,value),removeItem:key=>data.delete(key)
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
      [true,false,false],[false,true,true],[true,true,true]]){
    const ownerSessionId="original", draft="/example Explain this";
    const pickedSkills=classroomChoices(), latestDraft={current:draft};
    pickedSkills.remember({name:"example",id:"my-example",camusVersion:"approved"});
    const sent={materialId:"first"}, next={materialId:"second"};
    const materials={materials:[sent],removeSent(items){this.materials=this.materials.filter(m=>!items.includes(m));}};
    const refs={getState:()=>({ownerSessionId,refs:[]})};
    let resume,cleared=false;
    const noop=()=>{};
    const params={camusDraft:{blocked:false},draft,inlineMentions:{mentions:[],reset:()=>{cleared=true;}},
      expandMentions:v=>v,stripMentions:v=>v,materials,busy:false,canSend:true,awaitingMaterial:false,
      openMenu:null,sessionId:"current",composerOwnerId:ownerSessionId,useElementRefsStore:refs,
      useCourseRefsStore:refs,skillMessage,pickedSkills,latestDraft,
      replaceDraft:value=>{latestDraft.current=value;},setSlashDismissed:noop,setMentionDismissed:noop,
      setMentionOpen:noop,setOpeningMessage:noop,settleSentCourseRefs:noop,settleSentElementRefs:noop,
      submit:(text,attached)=>new Promise(resolve=>{
        assert.equal(text,draft);
        assert.deepEqual(attached,[sent]);
        resume=()=>resolve({accepted,superseded});
      })};
    const pending=new Function(...Object.keys(params),js+";return send();")(...Object.values(params));
    assert.equal(latestDraft.current,draft);
    if(newer)latestDraft.current="Another question";
    materials.materials=[sent,next];
    resume();
    await pending;
    const settled=accepted && !superseded;
    assert.equal(latestDraft.current,newer?"Another question":settled?"":draft);
    assert.deepEqual(materials.materials,settled?[next]:[sent,next]);
    assert.equal(cleared,settled && !newer);
    if(!newer && !accepted)assert.equal(pickedSkills.forMessage(latestDraft.current).camusSkillChoices[0].versionRef,"approved");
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
