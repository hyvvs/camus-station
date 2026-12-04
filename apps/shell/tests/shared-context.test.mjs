import test from 'node:test';
import assert from 'node:assert/strict';
import {SharedContext,contextScope,nativePointer,resumeContextChat} from '../continuous/shared-context.mjs';
const scope=id=>({engine:'tutor',kind:'workspace',id});
const selection=p=>({...p,resolvedReference:p.reference,resolvedWorkspace:p.workspace||p.reference});
const state=(revision,p=null)=>({revision,selection:p&&selection(p)});
const deferred=()=>{let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b;});return {promise,resolve,reject};};
test('native opaque IDs, General alias and explicit new-chat intent remain distinct',()=>{
 assert.equal(contextScope(null),null);assert.equal(contextScope(selection(nativePointer('/chat',''))),'');
 const p=nativePointer('/chat/session%20one','study');assert.equal(p.reference.id,'session one');
 assert.equal(resumeContextChat(state(1,p),'study'),'/chat/session%20one?dt_workspace=study');
 assert.equal(resumeContextChat(state(1,p),'different'),null);
 assert.equal(nativePointer('/chat','study').reference.kind,'workspace');
});
test('empty metadata never manufactures a General grant or a saved conversation',async()=>{
 const store=new SharedContext(async()=>state(0),async()=>assert.fail('unexpected write'));
 assert.deepEqual(await store.load(),state(0));assert.equal(contextScope(store.current.selection),null);assert.equal(resumeContextChat(store.current,''),null);
});
test('a rejected or malformed load causes no automatic selection write',async()=>{
 for(const get of [async()=>{throw new Error('denied');},async()=>({revision:0})]){
  let writes=0;const store=new SharedContext(get,async()=>writes++);assert.equal(await store.load(),null);assert.equal(await store.select(nativePointer('/chat','')),false);assert.equal(writes,0);
 }
});
test('rapid navigation coalesces queued pointers and keeps the latest intended scope',async()=>{
 const first=deferred(),calls=[];const a=nativePointer('/chat/a','A'),b=nativePointer('/chat/b','B'),c=nativePointer('/chat/c','C');
 const store=new SharedContext(async()=>state(0),async(_path,body)=>{calls.push(body);return calls.length===1?first.promise:state(2,c);});await store.load();
 const one=store.select(a);await new Promise(setImmediate);const two=store.select(b),three=store.select(c);first.resolve(state(1,a));await Promise.all([one,two,three]);
 assert.deepEqual(calls.map(x=>[x.reference.id,x.revision]),[['a',0],['c',1]]);assert.equal(contextScope(store.current.selection),'C');
});
test('stale or lost write responses do not trigger automatic mutation replay',async()=>{
 let writes=0;const store=new SharedContext(async()=>state(1),async()=>{writes++;throw new Error('conflict');});await store.load();assert.equal(await store.select(nativePointer('/chat','study')),false);await new Promise(setImmediate);assert.equal(writes,1);assert.equal(store.current.revision,1);
});
test('explicit retry first reads the actual revision and then makes one attempt',async()=>{
 let reads=0,writes=0;const desired=nativePointer('/chat','study');const store=new SharedContext(async()=>state(++reads),async(_path,body)=>{writes++;if(writes===1)throw new Error('conflict');assert.equal(body.revision,2);return state(3,desired);});await store.load();await store.select(desired);assert.equal(await store.retry(),true);assert.equal(writes,2);assert.equal(store.current.revision,3);
});
test('an older read cannot overwrite a newer navigation acknowledgement',async()=>{
 const read=deferred(),write=deferred(),p=nativePointer('/chat','study');let reads=0;
 const store=new SharedContext(async()=>++reads===1?state(0):read.promise,async()=>write.promise);await store.load();const loading=store.load();await new Promise(setImmediate);const selecting=store.select(p);write.resolve(state(1,p));await selecting;read.resolve(state(0));await loading;assert.equal(store.current.revision,1);assert.equal(contextScope(store.current.selection),'study');
});
test('validated snapshots and queued pointers do not share mutable caller data',async()=>{
 const p=nativePointer('/chat','study'),initial=state(0);const store=new SharedContext(async()=>initial,async(_path,body)=>state(1,{reference:body.reference,workspace:body.workspace}));await store.load();initial.revision=50;assert.equal(store.current.revision,0);const done=store.select(p);p.reference.id='modified';await done;assert.equal(store.desired.reference.id,'study');
});

test('a mismatched acknowledgement cannot replace the last verified snapshot',async()=>{
 let writes=0;const store=new SharedContext(async()=>state(0),async()=>{writes++;return state(1,nativePointer('/chat','wrong'));});await store.load();assert.equal(await store.select(nativePointer('/chat','wanted')),false);assert.equal(store.current.revision,0);assert.equal(writes,1);
});
test('unsupported or malformed conversation pointers never become resume URLs',()=>{
 for(const reference of [{engine:'classroom',kind:'conversation',id:'id'},{engine:'tutor',kind:'conversation',id:null}])assert.throws(()=>contextScope({reference,workspace:scope('study')}));
});
