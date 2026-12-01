import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {stripTypeScriptTypes} from 'node:module';

// Execute the actual native callback. A sentinel at its existing trace-cache
// boundary distinguishes discarded stale reads from normal native hydration.
const source=fs.readFileSync(new URL('../../../upstream/deeptutor/web/features/chat/ChatStateAdapter.tsx',import.meta.url),'utf8').replaceAll('\r\n','\n');
const marker='const loadSession = useCallback(',start=source.indexOf(marker)+marker.length;
const end=source.indexOf('\n    },\n    [ensureRunner, hydrateMessages, sendThroughRunner]',start);
assert.ok(start>=marker.length&&end>start,'Pinned native callback boundary changed');
const code=stripTypeScriptTypes('globalThis.load='+source.slice(start,end+'\n    }'.length).trim()+';');
function fixture(initial){
 let release;const result=new Promise(resolve=>release=resolve),continued=new Error('original hydration continues');
 const stateRef={current:{sessions:{s:initial}}};
 const context=vm.createContext({stateRef,runtimeGeneration:{current:0},getSession:()=>result,traceCacheRef:{current:{releaseExcept(){throw continued;}}}});
 vm.runInContext(code,context);
 return {load:context.load,stateRef,continued,release:()=>release({id:'s',status:'running',active_turns:[],messages:[]})};
}
test('a late native revalidation cannot resurrect streaming after DONE',async()=>{
 const f=fixture({status:'running',isStreaming:true,lastSeq:4});const loading=f.load('s',{revalidate:true});
 f.stateRef.current.sessions.s={status:'completed',isStreaming:false,lastSeq:8};f.release();assert.equal(await loading,undefined);
});
test('a late native snapshot cannot overwrite a model or preference edit',async()=>{
 const f=fixture({status:'completed',isStreaming:false});const loading=f.load('s',{revalidate:true});
 f.stateRef.current.sessions.s={status:'completed',isStreaming:false,model:'new-choice'};f.release();assert.equal(await loading,undefined);
});
test('unchanged background reads retain original hydration',async()=>{
 const f=fixture({status:'completed',isStreaming:false});const loading=f.load('s',{revalidate:true});f.release();await assert.rejects(loading,error=>error===f.continued);
});
test('foreground native loads retain their original semantics',async()=>{
 const f=fixture({status:'running',isStreaming:true});const loading=f.load('s');f.stateRef.current.sessions.s={status:'completed',isStreaming:false};f.release();await assert.rejects(loading,error=>error===f.continued);
});
test('another conversation changing cannot discard this native read',async()=>{
 const f=fixture({status:'completed',isStreaming:false});const loading=f.load('s',{revalidate:true});f.stateRef.current.sessions.other={status:'running',isStreaming:true};f.release();await assert.rejects(loading,error=>error===f.continued);
});
