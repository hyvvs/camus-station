const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
module.exports.exerciseConnections=async function(page,{shell,tutor,classroom},out){
 await page.goto(shell+"/settings/connections",{waitUntil:"domcontentloaded"});
 await page.locator('[data-connections-ready="true"]').waitFor();
 assert.ok(await page.getByRole("button",{name:"Continue with ChatGPT",exact:true}).isEnabled());
 const call=async(route,body)=>page.evaluate(async({route,body})=>{
  const c=await fetch("/gateway/auth/csrf");const csrf=await c.json();
  const r=await fetch("/gateway"+route,{method:"POST",headers:{"Content-Type":"application/json","X-CSRF-Token":csrf.csrfToken},body:JSON.stringify(body)});
  return {status:r.status,value:await r.json()};
 },{route,body});
 fs.writeFileSync(path.join(out,"connections-empty-1440.png"),await page.screenshot({animations:"disabled"}),{flag:"wx"});
 await page.getByRole("button",{name:"Add provider",exact:true}).click();
 await page.getByLabel("Name",{exact:true}).fill("Local learning");
 await page.getByLabel("Provider type",{exact:true}).selectOption("ollama");
 await page.getByLabel("API endpoint",{exact:true}).fill("http://model-fixture:9001/v1");
 await page.getByLabel("API key",{exact:true}).fill("synthetic-fixture-key");
 await page.getByLabel("Model IDs",{exact:true}).fill("study-model");
 await page.getByRole("button",{name:"Save provider",exact:true}).click();
 await page.getByRole("heading",{name:"Local learning",exact:true}).waitFor();
 const provider=page.locator(".connection-card").filter({has:page.getByRole("heading",{name:"Local learning",exact:true})});
 await provider.getByLabel("Learning model",{exact:true}).selectOption("study-model");
 await provider.getByRole("button",{name:"Use for learning",exact:true}).click();
 const dialog=page.getByRole("dialog");
 await dialog.getByRole("heading",{name:"Use this learning model",exact:true}).waitFor();
 assert.ok((await dialog.innerText()).includes("Tutor default: study-model"));
 assert.ok((await dialog.innerText()).includes("Classroom default: study-model"));
 fs.writeFileSync(path.join(out,"connections-review-1440.png"),await page.screenshot({animations:"disabled"}),{flag:"wx"});
 const activate=page.waitForResponse(r=>r.url().endsWith("/gateway/connections/activate"));
 await dialog.getByRole("button",{name:"Apply model",exact:true}).click();
 const response=await activate;
 if(response.status()!==200){const body=await response.json();console.error("Connections safe native result: "+body.detail);}
 assert.equal(response.status(),200);
 await page.getByRole("button",{name:"Restore previous defaults",exact:true}).waitFor();
 const state=await page.evaluate(async()=> (await fetch("/gateway/connections")).json());
 assert.ok(state.learning?.review);assert.ok(!JSON.stringify(state).includes("synthetic-fixture-key"));
 for(const width of [1440,1024,768,390,320]){
  await page.setViewportSize({width,height:width<500?844:900});await page.waitForTimeout(300);
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),"Connections fits "+width);
  fs.writeFileSync(path.join(out,"connections-"+width+".png"),await page.screenshot({animations:"disabled"}),{flag:"wx"});
 }
 await page.setViewportSize({width:1440,height:900});
 await page.evaluate(async()=>{await document.fonts.ready;await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));window.scrollTo({top:0,left:0,behavior:"instant"});});await page.waitForTimeout(500);
 await require("./check-home.cjs").sampleTextBackground(page,out,"connections");
 // Actual native APIs read back the generated defaults. This checks routing,
 // ownership and persistence, not a real provider's model quality or tool use.
 const tutorResponse=await page.goto(tutor+"/api/settings/catalog");
 const catalog=(await tutorResponse.json()).catalog;
 const bucket=catalog.services.llm,profile=bucket.profiles.find(p=>p.id===bucket.active_profile_id);
 assert.equal(profile.models.find(m=>m.id===bucket.active_model_id).model,"study-model");
 assert.equal(profile.base_url,"http://gateway:8000/internal/providers/v1");
 const classroomResponse=await page.goto(classroom+"/api/model-config");
 const view=await classroomResponse.json(),slot=view.slots.find(s=>s.slot==="llm");
 assert.ok(slot.assignment.endsWith(":study-model"));assert.equal(slot.effective.status,"assigned");
 // Exercise the native classroom's model transport through its saved provider.
 const probe=await page.evaluate(async provider=>{
  const r=await fetch("/api/provider/probe-models",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({provider})});
  return {status:r.status,body:await r.json()};
 },profile.id);
 assert.equal(probe.status,200);
 if(process.env.CONTINUOUS_NATIVE_CHECKS==="1")await require("./check-continuous-native.cjs").exerciseContinuousNative(page,{shell,tutor,classroom},out);
 if(process.env.NATIVE_CHAT_UI_CHECKS==="1")await require("./check-native-chat.cjs").exerciseNativeChat(page,{shell,tutor,classroom},out);
 if(process.env.UNIFIED_CHAT_UI_CHECKS==="1")await require("./check-unified-chat.cjs").exerciseUnifiedChat(page,{shell,tutor,classroom},out);
 await page.goto(shell+"/settings/connections",{waitUntil:"domcontentloaded"});await page.locator('[data-connections-ready="true"]').waitFor();
 const restore=page.waitForResponse(r=>r.url().endsWith("/gateway/connections/restore"));
 await page.getByRole("button",{name:"Restore previous defaults",exact:true}).click();
 assert.equal((await restore).status(),200);await page.getByText("Previous learning defaults restored.",{exact:true}).waitFor();
 await page.reload();await page.locator('[data-connections-ready="true"]').waitFor();
 assert.equal(await page.getByRole("button",{name:"Restore previous defaults",exact:true}).count(),0);
 assert.equal(await page.evaluate(async()=> (await(await fetch("/gateway/connections")).json()).learning),null);
 await page.locator(".connection-native-options").getByRole("link",{name:"Classroom model roles",exact:true}).click();
 await page.locator('[data-merge-slot="settings-navigation"][data-settings-engine="classroom"][data-settings-active="course-models"]').waitFor();
 await page.locator('[data-settings-id="classroom-course-models"][aria-current="page"]').waitFor();
 assert.equal(new URL(page.url()).hash,"#settings/course-models");
 console.log("PASS Connections: saved private provider, reviewed two-engine apply/readback, real model catalogue transport, restore/reload, five sizes, native advanced-model destination");
};
