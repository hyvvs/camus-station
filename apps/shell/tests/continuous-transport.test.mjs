import test from 'node:test';
import assert from 'node:assert/strict';
import {tutorTransportUrl} from '../continuous/tutor-transport.mjs';
const origin='http://shell.localhost:18105';

test('native HTTP, WS, events and file URLs retain scope, signed query and fragment',()=>{
 for(const source of ['/api/sessions?dt_workspace=course','/ws?dt_workspace=course','/api/task-board/events?after_seq=12','/api/file-preview/pdf?source=a%2Fb.pdf#page=2','/health/ready'])
  assert.equal(tutorTransportUrl(source,origin),'/native/tutor'+source);
 assert.equal(tutorTransportUrl(origin+'/api/settings?dt_workspace=',origin),origin+'/native/tutor/api/settings?dt_workspace=');
});
test('UI routes, external/signed media and relative resources are preserved byte for byte',()=>{
 for(const source of ['/chat?dt_workspace=course','/settings','/classroom','/desktop/brand/icon.svg','/native/tutor/api/settings','https://files.example/api/media?signature=a%2Fb','//files.example/api/media?signature=keep','media/cover.png','data:image/png;base64,abc'])
  assert.equal(tutorTransportUrl(source,origin),source);
});
test('similar route names do not capture another API or UI namespace',()=>{
 for(const source of ['/apiary/foo','/ws-tools','/health/readiness']) assert.equal(tutorTransportUrl(source,origin),source);
 assert.equal(tutorTransportUrl('/api',origin),'/native/tutor/api');
});
