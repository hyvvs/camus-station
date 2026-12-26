import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import {readFile} from 'node:fs/promises';
import {createRequire,stripTypeScriptTypes} from 'node:module';
import {fileURLToPath} from 'node:url';
const require=createRequire(import.meta.url),loader=require('../continuous/brand-source-loader.cjs');
const file=new URL('../../../upstream/deeptutor/web/app/(workspace)/learning/books/components/PageReader.tsx',import.meta.url);
const source=loader.call({resourcePath:fileURLToPath(file)},await readFile(file,'utf8'));
const start=source.indexOf('    const handler = (event: KeyboardEvent) => {');
const end=source.indexOf('\n    window.addEventListener("keydown", handler);',start);
assert.ok(start>=0&&end>start,'Pinned native chapter keyboard boundary changed');
const code=stripTypeScriptTypes(source.slice(start,end).replace('const handler =','globalThis.handler ='));
function run(options={}){const calls=[];let prevented=0;const context=vm.createContext({navigateSequentially:direction=>{calls.push(direction);return true;}});vm.runInContext(code,context);context.handler({key:'ArrowRight',target:{tagName:'DIV',isContentEditable:false},preventDefault:()=>{prevented++;},...options});return {calls,prevented};}
test('handled Book Chat resize keys do not also navigate the native chapter',()=>{assert.deepEqual(run({defaultPrevented:true}),{calls:[],prevented:0});});
test('ordinary chapter arrows retain the original native reading/navigation action',()=>{assert.deepEqual(run(),{calls:['next'],prevented:1});assert.deepEqual(run({key:'ArrowLeft'}),{calls:['previous'],prevented:1});});
test('native editable and modified key exclusions remain intact',()=>{for(const options of [{ctrlKey:true},{metaKey:true},{altKey:true},...['INPUT','TEXTAREA','SELECT'].map(tagName=>({target:{tagName}})),{target:{isContentEditable:true}}])assert.deepEqual(run(options),{calls:[],prevented:0});});
