import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import {readFile} from 'node:fs/promises';
import {createRequire} from 'node:module';
import {fileURLToPath} from 'node:url';
const require=createRequire(import.meta.url),loader=require('../continuous/brand-source-loader.cjs');
const file=new URL('../../../upstream/deeptutor/web/components/knowledge/KbDocumentList.tsx',import.meta.url),source=loader.call({resourcePath:fileURLToPath(file)},await readFile(file,'utf8'));
const marker='aria-expanded={open}\n            onKeyDown={',start=source.indexOf(marker)+marker.length,end=source.indexOf('\n            onClick={() => toggleFolder(node.path)}',start);
assert.ok(start>=marker.length&&end>start,'Pinned native folder keyboard boundary changed');
const code='globalThis.handler='+source.slice(start,end).trim().slice(0,-1)+';';
function run(options={}){const calls=[];let prevented=0,stopped=0;const context=vm.createContext({node:{path:'notes/owned'},toggleFolder:value=>calls.push(value)});vm.runInContext(code,context);context.handler({key:'Enter',preventDefault:()=>{prevented++;},stopPropagation:()=>{stopped++;},...options});return {calls,prevented,stopped};}
test('Enter and Space use the original native folder toggle and exact path',()=>{for(const key of ['Enter',' '])assert.deepEqual(run({key}),{calls:['notes/owned'],prevented:1,stopped:1});});
test('unrelated folder keys retain their original browser meaning',()=>{for(const key of ['ArrowRight','Escape','Tab'])assert.deepEqual(run({key}),{calls:[],prevented:0,stopped:0});});
test('modified folder keys are not intercepted',()=>{for(const option of ['ctrlKey','metaKey','altKey'])assert.deepEqual(run({[option]:true}),{calls:[],prevented:0,stopped:0});});
