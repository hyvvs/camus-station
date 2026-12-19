import test from 'node:test';
import assert from 'node:assert/strict';
import {encodeGraph,decodeGraph,captureBrowser,planBrowserImport} from '../../../deploy/browser-backup/backup-core.mjs';
const copy=async value=>decodeGraph(JSON.parse(JSON.stringify(await encodeGraph(value))));
const memory=rows=>({get length(){return rows.length;},key:i=>rows[i][0],getItem:key=>rows.find(r=>r[0]===key)?.[1]??null});

test('backup preserves binary media, file metadata and shared typed-array buffers',async()=>{
 const buffer=new Uint8Array([0,2,128,255,42,19,23,27]).buffer;
 const source={buffer,view:new Uint16Array(buffer,2,2),data:new DataView(buffer,1,4),blob:new Blob([buffer],{type:'image/png'}),file:new File([buffer],'学习.png',{type:'image/png',lastModified:12345})};
 const result=await copy(source);
 assert.deepEqual(new Uint8Array(result.buffer),new Uint8Array(buffer));
 assert.equal(result.view.buffer,result.buffer);assert.equal(result.data.buffer,result.buffer);
 assert.equal(result.view.byteOffset,2);assert.equal(result.data.byteLength,4);
 assert.deepEqual(new Uint8Array(await result.blob.arrayBuffer()),new Uint8Array(buffer));
 assert.equal(result.file.name,'学习.png');assert.equal(result.file.lastModified,12345);assert.equal(result.file.type,'image/png');
});
test('backup preserves cycles, aliases, IndexedDB date/array keys, bigint and unusual numeric values',async()=>{
 const shared={idea:'learning'},source={a:shared,b:shared,keys:[new Date(12345),['compound',1]],values:[undefined,NaN,Infinity,-Infinity,-0,12n],map:new Map(),set:new Set(),regex:/ideas/gi};
 source.self=source;source.map.set(source,shared);source.set.add(source);source.regex.lastIndex=3;
 const result=await copy(source);assert.equal(result.self,result);assert.equal(result.a,result.b);
 assert.equal(result.map.get(result),result.a);assert.ok(result.set.has(result));
 assert.equal(result.keys[0].getTime(),12345);assert.deepEqual(result.keys[1],['compound',1]);
 assert.equal(result.values[0],undefined);assert.ok(Number.isNaN(result.values[1]));assert.equal(result.values[2],Infinity);assert.ok(Object.is(result.values[4],-0));assert.equal(result.values[5],12n);assert.equal(result.regex.lastIndex,3);
});
test('array holes and prototype-like data keys remain data',async()=>{
 const source=JSON.parse('{"__proto__":{"polluted":true},"constructor":"data"}');source.array=new Array(4);source.array[3]='last';
 const result=await copy(source);assert.equal({}.polluted,undefined);assert.ok(Object.hasOwn(result,'__proto__'));assert.equal(result.constructor,'data');assert.equal(result.array.length,4);assert.equal(0 in result.array,false);assert.equal(result.array[3],'last');
});
test('unsupported values fail explicitly instead of producing an incomplete backup',async()=>{
 for(const source of [new WeakMap(),{value:()=>{}},{[Symbol('private')]:1}])await assert.rejects(encodeGraph(source),/Unsupported/);
});
test('read-only preference capture preserves unknown, invalid and duplicate-looking raw JSON strings',async()=>{
 const local=[['plan','[ {"id":"a","unknown":true}, {"id":"a"} ]'],['invalid','{broken'],['future','{"version":999,"value":0}']],session=[['draft','a tab draft']];let opened=0;
 const result=await captureBrowser({factory:{databases:async()=>[],open:()=>{opened++;throw new Error('must not create a database');}},local:memory(local),session:memory(session),origin:'http://shell.localhost:8081'});
 const restored=decodeGraph(JSON.parse(result.text).data);assert.deepEqual(restored.local,[...local].sort());assert.deepEqual(restored.session,session);assert.equal(opened,0);assert.match(result.sha256,/^[a-f0-9]{64}$/);assert.equal(result.payload.inventory.localEntries,3);
});
test('changing preferences abort capture and never silently accept a mixed snapshot',async()=>{
 const rows=[['draft','before']];await assert.rejects(captureBrowser({factory:{databases:async()=>{rows[0][1]='after';return [];}},local:memory(rows),session:memory([]),origin:'http://shell.localhost'}),/changed during backup/);
});
test('missing database inventory capability cannot create guessed databases',async()=>{
 let opened=false;await assert.rejects(captureBrowser({factory:{open:()=>{opened=true;}},local:memory([]),session:memory([]),origin:'http://shell.localhost'}),/safely list/);assert.equal(opened,false);
});

const importEnvironment=rows=>({factory:{databases:async()=>[]},local:memory(rows),session:memory([]),origin:'http://shell.localhost:8081'});
const backup=async(origin,local=[])=>({format:'camus-browser-preservation-1',readOnly:true,origin,data:await encodeGraph({local,session:[],databases:[]})});
test('native browser copy merges only identical existing preferences without rewriting raw values',async()=>{
 const raw='[ {"id":"a","unknown":99}, {"id":"a"} ]';
 const plan=await planBrowserImport([await backup('http://tutor.localhost:8081',[['paint','same'],['plan',raw]]),await backup('http://classroom.localhost:8081',[['paint','same']])],importEnvironment([['paint','same']]));
 assert.deepEqual(plan.preferences.local,[['plan',raw]]);assert.equal(plan.summary.matchingPreferences,1);assert.equal(plan.summary.sourceOrigins,2);
});
test('conflicting source or target preferences block the copy',async()=>{
 const a=await backup('http://tutor.localhost:8081',[['paint','a']]),b=await backup('http://classroom.localhost:8081',[['paint','b']]);
 await assert.rejects(planBrowserImport([a,b],importEnvironment([])),/Backups contain conflicting/);
 await assert.rejects(planBrowserImport([a],importEnvironment([['paint','b']])),/shared workspace has conflicting/);
});
test('browser copy rejects unrelated origins, ports, duplicate origins and invalid raw values',async()=>{
 for(const source of ['http://tutor.localhost:8080','https://tutor.localhost:8081','http://outside.example:8081','http://tutor.localhost:8081/path'])await assert.rejects(planBrowserImport([await backup(source)],importEnvironment([])),/origin does not match/);
 const a=await backup('http://tutor.localhost:8081');await assert.rejects(planBrowserImport([a,a],importEnvironment([])),/origin does not match/);
 await assert.rejects(planBrowserImport([await backup('http://tutor.localhost:8081',[['raw',null]])],importEnvironment([])),/Invalid raw/);
 await assert.rejects(planBrowserImport([a],{...importEnvironment([]),origin:'http://tutor.localhost:8081'}),/shared workspace/);
});
