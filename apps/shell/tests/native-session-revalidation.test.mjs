import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {stripTypeScriptTypes,createRequire} from 'node:module';
import {fileURLToPath} from 'node:url';
const require=createRequire(import.meta.url),nativeRequire=createRequire(new URL('../../../upstream/deeptutor/web/package.json',import.meta.url));

// Execute the actual native callback. A sentinel at its existing trace-cache
// boundary distinguishes discarded stale reads from normal native hydration.
const url=new URL('../../../upstream/deeptutor/web/features/chat/ChatStateAdapter.tsx',import.meta.url),original=fs.readFileSync(url,'utf8').replaceAll('\r\n','\n');
const source=require('../continuous/brand-source-loader.cjs').call({resourcePath:fileURLToPath(url)},original);
const marker='const loadSession = useCallback(',start=source.indexOf(marker)+marker.length;
const end=source.indexOf('\n    },\n    [ensureRunner, hydrateMessages, sendThroughRunner]',start);
assert.ok(start>=marker.length&&end>start,'Pinned native callback boundary changed');
const code=stripTypeScriptTypes('globalThis.load='+source.slice(start,end+'\n    }'.length).trim()+';');
function fixture(initial,snapshot={id:"s",status:"running",active_turns:[],messages:[]}){
 let release;const result=new Promise(resolve=>release=resolve),continued=new Error('original hydration continues');
 const stateRef={current:{sessions:{s:initial}}};
 const context=vm.createContext({hasPendingAskUserInMessages:messages=>messages.some(m=>m.pending),stateRef,runtimeGeneration:{current:0},getSession:()=>result,traceCacheRef:{current:{releaseExcept(){throw continued;}}}});
 vm.runInContext(code,context);
 return {load:context.load,stateRef,continued,release:()=>release(snapshot)};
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


test('a same-turn paused snapshot preserves the cached approval and choice',async()=>{
 const f=fixture({status:'idle',isStreaming:false,activeTurnId:'t',messages:[{pending:true}]},{id:'s',status:'waiting_input',active_turns:[{id:'t'}],messages:[]});
 const loading=f.load('s',{revalidate:true});f.release();assert.equal(await loading,undefined);
});
test('a server terminal snapshot still reconciles an inactive local question',async()=>{
 const f=fixture({status:'idle',isStreaming:false,activeTurnId:'t',messages:[{pending:true}]},{id:'s',status:'completed',active_turns:[],messages:[]});
 const loading=f.load('s',{revalidate:true});f.release();await assert.rejects(loading,error=>error===f.continued);
});
test('a different server paused turn still replays its own card',async()=>{
 const f=fixture({status:'idle',isStreaming:false,activeTurnId:'old',messages:[{pending:true}]},{id:'s',status:'waiting_input',active_turns:[{id:'new'}],messages:[]});
 const loading=f.load('s',{revalidate:true});f.release();await assert.rejects(loading,error=>error===f.continued);
});
test('the actual reducer also retains a same-turn approval when a queued snapshot races it',()=>{
 const ts=nativeRequire('typescript'),tree=ts.createSourceFile('native.tsx',source,ts.ScriptTarget.Latest,true,ts.ScriptKind.TSX);
 const node=tree.statements.find(n=>ts.isFunctionDeclaration(n)&&n.name?.text==='reduce');assert.ok(node);
 const context=vm.createContext({hasPendingAskUserInMessages:messages=>messages.some(m=>m.pending)});
 vm.runInContext(stripTypeScriptTypes('globalThis.apply='+node.getText(tree)+';'),context);
 const state={sessions:{s:{status:'idle',isStreaming:false,activeTurnId:'t',messages:[{pending:true}]}}};
 assert.equal(context.apply(state,{type:'REVALIDATE_SESSION',key:'s',activeTurnId:'t',messages:[]}),state);
});
