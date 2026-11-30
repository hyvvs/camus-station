// Production acceptance against disposable native owners only; never owner credentials.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const routes=require("../lib/settings-routes.json");
module.exports.exerciseSettings=async(page,{shell,tutor,classroom},out)=>{
 assert.equal(shell,"http://shell.localhost:18105");
 const errors=[],coverage=[],metrics=[],apiErrors=[];page.on("pageerror",e=>errors.push(e.name));
 const auditResponse=r=>{const u=new URL(r.url());if(u.pathname.startsWith("/api/") && r.status()>=400)apiErrors.push({path:u.pathname,status:r.status(),at:new URL(page.url()).pathname});};page.on("response",auditResponse);
 const nav=()=>page.locator('[data-camus-settings-nav]:visible');
 const pick=id=>nav().locator('[data-settings-id="'+id+'"]');
 const choose=id=>require("./settings-nav.cjs").chooseSetting(page,id);
 const ready=async()=>{await page.locator('html[data-merge-desktop-ready="true"]').waitFor();await nav().waitFor();};
 const nativeActive=async(engine,key)=>{await page.locator('[data-merge-slot="settings-navigation"][data-settings-engine="'+engine+'"][data-settings-active="'+key+'"]').waitFor();await ready();};
 if(process.env.SETTINGS_THEME_ONLY==="1")return require("./check-settings-themes.cjs").exerciseSettingsThemes(page,{shell,tutor,classroom},out);
 await page.setViewportSize({width:1440,height:900});
 await page.goto(shell+"/settings",{waitUntil:"domcontentloaded"});await nativeActive("tutor","general");
 assert.equal(new URL(page.url()).origin,tutor);assert.equal(await nav().count(),1);
 assert.ok(await nav().locator("a:visible").count()<=8,"Initial navigation is compact, with the active category open");
 const category=nav().locator('[data-settings-group="AI connections"] .settings-group-toggle');
 await category.focus();await category.press("Enter");assert.equal(await category.getAttribute("aria-expanded"),"true");await category.press("Space");assert.equal(await category.getAttribute("aria-expanded"),"false");

 assert.ok(!(await page.locator("[data-settings-shell] main").innerText()).includes("Make DeepTutor feel at home"));
 await page.waitForFunction(()=>JSON.parse(document.querySelector('[data-merge-slot="settings-navigation"][data-settings-engine="tutor"]').dataset.settingsAvailable).includes("agent-claude-code"));
 await nav().getByRole("textbox",{name:"Search all settings"}).fill("语音");await pick("tutor-voice").waitFor({state:"visible"});await nav().getByRole("button",{name:"Clear settings search",exact:true}).click();
 const allowed=JSON.parse(await page.locator('[data-merge-slot="settings-navigation"][data-settings-engine="tutor"]').getAttribute("data-settings-available"));
 for(const row of routes.filter(r=>r.engine==="tutor" && allowed.includes(r.section))){
  console.log("SETTINGS native page "+row.section);
  await choose(row.id);await nativeActive("tutor",row.section);
  assert.equal(await pick(row.id).getAttribute("aria-current"),"page");
  await page.locator('[data-settings-page="'+row.section+'"]').getByRole("heading").first().waitFor({state:"visible"});
  if(row.section==="progress"){
   await page.getByText("No learning activity yet",{exact:true}).waitFor();
   const records=await page.evaluate(async()=>{const r=await fetch("/api/mastery-paths/reading/records");return {status:r.status,body:await r.json()};});
   assert.equal(records.status,200);assert.deepEqual(records.body,{progress:[],activities:[]});
  }
  coverage.push({engine:"tutor",section:row.section,path:new URL(page.url()).pathname});
 }
 await choose("tutor-memory");await nativeActive("tutor","memory");
 const budget=page.locator('[data-settings-page="memory"]').getByRole("spinbutton").first();
 const memoryBefore=await budget.inputValue(),memoryChanged=String(Number(memoryBefore)===31?32:31);
 const applyMemory=async()=>{const response=page.waitForResponse(r=>new URL(r.url()).pathname==="/api/memory/settings" && r.request().method()==="PUT");await page.getByRole("button",{name:"Apply changes",exact:true}).click();assert.equal((await response).status(),200);await page.getByRole("button",{name:"Apply changes",exact:true}).waitFor({state:"hidden"});};
 await budget.fill(memoryChanged);await applyMemory();await page.reload();await nativeActive("tutor","memory");assert.equal(await budget.inputValue(),memoryChanged);
 await budget.fill(memoryBefore);await applyMemory();await page.reload();await nativeActive("tutor","memory");assert.equal(await budget.inputValue(),memoryBefore);
 console.log("PASS actual Memory UI change/apply/native readback/reload and restore");
 const applyExtension=async endpoint=>{const response=page.waitForResponse(r=>new URL(r.url()).pathname===endpoint && r.request().method()==="PUT");await page.getByRole("button",{name:"Apply changes",exact:true}).click();assert.equal((await response).status(),200);await page.getByRole("button",{name:"Apply changes",exact:true}).waitFor({state:"hidden"});};
 await choose("tutor-video-learning");await nativeActive("tutor","video-learning");
 const transcript=page.locator('[data-settings-page="video-learning"]').getByRole("combobox"),transcriptBefore=await transcript.inputValue();
 const transcriptChanged=transcriptBefore==="none"?"youtube_transcript_api":"none";
 await transcript.selectOption(transcriptChanged);await applyExtension("/api/settings/video-learning");await page.reload();await nativeActive("tutor","video-learning");assert.equal(await transcript.inputValue(),transcriptChanged);
 await transcript.selectOption(transcriptBefore);await applyExtension("/api/settings/video-learning");await page.reload();await nativeActive("tutor","video-learning");assert.equal(await transcript.inputValue(),transcriptBefore);
 await choose("tutor-knowledge");await nativeActive("tutor","knowledge");
 const parserState=()=>page.evaluate(async()=>{const r=await fetch("/api/settings/document-parsing");return {status:r.status,body:await r.json()};});
 const parserBefore=await parserState();assert.equal(parserBefore.status,200);
 const parserChanged=parserBefore.body.engine==="text_only"?"mineru":"text_only";
 const engineButtons=page.locator('[data-settings-page="knowledge"] section').filter({has:page.getByRole("heading",{name:"Engine",exact:true})}).getByRole("button");
 const engineIndex=id=>parserBefore.body.available_engines.findIndex(e=>e.id===id);
 await engineButtons.nth(engineIndex(parserChanged)).click();await applyExtension("/api/settings/document-parsing");await page.reload();await nativeActive("tutor","knowledge");assert.equal((await parserState()).body.engine,parserChanged);
 await engineButtons.nth(engineIndex(parserBefore.body.engine)).click();await applyExtension("/api/settings/document-parsing");await page.reload();await nativeActive("tutor","knowledge");assert.equal((await parserState()).body.engine,parserBefore.body.engine);
 console.log("PASS native Video Learning and Document Parsing UI apply/readback/reload/restore; no parser install or generation executed");
 await choose("tutor-general");await nativeActive("tutor","general");
 const output=page.getByRole("combobox",{name:"Model output language",exact:true});
 const original=await output.inputValue(),choices=await output.locator("option").evaluateAll(es=>es.map(e=>e.value));
 const changed=choices.find(v=>v!==original);assert.ok(changed);
 await output.selectOption(changed);await page.getByText("Unsaved changes",{exact:true}).waitFor();
 await choose("tutor-progress");await page.getByRole("heading",{name:"Keep your changes?",exact:true}).waitFor();
 await page.getByRole("button",{name:"Keep editing",exact:true}).click();assert.equal(new URL(page.url()).pathname,"/settings/general");assert.equal(await output.inputValue(),changed);
 await choose("tutor-tools");await nativeActive("tutor","tools");await page.getByText("Unsaved changes",{exact:true}).waitFor();
 await choose("connections");await page.getByRole("heading",{name:"Keep your changes?",exact:true}).waitFor();
 await page.getByRole("button",{name:"Keep editing",exact:true}).click();assert.equal(new URL(page.url()).pathname,"/settings/tools");
 await choose("tutor-general");await nativeActive("tutor","general");assert.equal(await output.inputValue(),changed);
 await choose("connections");await page.getByRole("button",{name:"Save draft and return",exact:true}).click();
 await page.locator('[data-connections-ready="true"]').waitFor();assert.equal(new URL(page.url()).origin,shell);
 await choose("tutor-general");await nativeActive("tutor","general");assert.equal(await output.inputValue(),changed);
 await page.getByText("Draft not applied yet",{exact:true}).waitFor();
 const apply=async()=>{const response=page.waitForResponse(r=>new URL(r.url()).pathname==="/api/settings/apply" && r.request().method()==="POST");await page.getByRole("button",{name:"Apply changes",exact:true}).click();assert.equal((await response).status(),200);await page.waitForTimeout(250);};
 await apply();await page.reload();await nativeActive("tutor","general");assert.equal(await output.inputValue(),changed);
 await output.selectOption(original);await apply();await page.reload();await nativeActive("tutor","general");assert.equal(await output.inputValue(),original);
 console.log("PASS native draft survives settings navigation and cross-host save; cancel prevents leaving; apply and restore persist across reload");
 await choose("connections");await page.locator('[data-connections-ready="true"]').waitFor();
 await nav().getByRole("textbox",{name:"Search all settings"}).fill("Classroom model roles");await choose("classroom-course-models");
 await nativeActive("classroom","course-models");assert.equal(await nav().count(),1);assert.equal(await page.locator("#merge-native-content").evaluate(e=>e.inert),true);
 const allowedClassroom=JSON.parse(await page.locator('[data-merge-slot="settings-navigation"][data-settings-engine="classroom"]').getAttribute("data-settings-available"));
 for(const row of routes.filter(r=>r.engine==="classroom" && !r.alias && allowedClassroom.includes(r.section))){
  console.log("SETTINGS classroom section "+row.section);
  await choose(row.id);await nativeActive("classroom",row.section);
  assert.equal(await pick(row.id).getAttribute("aria-current"),"page");
  coverage.push({engine:"classroom",section:row.section,fragment:new URL(page.url()).hash});
 }
 await choose("classroom-general");await nativeActive("classroom","general");
 const toggle=page.getByTestId("settings-auto-confirm"),before=await toggle.getAttribute("aria-checked");
 await toggle.click();assert.notEqual(await toggle.getAttribute("aria-checked"),before);await page.waitForTimeout(300);
 await page.reload();await nativeActive("classroom","general");assert.notEqual(await toggle.getAttribute("aria-checked"),before);
 await toggle.click();await page.waitForTimeout(300);await page.reload();await nativeActive("classroom","general");assert.equal(await toggle.getAttribute("aria-checked"),before);
 console.log("PASS Classroom preference changes save and survive reload; original preference restored");
 await page.locator('[data-camus-settings="true"]').getByRole("button",{name:"Close",exact:true}).last().click();
 await page.locator('[data-camus-settings="true"]').waitFor({state:"hidden"});assert.equal(await page.locator("#merge-native-content").evaluate(e=>e.inert),false);await page.locator(".home-page").waitFor({state:"visible"});
 console.log("PASS closing full-page Classroom settings restores the native launcher and keyboard access");
 for(const [name,url] of [["connections",shell+"/settings/connections"],["general",tutor+"/settings/general"],["classroom",classroom+"/#settings/course-models"]]){
  await page.goto(url,{waitUntil:"domcontentloaded"});if(name==="connections")await page.locator('[data-connections-ready="true"]').waitFor();else await ready();
  for(const [width,height] of [[1440,900],[1024,768],[768,1024],[390,844],[320,640]]){
   await page.setViewportSize({width,height});await page.waitForTimeout(300);
   assert.equal(await nav().count(),1,"One Settings navigation "+name+" "+width);
   const m=await page.evaluate(()=>({viewport:innerWidth,document:document.documentElement.scrollWidth,navs:[...document.querySelectorAll('[data-camus-settings-nav]')].filter(e=>e.getBoundingClientRect().width).map(e=>({x:e.getBoundingClientRect().x,width:e.getBoundingClientRect().width}))}));
   assert.ok(m.document<=width+1,name+" fits "+width);
   if(width<851){await nav().getByRole("button",{name:"Browse settings",exact:true}).click();await nav().getByRole("textbox",{name:"Search all settings"}).fill("embedding");await pick("tutor-embedding").waitFor({state:"visible"});await nav().getByRole("button",{name:"Clear settings search",exact:true}).click();await nav().getByRole("button",{name:"Hide sections",exact:true}).click();}
   metrics.push({name,width,height,...m});
   fs.writeFileSync(path.join(out,"settings-"+name+"-"+width+"x"+height+".png"),await page.screenshot({animations:"disabled"}),{flag:"wx"});
   if(width===1440)await require("./check-home.cjs").sampleTextBackground(page,out,"settings-"+name);
  }
  await page.setViewportSize({width:1440,height:900});
 }
 await page.goto(shell+"/settings/appearance",{waitUntil:"domcontentloaded"});await nativeActive("tutor","appearance");
 await page.locator('[data-merge-slot="appearance"] [data-appearance-panel]').waitFor();
 assert.ok(await page.getByRole("switch").count(),"Native learning/code options retained beside canonical Appearance");
 fs.writeFileSync(path.join(out,"settings-appearance-1440x900.png"),await page.screenshot({animations:"disabled"}),{flag:"wx"});
 await require("./check-settings-themes.cjs").exerciseSettingsThemes(page,{shell,tutor,classroom},out);
 assert.deepEqual(apiErrors.filter(e=>e.path.startsWith("/api/settings/")),[],"Every settings API request succeeds; optional data engines remain separately audited");
 assert.deepEqual(errors,[],"No browser exceptions through all tested settings sections");
 page.off("response",auditResponse);
 fs.writeFileSync(path.join(out,"settings-coverage.json"),JSON.stringify({registry:routes.length,coverage,metrics,errors,apiErrors},null,2));
 console.log("SETTINGS API audit "+JSON.stringify([...new Map(apiErrors.map(e=>[e.path+e.status,e])).values()]));
 console.log("PASS unified settings: "+coverage.length+" accessible native sections, shared search/one sidebar, draft guard, both native saves/reload, Appearance consolidation and 15 viewport cases");
};
