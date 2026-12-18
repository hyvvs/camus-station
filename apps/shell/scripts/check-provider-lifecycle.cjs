// Runs only against the ephemeral, internal combined acceptance stack.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

exports.exercise = async ({page, out, call}) => {
  assert.equal(process.env.CAMUS_UI_CONTAINED, '1');
  assert.match(process.env.OWNER_SMOKE_USERNAME, /^synthetic-combined-/);
  const proof = [];
  function pass(message) {
    console.log('PASS ' + message);
    proof.push(message);
  }
  async function api(route, method = 'GET', body, expected = 200, headers = {}) {
    const result = await page.evaluate(async ({route,method,body,headers}) => {
      const r = await fetch(route, {method, headers: body && {'Content-Type': 'application/json',...headers},
                                    body: JSON.stringify(body)});
      return {status:r.status, value:await r.json().catch(() => null)};
    }, {route,method,body,headers});
    assert.equal(result.status, expected, method + ' ' + route.split('?')[0] + ' returned ' + result.status);
    return result.value;
  }
  async function edit(route, data, expected = 200) {
    const result = await call('/connections/' + route, data);
    if (result.status !== expected) console.log('Unexpected result',route,result.status,result.value.code);
    assert.equal(result.status, expected, route + ' returned ' + result.status + ' ' + result.value.code);
    return result.value;
  }
  const register = (name,apiKey) => edit('providers', {
    revision:0,name,apiKey,kind:'ollama',endpoint:'http://model-fixture:9001/v1',
    models:['study-model'],capabilities:['chat']
  });
  const primary = await register('Primary','synthetic-fixture-key');
  const alternate = await register('Alternate','synthetic-alternate-key');
  const preview = p => edit('preview', {provider:p.id,model:'study-model',targets:['tutor','classroom']});
  const apply = async p => {
    const {review} = await preview(p);
    await edit('activate',{review});
    return review;
  };
  const tutor = '/native/tutor/api';
  const active = async () => (await api(tutor + '/settings/llm-options')).active;
  const config = () => api('/api/model-config');
  const route = async engine => (await api('/gateway/connections/readiness')).engines
    .find(item => item.engine === engine).routing;
  const pin = async (engine,id,provider) => {
    const {version,rows} = await route(engine);
    const choice = rows.find(row=>row.id === id).choices.find(c=>c.label.includes(provider+' · study-model'));
    assert(choice, 'Missing role choice for ' + id);
    return {engine,id,version,choice:choice.id};
  };
  async function checkClassroomDefaults() {
    const {slots} = await config();
    const root = slots.find(s=>s.slot==='llm');
    const text = slots.filter(s=>s.capability==='chat');
    assert.equal(text.length,14);
    for (const slot of text) {
      assert.equal(slot.effective.providerId,root.effective.providerId,slot.slot);
      assert.equal(slot.effective.modelId,'study-model',slot.slot);
    }
    return root.assignment;
  }
  const first = await apply(primary);
  const a = await active();
  const base = await checkClassroomDefaults();
  const channel = {enabled:false,token:'123456:synthetic-local-channel-token'};
  const partner = await api(tutor+'/partners','POST',{
    name:'Lifecycle companion',description:'Isolated provider checks',
    soul:{source:'custom',content:'# Synthetic companion\n\nExplain with examples.'},
    start:false,llm_selection:a,channels:{telegram:channel},enabled_tools:[],builtin_tools:[],mcp_tools:[]
  });
  const url = tutor+'/partners/'+partner.partner_id;
  const saved = () => api(url+'?include_secrets=true');
  const before = await saved();
  assert.equal(before.channels.telegram.token, channel.token);
  const ask = marker => api(url+'/chat','POST',{content:'CAMUS_PROVIDER_TURN '+marker});
  const turn = async (label, marker = proof.length) => {
    const reply = await ask(marker);
    assert.equal(reply.content,'Selected '+label);
  };
  const quiz = (marker, status = 200) => api('/api/quiz-grade','POST',{
    question:'CAMUS_PROVIDER_GRADE '+marker,userAnswer:'Synthetic answer',points:3,language:'en'
  }, status);
  const grade = async (label, marker = '') => {
    const r = await quiz(marker);
    assert.equal(r.score,3);
    assert.equal(r.comment,'Selected '+label);
  };
  await turn('primary');
  await grade('primary');
  pass('Saved Partner and Classroom quiz reach primary through the native adapters');
  const refusal = await quiz('REFUSE',500);
  assert.equal(refusal.score,undefined);
  const denied = await ask('REFUSE');
  assert.match(denied.content,/failed|unauthorized|rejected|401|invalid/i);
  await turn('primary');
  await grade('primary');
  pass('Both native workflows recover after a provider rejection without editing the saved connection');

  // Change defaults only once both requests have reached the original provider.
  // Never rely on machine speed or race the test stack's startup.
  const held = Promise.allSettled([turn('primary','HOLD'),grade('primary','HOLD')]);
  const expected = ['grade:primary','partner:primary'];
  let second;
  try {
    const deadline = Date.now()+15000;
    let arrivals;
    do {
      arrivals=JSON.parse((await quiz('STATUS')).comment);
      if (arrivals.length>=expected.length) break;
      await page.waitForTimeout(100);
    } while (Date.now()<deadline);
    assert.deepEqual(arrivals,expected);
    second = await apply(alternate);
  } finally {
    const released = await quiz('RELEASE');
    assert.deepEqual(JSON.parse(released.comment),expected);
  }
  const outcomes = await held;
  for (const result of outcomes) if(result.status==='rejected') throw result.reason;
  assert.deepEqual(JSON.parse((await quiz('STATUS')).comment),expected);
  pass('In-flight Partner and Classroom requests finish on the original connection exactly once');
  const b = await active();
  assert.notDeepEqual(a,b);
  assert.notEqual(await checkClassroomDefaults(),base);
  pass('All 14 Classroom text roles follow the shared default with identical model names');
  await turn('primary');
  await grade('alternate');
  pass('Switching both defaults preserves the explicit Partner and changes inherited Classroom grading');

  // The advanced Chat editor saves to the native registry while the shared
  // Settings view is open. An old choice or undo must not replace its work.
  const classroomBefore = (await config()).slots;
  const quizTask = 'task.reading_quiz';
  const taskChoice = async task => api(tutor+'/settings/apply/registry','POST',{
    kind:'task_choice', task:{task_kind:'reading_quiz', ...task}
  });
  const taskSettings = async () => (await api(tutor+'/settings/catalog')).catalog.services.task;
  const initialTask = await taskSettings();
  assert.ok(!initialTask.overrides?.reading_quiz);
  const guarded = tutor+'/settings/camus/apply/registry';
  const mutation = {kind:'task_choice',task:{task_kind:'reading_quiz',mode:'reference',selection:a}};
  await api(guarded,'POST',mutation,422);
  await api(guarded,'POST',mutation,412,{'If-Match':'"'+ '0'.repeat(64) +'"'});
  assert.deepEqual(await taskSettings(),initialTask);
  pass('Chat requires a current review on guarded writes and preserves the prior task on rejection');
  const oldChoice = await pin('tutor',quizTask,'Primary');
  await taskChoice({mode:'reference',selection:b});
  const nativeTask = await taskSettings();
  assert.deepEqual(nativeTask.overrides.reading_quiz.selection,b);
  assert.equal((await edit('routing',oldChoice,409)).code,'native_conflict');
  assert.deepEqual(await taskSettings(),nativeTask);
  const savedChoice = await edit('routing',await pin('tutor',quizTask,'Primary'));
  assert.ok(savedChoice.undo);
  assert.deepEqual((await taskSettings()).overrides.reading_quiz.selection,a);
  await taskChoice({mode:'inherit'});
  const inherited = await taskSettings();
  assert.equal(inherited.overrides.reading_quiz.mode,'inherit');
  const staleUndo = await edit('routing',{engine:'tutor',id:quizTask,
    version:savedChoice.version,undo:savedChoice.undo},409);
  assert.equal(staleUndo.code,'native_conflict');
  assert.deepEqual(await taskSettings(),inherited);
  await taskChoice({mode:'global'});
  assert.deepEqual(await taskSettings(),initialTask);
  assert.deepEqual(await active(),b);
  assert.deepEqual((await config()).slots,classroomBefore);
  pass('Advanced Chat task edits survive stale shared save and undo and restore cleanly');

  const choices = await Promise.all(['Primary','Alternate'].map(name=>pin('tutor',quizTask,name)));
  assert.equal(choices[0].version,choices[1].version);
  const attempts = await Promise.all(choices.map(change=>call('/connections/routing',change)));
  assert.deepEqual(attempts.map(r=>r.status).sort(),[200,409]);
  const conflict = attempts.find(r=>r.status===409);
  assert.ok(['settings_busy','native_conflict'].includes(conflict.value.code));
  const winner = attempts.findIndex(r=>r.status===200);
  assert.deepEqual((await taskSettings()).overrides.reading_quiz.selection,[a,b][winner]);
  const {version,undo} = attempts[winner].value;
  await edit('routing',{engine:'tutor',id:quizTask,version,undo});
  assert.deepEqual(await taskSettings(),initialTask);
  assert.deepEqual((await config()).slots,classroomBefore);
  pass('Concurrent shared task saves accept one choice, reject the other and undo the winner');

  const staleTask = await pin('tutor','task.reading_quiz','Primary');
  const staleRole = await pin('classroom','classroom','Primary');
  const assigned = await edit('routing', staleRole);
  await grade('primary');
  assert.equal((await config()).slots.find(s=>s.slot==='classroom').assignment,base);
  await edit('routing', staleRole,409);
  const original = await config();
  const other = await api('/api/model-config','PUT',{revision:original.revision,
    change:{kind:'slots',set:{'course.content.quiz':base}}});
  await edit('routing',{engine:'classroom',id:'classroom',version:assigned.version,undo:assigned.undo},409);
  assert.deepEqual((await config()).slots,other.slots);
  await grade('primary');
  pass('Classroom override controls real grading and a stale editor and undo cannot overwrite a newer slot');
  const {hasKey, ...editable} = primary;
  const pending = await preview(primary);
  const changed = await edit('providers',{...editable,models:['new-model']});
  await edit('providers',editable,409);
  const rejected = await edit('activate',{review:pending.review},400);
  assert.equal(rejected.code,'model_unavailable');
  await edit('routing',staleTask,409);
  await edit('providers/delete',{id:primary.id,revision:changed.revision},409);
  const disconnected = await api('/gateway/connections/readiness');
  const role = disconnected.engines.find(e=>e.engine==='classroom').rows.find(r=>r.id==='classroom');
  assert.equal(role.status,'needs_setup');
  await api('/api/quiz-grade','POST',{
    question:'CAMUS_PROVIDER_GRADE',userAnswer:'Synthetic answer',points:3,language:'en'
  },500);
  const stopped = await api(url+'/chat','POST',{content:'CAMUS_PROVIDER_TURN removed'});
  assert(!stopped.content.includes('Selected '));
  assert.match(stopped.content,/failed|removed|unavailable/i);
  pass('Removed model stops pinned grading and Partner turns without silent fallback');
  await api(url,'PATCH',{backup_llm_selection:b});
  await turn('alternate');
  pass('Stale connection and task edits refused, explicitly saved Partner backup used after removal');
  const restored = await edit('providers',{...editable,revision:changed.revision});
  assert.equal(restored.hasKey,true);
  await turn('primary');
  await grade('primary');
  await api(url+'/stop','POST',{});
  await api(url,'PATCH',{llm_selection:b,backup_llm_selection:a});
  await turn('alternate');
  const current = await saved();
  assert.deepEqual(current.llm_selection,b);
  assert.deepEqual(current.backup_llm_selection,a);
  for (const key of ['channels','enabled_tools','builtin_tools','mcp_tools','workspace_id','soul'])
    assert.deepEqual(current[key],before[key],key);
  pass('Restored primary, saved model switch, stop and restart preserve disabled channel, tools and workspace');
  await edit('restore',{review:second});
  assert.deepEqual(await active(),a);
  await turn('alternate');
  await grade('primary');
  const previous = await config();
  const blocked = await edit('restore',{review:first},409);
  assert.equal(blocked.code,'native_conflict');
  assert.deepEqual((await config()).slots,previous.slots);
  assert.deepEqual(await active(),a);
  await turn('alternate');
  pass('Restoring a previous model works and unsafe empty restore keeps both engines unchanged');
  // Change only a provider secret. The native public catalog must remain
  // identical while a review, saved choice and undo all become stale.
  const keyChange = key => api(tutor+'/settings/apply/provider','POST',{
    service:'embedding',activate:true,active_model_id:'notes-vector',
    profile:{id:'notes-provider',name:'Offline embedding',binding:'openai',api_key:key,
      base_url:'http://model-fixture:9001/v1/embeddings',
      models:[{id:'notes-vector',name:'Notes vector',model:'notes-embedding',dimension:32}]}
  });
  await keyChange('synthetic-fixture-key');
  const heldTask = await edit('routing',await pin('tutor',quizTask,'Primary'));
  assert.ok(heldTask.undo);
  const oldTask = await pin('tutor',quizTask,'Alternate');
  const heldDefault = await preview(alternate);
  const catalogBefore = await api(tutor+'/settings/catalog');
  await keyChange('synthetic-alternate-key');
  assert.deepEqual(await api(tutor+'/settings/catalog'),catalogBefore);
  assert.equal((await edit('activate',{review:heldDefault.review},409)).code,'native_conflict');
  await edit('routing',oldTask,409);
  await edit('routing',{engine:'tutor',id:quizTask,version:heldTask.version,undo:heldTask.undo},409);
  assert.deepEqual(await api(tutor+'/settings/catalog'),catalogBefore);
  await edit('routing',await pin('tutor',quizTask,'Alternate'));
  await taskChoice({mode:'global'});
  pass('Chat key rotation invalidates pending defaults, choices and undo without disclosing the key');

  const setKey = async key => api('/api/model-config','PUT',{revision:(await config()).revision,
    change:{kind:'provider',id:'offline-review',preset:'openai-compatible',
      baseUrl:'http://model-fixture:9001/v1',apiKey:key,models:['study-model']}});
  const firstKey = await setKey('synthetic-fixture-key');
  const oldRole = await pin('classroom','classroom','Alternate');
  const newKey = await setKey('synthetic-alternate-key');
  assert.notEqual(newKey.revision,firstKey.revision);
  await edit('routing',oldRole,409);
  assert.deepEqual((await config()).slots,firstKey.slots);
  await api('/api/model-config','PUT',{revision:newKey.revision,
    change:{kind:'remove-provider',id:'offline-review'}});
  pass('Classroom key rotation invalidates a reviewed role without changing any slot');
  fs.writeFileSync(path.join(out,'provider-lifecycle.json'), JSON.stringify({proof,liveDelivery:false},null,2),{flag:'wx'});
};
