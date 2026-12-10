import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createRequire} from 'node:module';
import {fileURLToPath} from 'node:url';
const require=createRequire(import.meta.url),ts=createRequire(new URL('../../../upstream/deeptutor/web/package.json',import.meta.url))('typescript');
const loader=require('../continuous/brand-source-loader.cjs');
async function sources(file){const url=new URL('../../../upstream/deeptutor/web/'+file,import.meta.url),before=await readFile(url,'utf8'),after=loader.call({resourcePath:fileURLToPath(url)},before);return [before,after].map(s=>ts.createSourceFile(file,s,ts.ScriptTarget.Latest,true,ts.ScriptKind.TSX));}
function nodes(tree,predicate){const found=[];function visit(n){if(predicate(n))found.push(n.getText(tree).replace(/\r\n/g,'\n'));ts.forEachChild(n,visit);}visit(tree);return found;}
test('group presentation retains original asynchronous CRUD and download operations',async()=>{const [before,after]=await sources('app/(workspace)/partners/groups/[groupId]/page.tsx');const asyncArrow=n=>ts.isArrowFunction(n)&&n.modifiers?.some(m=>m.kind===ts.SyntaxKind.AsyncKeyword);assert.deepEqual(nodes(after,asyncArrow),nodes(before,asyncArrow));});
test('channel schema labels retain every native value conversion and secret action',async()=>{const [before,after]=await sources('components/partners/schema-form.tsx');const handlers=n=>ts.isJsxAttribute(n)&&['onChange','onClick'].includes(n.name.getText());assert.deepEqual(nodes(after,handlers),nodes(before,handlers));});
test('discussion picker presentation retains session loading, selection, creation and deletion handlers',async()=>{const [before,after]=await sources('components/partners/group/GroupSessionPicker.tsx');const handlers=n=>ts.isJsxAttribute(n)&&n.name.getText()==='onClick';assert.deepEqual(nodes(after,handlers),nodes(before,handlers));});
test('memory job presentation retains all controls and original native callback bodies',async()=>{const [before,after]=await sources('components/memory/MemoryRunPanel.tsx');const handlers=n=>ts.isJsxAttribute(n)&&['onClick','onChange','onRunComplete','onDocUpdated'].includes(n.name.getText());assert.deepEqual(nodes(after,handlers),nodes(before,handlers));});
