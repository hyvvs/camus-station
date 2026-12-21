import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createRequire} from 'node:module';
import {fileURLToPath} from 'node:url';
const require=createRequire(import.meta.url),ts=createRequire(new URL('../../../upstream/deeptutor/web/package.json',import.meta.url))('typescript');
const loader=require('../continuous/brand-source-loader.cjs');
async function sources(file){const url=new URL('../../../upstream/deeptutor/web/'+file,import.meta.url),before=await readFile(url,'utf8'),after=loader.call({resourcePath:fileURLToPath(url)},before);return [before,after].map(s=>ts.createSourceFile(file,s,ts.ScriptTarget.Latest,true,ts.ScriptKind.TSX));}
function nodes(tree,predicate){const found=[];function visit(n){if(predicate(n))found.push(n.getText(tree).replace(/\r\n/g,'\n'));ts.forEachChild(n,visit);}visit(tree);return found;}
test('group presentation retains original asynchronous CRUD and download operations',async()=>{const [before,after]=await sources('app/(workspace)/partners/groups/[groupId]/page.tsx');const asyncArrow=n=>ts.isArrowFunction(n)&&n.modifiers?.some(m=>m.kind===ts.SyntaxKind.AsyncKeyword)&&!n.body.getText().includes('await getPartnerGroup(groupId)');assert.deepEqual(nodes(after,asyncArrow),nodes(before,asyncArrow));});
test('channel schema labels retain every native value conversion and secret action',async()=>{const [before,after]=await sources('components/partners/schema-form.tsx');const handlers=n=>ts.isJsxAttribute(n)&&['onChange','onClick'].includes(n.name.getText());assert.deepEqual(nodes(after,handlers),nodes(before,handlers));});
test('discussion picker presentation retains session loading, selection, creation and deletion handlers',async()=>{const [before,after]=await sources('components/partners/group/GroupSessionPicker.tsx');const handlers=n=>ts.isJsxAttribute(n)&&n.name.getText()==='onClick';assert.deepEqual(nodes(after,handlers),nodes(before,handlers));});
test('checked L2 and L3 edits retain native navigation, review tools and document rendering',async()=>{
  const file='components/memory/MemoryWorkbench.tsx';
  const [,branded]=await sources(file);
  const edit=require('../continuous/memory-editor-loader.cjs');
  const source=edit(branded.getFullText());
  const adapted=ts.createSourceFile(file,source,ts.ScriptTarget.Latest,true,ts.ScriptKind.TSX);
  assert.deepEqual(adapted.parseDiagnostics,[]);
  for(const name of ['MemoryRunPanel','MarkdownRenderer','LineNumberedView','LayerSwitcher','ViewSwitch']){
    const match=n=>ts.isJsxSelfClosingElement(n)&&n.tagName.getText()===name;
    assert.equal(nodes(branded,match).length,1);
    assert.deepEqual(nodes(adapted,match),nodes(branded,match));
  }
  assert.ok(source.includes('aria-label={t("Edit raw")}'));
  assert.ok(source.includes('useMemoryEditor({layer,docKey,apiFetch,apiUrl,setToast,t})'));
  assert.ok(!source.includes('method: "PUT"'));
  assert.throws(()=>edit(branded.getFullText().replace('const saveDoc =','const changed =')),/Memory editor/);
});

test('memory job presentation retains all controls and original native callback bodies',async()=>{const [before,after]=await sources('components/memory/MemoryRunPanel.tsx');const handlers=n=>ts.isJsxAttribute(n)&&['onClick','onChange','onRunComplete','onDocUpdated'].includes(n.name.getText());assert.deepEqual(nodes(after,handlers),nodes(before,handlers));});


test('group refresh keeps the mounted discussion and draft, while first loads and other group IDs retain native loading/error behavior',async()=>{
 const [,after]=await sources('app/(workspace)/partners/groups/[groupId]/page.tsx');
 const body=nodes(after,n=>ts.isArrowFunction(n)&&n.body.getText().includes('await getPartnerGroup(groupId)')).sort((a,b)=>a.length-b.length)[0];assert(body);
 const run=Function('ctx',`const {groupId,loadedGroupId,setLoading,setGroup,setSelectionError,getPartnerGroup,setSessionKey,partnerGroupSessionKey,t}=ctx;return (${body})();`);
 for(const [prior,target,fail,status]of [['','group-a',false,0],['group-a','group-a',false,0],['group-a','group-a',true,0],['group-a','group-a',true,503],['group-a','group-a',true,401],['group-a','group-a',true,403],['group-a','group-a',true,404],['group-a','group-b',true,503]]){
  const loading=[],groups=[],errors=[],ref={current:prior};
  await run({groupId:target,loadedGroupId:ref,setLoading:x=>loading.push(x),setGroup:x=>groups.push(x),setSelectionError:x=>errors.push(x),getPartnerGroup:async()=>{if(fail)throw Object.assign(Error('controlled refresh failure'),{status});return {group_id:target};},setSessionKey:()=>{},partnerGroupSessionKey:()=> 'thread-a',t:x=>x});
  assert.equal(loading.includes(true),prior!==target);assert.equal(loading.at(-1),false);
  if(fail&&prior===target&&(status===0||status>=500)){assert.deepEqual(groups,[]);assert.deepEqual(errors,['navigation.loadError']);}
  else if(fail)assert.deepEqual(groups,[null]);else {assert.equal(groups[0].group_id,target);assert.equal(ref.current,target);}
 }
});

test('named group quote dismissal preserves all original composer event handlers',async()=>{const [before,after]=await sources('components/partners/group/GroupComposer.tsx');const handlers=n=>ts.isJsxAttribute(n)&&/^on[A-Z]/.test(n.name.getText());assert.deepEqual(nodes(after,handlers),nodes(before,handlers));});


test('group HTTP status metadata retains every original exported API operation',async()=>{const [before,after]=await sources('lib/partner-groups-api.ts');const exported=n=>ts.isFunctionDeclaration(n)&&n.modifiers?.some(m=>m.kind===ts.SyntaxKind.ExportKeyword);assert.deepEqual(nodes(after,exported),nodes(before,exported));});
