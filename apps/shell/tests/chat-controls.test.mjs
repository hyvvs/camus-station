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
for (const [file, markers] of Object.entries({
  'features/chat/components/ChatWorkspace':['<MainComposer>', 'focusInputRef={focusComposerRef}', 'queueWhileStreaming', 'inputPlaceholderCompletion={askHint}'],
  'components/chat/home/ComposerResources':['data-camus-materials', 't("Materials")','onOpenChange(true)', 'selectedCount'],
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
