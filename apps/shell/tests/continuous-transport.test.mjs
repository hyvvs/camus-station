import test from 'node:test';
import assert from 'node:assert/strict';
import {tutorTransportUrl} from '../continuous/tutor-transport.mjs';
const origin='http://shell.localhost:18105';

test('native HTTP, WS, events and file URLs retain scope, signed query and fragment',()=>{
 for(const source of ['/api/sessions?dt_workspace=course','/ws?dt_workspace=course','/api/task-board/events?after_seq=12','/api/file-preview/pdf?source=a%2Fb.pdf#page=2','/health/ready','/files/library/','/files/library/id/download?dt_workspace=course','/files/attachments/session/id/name.pdf?dt_workspace=course','/files/outputs/video/page.html','/files/workspace-items/workspace/item/render-storage'])
  assert.equal(tutorTransportUrl(source,origin),'/native/tutor'+source);
 assert.equal(tutorTransportUrl(origin+'/api/settings?dt_workspace=',origin),origin+'/native/tutor/api/settings?dt_workspace=');
});
test('UI routes, external/signed media and relative resources are preserved byte for byte',()=>{
 for(const source of ['/chat?dt_workspace=course','/settings','/classroom','/desktop/brand/icon.svg','/native/tutor/api/settings','https://files.example/api/media?signature=a%2Fb','//files.example/api/media?signature=keep','media/cover.png','data:image/png;base64,abc'])
  assert.equal(tutorTransportUrl(source,origin),source);
});
test('similar route names do not capture another API or UI namespace',()=>{
 for(const source of ['/apiary/foo','/ws-tools','/health/readiness','/files/library-extra/id','/files/other']) assert.equal(tutorTransportUrl(source,origin),source);
 assert.equal(tutorTransportUrl('/api',origin),'/native/tutor/api');
});


test('continuous chrome and every Settings destination use the shared origin without SSO',async()=>{
 const {desktopNavigation,tutorLink,classroomLink}=await import('../lib/navigation.mjs');
 const {SETTINGS_ROUTES,settingsHref}=await import('../lib/settings.mjs');
 const config={continuousFrontend:true,deeptutor:'http://tutor.localhost:18105',openmaic:'http://classroom.localhost:18105',skillsGatewayEndpoint:true};
 const {links,tools}=desktopNavigation(config);
 assert.equal(links.home,'/');assert.equal(links.chat,'/chat');assert.equal(links.classroom,'/classroom');assert.equal(links.library,'/learning');assert.equal(links.settings,'/settings/general');
 assert.equal(classroomLink(config,'workspace'),'/workspace');assert.equal(classroomLink(config,'models'),'/classroom#models');
 for(const row of SETTINGS_ROUTES){const href=settingsHref(row,config);assert.ok(href.startsWith('/'));assert.ok(!href.includes('/gateway/auth/sso/'));assert.equal(new URL(href,origin).origin,origin);if(row.engine==='classroom')assert.ok(href.startsWith('/classroom#settings/'));}
 for(const item of tools)assert.ok(!item.href.includes('/gateway/auth/sso/'));
 assert.throws(()=>tutorLink(config,'__proto__'));assert.throws(()=>classroomLink(config,'constructor'));
 const standalone={...config,continuousFrontend:false};assert.ok(tutorLink(standalone,'chat').startsWith(config.deeptutor+'/gateway/auth/sso/start'));
});

test('every original server file namespace keeps its native transport',async()=>{
 const {readFile}=await import('node:fs/promises');
 const manifest=JSON.parse(await readFile(new URL('../../../upstream/deeptutor/deeptutor/modules/manifests/server.json',import.meta.url),'utf8'));
 const prefixes=manifest.routes.map(row=>row.options?.prefix).filter(prefix=>prefix?.startsWith('/files/'));
 assert.ok(prefixes.length>0);
 for(const prefix of prefixes){const path=prefix+'/synthetic?dt_workspace=study';assert.equal(tutorTransportUrl(path,origin),'/native/tutor'+path);}
});
