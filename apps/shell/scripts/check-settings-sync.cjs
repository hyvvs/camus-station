const {waitForNativeState} = require('./native-state-wait.cjs');
// Real production UI + original native settings; disposable synthetic owner only.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
module.exports.exerciseSettingsSync=async({page,out,call,dock,at,conversationPath})=>{
 const api=(route,method='GET',body)=>page.evaluate(async({route,method,body})=>{const r=await fetch(route,{method,headers:body?{'Content-Type':'application/json'}:{},body:body?JSON.stringify(body):undefined});return {status:r.status,value:await r.json()};},{route,method,body});
 const native=async engine=>{const r=await api(engine==='tutor'?'/native/tutor/api/settings/catalog?dt_workspace=':'/api/model-config');assert.equal(r.status,200);return engine==='tutor'?r.value.catalog:r.value;};
 const defaults=(v,e)=>e==='tutor'?{profile:v.services.llm.active_profile_id,model:v.services.llm.active_model_id}:v.slots.find(s=>s.slot==='llm').assignment;
 const get=async()=>{const r=await api('/gateway/connections');assert.equal(r.status,200);return r.value;};
 const refresh=async()=>{const read=page.waitForResponse(r=>new URL(r.url()).pathname==='/gateway/connections'&&r.request().method()==='GET');await page.evaluate(()=>window.dispatchEvent(new Event('focus')));assert.equal((await read).status(),200);};
 const open=async()=>{await page.locator('.account-button[href$="/settings/connections"]').click();await at('/settings/connections','shell');await page.locator('[data-connections-ready="true"]').waitFor();};
 await open();const baseline=await get(),original={tutor:await native('tutor'),classroom:await native('classroom')};
 await page.getByRole('button',{name:'Add provider',exact:true}).click();await page.getByLabel('Name',{exact:true}).fill('Study models');await page.getByLabel('Provider type',{exact:true}).selectOption('ollama');await page.getByLabel('API endpoint',{exact:true}).fill('http://model-fixture:9001/v1');await page.getByLabel('API key',{exact:true}).fill('synthetic-fixture-key');await page.getByLabel('Model IDs',{exact:true}).fill('study-model');await page.getByRole('button',{name:'Save provider',exact:true}).click();
 const card=()=>page.locator('.connection-card').filter({has:page.getByRole('heading',{name:'Study models',exact:true})});
 await card().getByLabel('Learning model',{exact:true}).selectOption('study-model');
 const select=async engines=>{for(const [e,label] of [['tutor','Chat'],['classroom','Classroom']])await card().getByRole('checkbox',{name:label,exact:true}).setChecked(engines.includes(e));};
 await select([]);assert.equal(await card().getByRole('button',{name:'Use for learning',exact:true}).isDisabled(),true);
 const generated=[];
 const review=async engine=>{await select([engine]);await card().getByRole('button',{name:'Use for learning',exact:true}).click();const dialog=page.getByRole('dialog');await dialog.waitFor();assert.deepEqual(await dialog.locator('li').allTextContents(),[(engine==='tutor'?'Chat':'Classroom')+' default: study-model']);return dialog;};
 const apply=async engine=>{const dialog=await review(engine);const response=page.waitForResponse(r=>new URL(r.url()).pathname==='/gateway/connections/activate');await dialog.getByRole('button',{name:'Apply model',exact:true}).click();const result=await response;assert.equal(result.status(),200);const v=await result.json();await page.locator('[data-learning-review="'+v.review+'"]').waitFor();return v.review;};
 const restore=async id=>{const response=page.waitForResponse(r=>new URL(r.url()).pathname==='/gateway/connections/restore');await page.locator('[data-learning-review="'+id+'"]').getByRole('button',{name:'Restore previous defaults',exact:true}).click();assert.equal((await response).status(),200);await page.locator('[data-learning-review="'+id+'"]').waitFor({state:'hidden'});};
 for(const engine of ['tutor','classroom']){
  console.log('SETTINGS checking scoped native '+engine+' defaults');
  const other=engine==='tutor'?'classroom':'tutor',before=await native(engine),untouched=await native(other);
  const cancelled=await review(engine);await cancelled.getByRole('button',{name:'Cancel',exact:true}).click();await cancelled.waitFor({state:'hidden'});await page.waitForFunction(()=>document.activeElement?.textContent==='Use for learning'&&document.activeElement.closest('article')?.textContent.includes('Study models'));assert.equal(await card().getByRole('button',{name:'Use for learning',exact:true}).evaluate(e=>e===document.activeElement),true);assert.deepEqual(await native(engine),before);assert.deepEqual(await native(other),untouched);
  console.log('SETTINGS cancelled review preserves config and focus');
  const first=await apply(engine),selected=await native(engine),id=engine==='tutor'?defaults(selected,engine).profile:defaults(selected,engine).split(':')[0];
  generated.push({engine,id});assert.notDeepEqual(defaults(selected,engine),defaults(before,engine));assert.deepEqual(await native(other),untouched);
  if(engine==='tutor'){
   assert.deepEqual(Object.fromEntries(Object.entries(selected.services).filter(([k])=>k!=='llm')),Object.fromEntries(Object.entries(before.services).filter(([k])=>k!=='llm')));
   const profile=structuredClone(selected.services.llm.profiles.find(p=>p.id===id));profile.extra_headers={...profile.extra_headers,'X-Study-Option':'retain'};profile.models.push({id:'extra-study-model',model:'native-extra',name:'Additional native model'});
   assert.equal((await api('/native/tutor/api/settings/apply/provider?dt_workspace=','POST',{service:'llm',profile,active_model_id:id,activate:true})).status,200);
  }else{
   const choices=v=>v.slots.filter(s=>s.slot!=='llm').map(({effective,...choice})=>choice);assert.deepEqual(choices(selected),choices(before));
   const provider=selected.providers.find(p=>p.id===id);
   assert.equal((await api('/api/model-config','PUT',{revision:selected.revision,change:{kind:'provider',id,preset:provider.preset,models:[...provider.models,'native-extra'],modelContextWindows:{'native-extra':8192}}})).status,200);
  }
  console.log('SETTINGS applied scope and original native options saved');
  const custom=await native(engine),profileOf=v=>engine==='tutor'?v.services.llm.profiles.find(p=>p.id===id):v.providers.find(p=>p.id===id),retained=profileOf(custom);
  const setBefore=async()=>engine==='tutor'?api('/native/tutor/api/settings/apply/registry?dt_workspace=','POST',{kind:'default',service:'llm',profile_id:defaults(before,engine).profile,model_id:defaults(before,engine).model}):api('/api/model-config','PUT',{revision:(await native(engine)).revision,change:{kind:'slots',set:{llm:defaults(before,engine)}}});
  assert.equal((await setBefore()).status,200);
  const second=await apply(engine);assert.deepEqual(profileOf(await native(engine)),retained);assert.deepEqual(await native(other),untouched);
  const old=page.locator('[data-learning-review="'+first+'"]');assert.equal(await old.getByRole('button',{name:'Restore previous defaults',exact:true}).isDisabled(),true);assert.equal((await call('/connections/restore',{review:first})).status,409);
  const readback=await native(engine);assert.equal((await call('/connections/activate',{review:second})).status,200);assert.deepEqual(await native(engine),readback);
  assert.equal((await setBefore()).status,200);const drifted=await native(engine);const stale=await call('/connections/activate',{review:second});assert.equal(stale.status,409);assert.equal(stale.value.code,'native_drift');assert.deepEqual(await native(engine),drifted);
  // Reapply through a new review, then restore in explicit reverse order.
  const third=await apply(engine);assert.deepEqual(profileOf(await native(engine)),retained);await restore(third);await restore(second);await restore(first);
  assert.deepEqual(defaults(await native(engine),engine),defaults(before,engine));assert.deepEqual(await native(other),untouched);
 }
 await require('./check-routing.cjs').exerciseRouting({page,out,native,call,generated});
 const learningValue=({revision,...value})=>value;assert.deepEqual(learningValue((await get()).learning),learningValue(baseline.learning));
 await select(['tutor','classroom']);
 for(const [width,height] of [[1440,900],[1024,768],[768,1024],[390,844],[320,760]]){
  await page.setViewportSize({width,height});await card().scrollIntoViewIfNeeded();
  assert.equal(await card().evaluate(e=>e.scrollWidth<=e.clientWidth+1),true,'Provider controls fit '+width);
  await page.screenshot({path:path.join(out,'settings-targets-'+width+'x'+height+'.png'),animations:'disabled'});
  const dialog=await review('tutor');assert.equal(await dialog.evaluate(e=>{const r=e.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth+1&&e.scrollWidth<=e.clientWidth+1;}),true,'Review fits '+width);await dialog.getByRole('button',{name:'Cancel',exact:true}).click();
 }
 await page.setViewportSize({width:1440,height:900});
 const themes=require('../lib/themes.json'),choose=id=>require('./settings-nav.cjs').chooseSetting(page,id),{normalizeAppearance}=await import('../lib/desktop.mjs'),originalTheme=normalizeAppearance((await api('/gateway/desktop')).value.appearance).theme;
 const pick=async id=>{await dock('Settings').click();await at('/settings/general','tutor');await choose('tutor-appearance');await at('/settings/appearance','tutor');const theme=themes.find(t=>t.id===id);await page.locator('[data-appearance-panel]').getByRole('button',{name:theme.name+' '+theme.detail,exact:true}).click();await waitForNativeState(page,async id=>((await(await fetch('/gateway/desktop')).json()).appearance?.theme||'graphite')===id,id);await open();await card().getByLabel('Learning model',{exact:true}).selectOption('study-model');await select(['tutor','classroom']);await card().scrollIntoViewIfNeeded();};
 for(const id of ['graphite','snow','cream']){await pick(id);await page.screenshot({path:path.join(out,'settings-targets-'+id+'-1440x900.png'),animations:'disabled'});await require('./check-home.cjs').sampleTextBackground(page,out,'settings-targets-'+id);}
 await pick(originalTheme);
 const provider=(await get()).providers.find(p=>p.name==='Study models');assert.equal((await call('/connections/providers/delete',{id:provider.id,revision:provider.revision})).status,200);await refresh();
 assert.deepEqual(defaults(await native('tutor'),'tutor'),defaults(original.tutor,'tutor'));assert.deepEqual(defaults(await native('classroom'),'classroom'),defaults(original.classroom,'classroom'));
 // Remove only test-created profiles through original native APIs. Restoring
 // defaults intentionally retains profiles/options; it does not delete them.
 for(const {engine,id} of generated){const v=await native(engine);const result=engine==='tutor'?await api('/native/tutor/api/settings/apply/service?dt_workspace=','POST',{service:'llm',config:{...v.services.llm,profiles:v.services.llm.profiles.filter(p=>p.id!==id)}}):await api('/api/model-config','PUT',{revision:v.revision,change:{kind:'remove-provider',id}});assert.equal(result.status,200);}
 await dock('Chat').click();await at(conversationPath,'tutor');
 fs.writeFileSync(path.join(out,'settings-sync-acceptance.json'),JSON.stringify({explicitTargets:['Chat','Classroom','neither-disabled'],cancelAndFocusReturn:true,unselectedEngineByteEquivalent:true,unrelatedServicesAndRolesRetained:true,generatedProfileHeadersAndModelsRetained:true,generatedProviderModelsAndContextWindowsRetained:true,olderRestoreDisabledAndDenied:true,appliedChoiceReverified:true,nativeDriftRejectedWithoutConfigChange:true,reverseRestoreLearningAndNativeDefaults:true,explicitNativeFixtureCleanup:true,viewports:[1440,1024,768,390,320],realModelTurnsForSettings:0,limit:'Scoped learning defaults only; complete canonical service/role writes, native transport secret-only edits, last-check/POST race on unrevisioned Tutor API, full provider lifecycle and configured capability operations remain.'},null,2),{flag:'wx'});
 console.log('PASS production Settings scopes/cancel/focus/actual writes and readback/options/drift/idempotence/restore; both native engines, five widths, zero real model turns');
};
