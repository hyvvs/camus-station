import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {stripTypeScriptTypes} from 'node:module';
import {workspaceRecovery} from '../continuous/session-recovery.mjs';
const source=fs.readFileSync(new URL('../../../upstream/deeptutor/web/shared/api/client.ts',import.meta.url),'utf8');
function client(fetch){
 const exports={};const window={location:{href:''}};
 const code=stripTypeScriptTypes(source).replace(/^import .*;$/gm,'').replace(/^export /gm,'')+';Object.assign(exports,{apiFetch,setRuntimeAuthEnabled,setUnauthorizedRecovery});';
 vm.runInNewContext(code,{exports,ApiError:class extends Error{},loginHref:()=>'/login',browserReturnPath:()=>'/chat',scopedUrl:p=>p,fetch,Request,Response,URL,window});
 return {api:exports,window};
}
test('concurrent original native reads share verified renewal and retry once',async()=>{
 let opens=0,retries=0,release;const held=new Promise(r=>release=r),states=[];
 const restore=workspaceRecovery(async force=>{assert.equal(force,true);opens++;await held;return true;},s=>states.push(s));
 const {api}=client(async()=>{retries++;return new Response('{}',{status:retries<=2?401:200});});api.setUnauthorizedRecovery(restore);
 const a=api.apiFetch('/api/read'),b=api.apiFetch('/api/other');release();assert.equal((await a).status,200);assert.equal((await b).status,200);assert.equal(opens,1);assert.equal(retries,4);assert.deepEqual(states,['restoring','restored']);
});
test('native POST and Request DELETE preserve the original response without replay',async()=>{
 for(const input of ['/api/write',new Request('http://workspace.test/api/write',{method:'DELETE'})]){
  let requests=0;const denied=new Response('{"detail":"expired"}',{status:401});const {api,window}=client(async()=>{requests++;return denied;});api.setRuntimeAuthEnabled(true);api.setUnauthorizedRecovery(async()=>true);
  const result=await api.apiFetch(input,typeof input==='string'?{method:'POST',body:'private draft'}:undefined);assert.equal(result,denied);assert.equal(requests,1);assert.equal(window.location.href,'');
 }
});
test('failed renewal returns native 401, retains frame, then permits an explicit retry',async()=>{
 let attempts=0,requests=0;const states=[];const restore=workspaceRecovery(async()=>{attempts++;throw new Error('unavailable');},s=>states.push(s));
 const {api,window}=client(async()=>{requests++;return new Response('{}',{status:401});});api.setRuntimeAuthEnabled(true);api.setUnauthorizedRecovery(restore);
 assert.equal((await api.apiFetch('/api/read')).status,401);assert.equal(requests,1);assert.equal(window.location.href,'');assert.equal(await restore(),false);assert.equal(attempts,2);assert.deepEqual(states,['restoring','unavailable','restoring','unavailable']);
});
test('an unset host hook preserves the original native redirect',async()=>{
 const {api,window}=client(async()=>new Response('{}',{status:401}));api.setRuntimeAuthEnabled(true);api.setUnauthorizedRecovery(undefined);void api.apiFetch('/api/read');await new Promise(setImmediate);assert.equal(window.location.href,'/login');
});

test('transient restart failure shares one bounded renewal sequence and keeps the frame',async()=>{
 let opens=0,release;const held=new Promise(resolve=>release=resolve),states=[],delays=[];
 const restore=workspaceRecovery(async()=>{opens++;if(opens===1)throw Object.assign(new Error('restarting'),{status:503});return true;},s=>states.push(s),async ms=>{delays.push(ms);await held;});
 const first=restore(),second=restore();assert.equal(first,second);release();
 assert.equal(await first,true);assert.equal(await second,true);assert.equal(opens,2);
 assert.deepEqual(states,['restoring','restored']);assert.deepEqual(delays,[200]);
});
test('authorization denial is never retried as a transient outage',async()=>{
 for(const status of [401,403,429]){
  let opens=0;const restore=workspaceRecovery(async()=>{opens++;throw Object.assign(new Error('denied'),{status});},()=>{},async()=>{throw new Error('must not wait');});
  assert.equal(await restore(),false);assert.equal(opens,1);
 }
});
test('persistent transient outage is bounded and allows a later explicit retry',async()=>{
 let opens=0;const states=[],delays=[];const restore=workspaceRecovery(async()=>{opens++;if(opens<=4)throw Object.assign(new Error('restarting'),{status:502});return true;},s=>states.push(s),async ms=>delays.push(ms));
 assert.equal(await restore(),false);assert.equal(opens,4);assert.deepEqual(delays,[200,500,1000]);
 assert.equal(await restore(),true);assert.equal(opens,5);assert.deepEqual(states,['restoring','unavailable','restoring','restored']);
});
test('retrying only internal renewal never replays the original native write',async()=>{
 let opens=0,writes=0;const denied=new Response('{}',{status:401});
 const restore=workspaceRecovery(async()=>{if(++opens===1)throw Object.assign(new Error('restarting'),{status:504});return true;},()=>{},async()=>{});
 const {api}=client(async()=>{writes++;return denied;});api.setUnauthorizedRecovery(restore);
 assert.equal(await api.apiFetch('/api/write',{method:'POST',body:'private draft'}),denied);
 assert.equal(opens,2);assert.equal(writes,1);
});
