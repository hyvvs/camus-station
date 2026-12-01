import test from 'node:test';
import assert from 'node:assert/strict';
import {routeSnapshot} from '../continuous/route-snapshot.mjs';
test('each native route owns its parameters even when both retained slots use workspaceId',()=>{
 const tutor=routeSnapshot('/learning/reading/[workspaceId]','/learning/reading/tutor-reading','dt_workspace=study-one');
 const classroom=routeSnapshot('/project-workspace/[workspaceId]','/project-workspace/classroom-project','view=preview');
 assert.deepEqual(tutor,{pathname:'/learning/reading/tutor-reading',search:'dt_workspace=study-one',params:{workspaceId:'tutor-reading'}});
 assert.deepEqual(classroom.params,{workspaceId:'classroom-project'});assert.equal(tutor.params.workspaceId,'tutor-reading');
 assert.equal(routeSnapshot('/chat/[sessionId]','/classroom/course'),null);
});
test('native path decoding and nested dynamic parameter names are retained',()=>{
 assert.deepEqual(routeSnapshot('/learning/books/[bookId]/pages/[pageId]','/learning/books/a%20book/pages/page-2').params,{bookId:'a book',pageId:'page-2'});
 assert.equal(routeSnapshot('/chat/[sessionId]','/chat/invalid%xx'),null);
 assert.equal(routeSnapshot('/chat/[sessionId]','/chat/a/extra'),null);
});
