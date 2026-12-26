import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readinessCell,readinessRows,roleName} from '../lib/capability-readiness.mjs';
import {SETTINGS_ROUTES} from '../lib/settings.mjs';
test('native unavailable or malformed values never look configured',()=>{
 assert.equal(readinessCell({status:'forbidden',rows:[{id:'llm',status:'configured'}]},'llm').status,'forbidden');
 assert.equal(readinessCell({status:'available',rows:[{id:'llm',status:'surprise'}]},'llm').status,'unavailable');
 assert.equal(readinessCell({status:'available',rows:[]},'llm').status,'unavailable');
});
test('one capability view retains original independent choices',()=>{
 const report={engines:[{engine:'tutor',status:'available',rows:[{id:'llm',status:'needs_reconnect'}]},{engine:'classroom',status:'available',rows:[{id:'classroom',status:'configured',inheritedFrom:'course.content'},{id:'asr',status:'browser'}]}]};
 const before=JSON.stringify(report);const rows=readinessRows(report);
 assert.equal(rows[0].tutor.status,'needs_reconnect');assert.equal(rows[0].classroom.status,'configured');
 assert.equal(rows[0].classroom.inheritedFrom,'course.content');assert.equal(rows.find(r=>r.label==='Speech input').classroom.status,'browser');
 assert.equal(JSON.stringify(report),before);assert.equal(roleName('future.original.role'),'future.original.role');
});
test('status links use existing coherent settings registry',()=>{
 const ids=new Set(SETTINGS_ROUTES.map(r=>r.id));
 for(const id of ['tutor-llm','tutor-task-models','tutor-embedding','tutor-search','tutor-voice','tutor-multimodal','classroom-course-models','classroom-tts','classroom-asr','classroom-image','classroom-video','classroom-web-fetch','classroom-web-search','classroom-pdf'])assert.ok(ids.has(id),id);
});

test('native background-task inheritance stays explicit without losing per-task choices',()=>{
 const row=readinessCell({status:'available',rows:[{id:'task',status:'follows_chat',taskOverrides:2}]},'task');
 assert.equal(row.status,'follows_chat');assert.equal(row.taskOverrides,2);
});
