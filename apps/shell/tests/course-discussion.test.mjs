import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createRequire} from 'node:module';
import path from 'node:path';
import os from 'node:os';
import {randomUUID} from 'node:crypto';
import {courseDiscussion} from '../continuous/course-discussion.mjs';

const require=createRequire(import.meta.url);
const dispatch=require('../continuous/course-loader.cjs');
const native=readFileSync(new URL('../../../upstream/openmaic/components/chat/use-chat-sessions.ts',import.meta.url),'utf8');

test('only the pinned native discussion send is adapted',()=>{
  const text=dispatch(native);
  assert.match(text,/courseDiscussion\(requestTemplate, controller.signal\) \?\? fetch\('\/api\/chat\/pi'/);
  assert.match(text,/signal: controller.signal,\n  \}\)\);\n\n  if \(!response.ok\)/);
  assert.throws(()=>dispatch(native+' '),/Review native/);
  assert.equal(courseDiscussion({storeState:{stage:{id:'stage-1'}},config:{agentIds:['teacher']}}),null);
});

test('native roles pass only the new question and support cancellation',async()=>{
  const signal=new AbortController().signal;
  const agents=['camus-reader','camus-guide'];
  const session={config:{agentIds:agents},storeState:{stage:{id:'stage-guided',agentIds:agents},
    scenes:[{id:'scene-camus-passage-1',content:'private'}]},
    messages:[{role:'user',parts:[{type:'text',text:'earlier'}]},
      {role:'user',parts:[{type:'text',text:'Explain the claim'}]}],model:'other',history:'private'};
  let calls=0;
  const post=async(path,payload,stream,active)=>{
    calls++;
    assert.equal(active,signal);
    assert.equal(stream,true);
    assert.equal(path,'/study-context/materials/course/discuss');
    assert.deepEqual(payload,{stage:'stage-guided',agents,question:'Explain the claim'});
    return 'native stream';
  };
  assert.equal(await courseDiscussion(session,signal,post),'native stream');
  for(const change of [{config:{agentIds:['other']}},{elementReference:{}},{messages:[]},
    {messages:[{role:'user',parts:[{type:'file',url:'other'}]}]}])
    assert.throws(()=>courseDiscussion({...session,...change},signal,post));
  assert.equal(calls,1);
  assert.equal(await courseDiscussion({...session,config:{agentIds:['default-1']}},signal,post),'native stream');
  assert.equal(await courseDiscussion({...session,messages:[],config:{agentIds:agents,sessionType:'discussion',
    discussionTopic:'Explain the claim',discussionPrompt:'untrusted'}},signal,post),'native stream');
  assert.equal(calls,3);
  assert.equal(courseDiscussion({...session,storeState:{stage:{id:'ordinary'}}},signal,post),null);
});

test('isolated Classroom host uses explicit service injection and preserves the native bootstrap',()=>{
  const {prepare}=require('../scripts/prepare-classroom-identity.cjs');
  const manifest={...require('../lib/native-branding.json'),assets:[]};
  const out=path.join(os.tmpdir(),'camus-classroom-identity-'+randomUUID());
  const receipt=prepare(out,manifest,true);
  const original=readFileSync(new URL('../../../upstream/openmaic/instrumentation.ts',import.meta.url),'utf8').replace(/\r\n/g,'\n');
  const assembled=readFileSync(path.join(out,'overlay/instrumentation.ts'),'utf8');
  assert.match(assembled,/configureGenerationRunHooks\(host.hooks\)/);
  assert.match(assembled,/startGenerationRunner\(\{services:host.services\}\)/);
  assert.equal(assembled.replace(/const \{ sourceHost \} = await import[^]*?true\);/,'generationRunner = startGenerationRunner();'),original);
  for (const file of ['app/api/camus-source/route.ts','lib/camus-source-course.ts','instrumentation.ts'])
    assert.ok(receipt.overlayHashes[file]);
});
