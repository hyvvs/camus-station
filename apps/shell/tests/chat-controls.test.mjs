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
  'features/chat/ChatStateAdapter':['retainSkillChoices(session.resourceSelection.skills', 'skillTurnCommand(command, effectiveResources.skills)', 'originalRequest?.client_submission_id'],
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
