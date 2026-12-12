// Runs in the disposable, network-isolated combined profile after the native
// learning defaults have been restored. The reviewed profiles remain available.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
module.exports.exerciseRouting=async({page,out,native,call,generated})=>{
 let classroomReply=false;
 const panel=page.locator('.capability-readiness');
 const refresh=async()=>{
  await panel.getByRole('button',{name:'Refresh',exact:true}).click();
  await panel.getByRole('button',{name:'Refresh',exact:true}).waitFor();
 };
 const query=async()=>page.evaluate(async()=>await (await fetch('/gateway/connections/readiness')).json());
 const routes=await query();
 const engine=id=>routes.engines.find(e=>e.engine===id);
 assert(!JSON.stringify(routes).includes('synthetic-fixture-key'));
 assert.equal(engine('tutor').routing.rows.length,18);
 assert.equal(engine('classroom').routing.rows.length,21);
 const before={tutor:await native('tutor'),classroom:await native('classroom')};
 const post=()=>page.waitForResponse(r=>new URL(r.url()).pathname==='/gateway/connections/routing'&&r.request().method()==='POST');
 const edit=async(engine,id)=>{
  const el=panel.locator('[data-assignment="'+engine+'.'+id+'"]').first();
  await el.evaluate(e=>{e.closest('details')?.setAttribute('open','')});
  await el.click({timeout:8000});
  const dialog=page.locator('dialog.routing-review');
  await dialog.waitFor({timeout:4500});return dialog;
 };
 async function pick(dialog,part){
  const options=dialog.getByRole('combobox');
  const id=await options.evaluate((el,part)=>[...el.options].find(o=>o.textContent.includes(part))?.value,part);
  assert(id,'Missing authorized model option '+part);
  await options.selectOption(id);
 }
 const save=async dialog=>{
  const result=post();
  await dialog.getByRole('button',{name:'Save assignment'}).click();
  const response=await result;
  assert.equal(response.status(),200,await response.text());
  await dialog.waitFor({state:'hidden',timeout:4000});
  const undo=panel.getByRole('button',{name:'Undo',exact:true});
  await undo.waitFor({timeout:7000});
  return async()=>{
   const saved=post();await undo.click();
   assert.equal((await saved).status(),200);
   await undo.waitFor({state:'hidden',timeout:6500});
  };
 };
 const shot=async label=>{
  await page.waitForTimeout(190);
  assert(await page.locator('.routing-review').evaluate(el=>{
   const rect=el.getBoundingClientRect();
   return rect.left>=0&&rect.top>=0&&rect.right<=innerWidth+1&&rect.bottom<=innerHeight+1&&el.scrollWidth<=el.clientWidth+1;
  }));
  await page.screenshot({path:path.join(out,'routing-'+label+'.png'),animations:'disabled'});
 };
 await refresh();
 const task='task.reading_quiz',lesson='course.content.quiz';
 for(const [name,id] of [['tutor',task],['classroom',lesson]]){
  const target=generated.find(x=>x.engine===name).id;
  const dialog=await edit(name,id);
  await pick(dialog,'Study models · study-model');
  await shot(name+'-wide');
  await page.setViewportSize({width:360,height:640});await shot(name+'-phone');
  await page.keyboard.press('Escape');
  await dialog.waitFor({state:'hidden'});
  await page.setViewportSize({width:1440,height:900});
  assert.deepEqual(await native(name),before[name]);
  const again=await edit(name,id);await pick(again,'Study models · study-model');
  const undo=await save(again);
  const updated=await native(name);
  if(name==='tutor'){
   const pin=updated.services.task.overrides.reading_quiz;
   assert.equal(pin.mode,'reference');assert.equal(pin.selection.profile_id,target);
   assert.equal(pin.selection.model_id,target);
   assert.deepEqual(updated.services.llm,before.tutor.services.llm);
   assert.deepEqual(await native('classroom'),before.classroom);
  }else{
   const slot=updated.slots.find(s=>s.slot===id);
   assert.equal(slot.assignment,target+':study-model');
   assert.equal(slot.effective.providerId,target);assert.equal(slot.effective.modelId,'study-model');
   assert.deepEqual(updated.providers,before.classroom.providers);
   // Exercise the selected provider through Classroom's real server adapter.
   // Never send a probe to a personal deployment or to a live provider.
   if(process.env.CAMUS_UI_CONTAINED==='1' && process.env.OWNER_SMOKE_USERNAME?.startsWith('synthetic-combined-')){
    const verification=await page.evaluate(async({provider,model})=>{
     const response=await fetch('/api/verify-model',{method:'POST',
      headers:{'Content-Type':'application/json'},body:JSON.stringify({provider,model})});
     const data=await response.json();
     return {status:response.status,ok:data.success,exact:data.response==='Synthetic transport verification completed.'};
    },{provider:slot.effective.providerId,model:slot.effective.modelId});
    assert.deepEqual(verification,{status:200,ok:true,exact:true});
    classroomReply=true;
    console.log('PASS Classroom saved quiz provider returned the fixture reply through its native adapter');
   }
   assert.deepEqual(await native('tutor'),before.tutor);
  }
  await undo();
  const after=await native(name);
  if(name==='tutor')assert.deepEqual(after,before.tutor);
  else {assert.deepEqual(after.slots,before.classroom.slots);assert.deepEqual(after.providers,before.classroom.providers);}
  console.log('PASS saved and reverted one native '+name+' quiz role with other choices preserved');
 }
 const old=engine('tutor').routing;
 const wrong=old.rows.find(r=>r.id===task).choices.find(c=>c.label.includes('study-model'));
 const stale=await call('/connections/routing',{engine:'tutor',id:'task.reading_guidance',version:old.version,choice:wrong.id});
 assert.equal(stale.status,409);
 assert.deepEqual(await native('tutor'),before.tutor);
 fs.writeFileSync(path.join(out,'routing-acceptance.json'),JSON.stringify({
  services:8,tasks:10,roles:21,classroomReply,taskPin:true,lessonPin:true,rejectedCrossRole:true,otherEnginePreserved:true,undo:true,cancel:true,
  providerTraffic:'isolated synthetic model fixture only',viewports:[1440,360]},null,2),{flag:'wx'});
};
