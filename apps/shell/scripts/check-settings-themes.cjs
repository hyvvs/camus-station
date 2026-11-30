// Synthetic production theme/persistence check, also runnable independently.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
module.exports.exerciseSettingsThemes=async(page,{shell,tutor,classroom},out)=>{
 const nav=()=>page.locator('[data-camus-settings-nav]:visible');
 const pick=id=>nav().locator('[data-settings-id="'+id+'"]');
 const choose=id=>require("./settings-nav.cjs").chooseSetting(page,id);
 const ready=async()=>{await page.locator('html[data-merge-desktop-ready="true"]').waitFor();await nav().waitFor();};
 const nativeActive=async(engine,key)=>{await page.locator('[data-merge-slot="settings-navigation"][data-settings-engine="'+engine+'"][data-settings-active="'+key+'"]').waitFor();await ready();};
 await page.setViewportSize({width:1440,height:900});await page.goto(tutor+"/settings/appearance",{waitUntil:"domcontentloaded"});await nativeActive("tutor","appearance");
 const themeWrites=r=>{if(new URL(r.url()).pathname==="/gateway/desktop/appearance" && r.method()==="POST")console.log("SETTINGS theme write "+r.postDataJSON().appearance.theme);};page.on("request",themeWrites);
 const appearance=page.locator('[data-merge-slot="appearance"] [data-appearance-panel]');
 const themes=require("../lib/themes.json");
 const originalTheme=await page.evaluate(()=>document.documentElement.dataset.desktopTheme);
 const savedTheme=async id=>{
  const deadline=Date.now()+15000;
  while(Date.now()<deadline){
   if(await page.evaluate(async expected=>{const r=await fetch("/gateway/desktop",{cache:"no-store"});return r.ok && (await r.json()).appearance?.theme===expected;},id))return;
   await page.waitForTimeout(100);
  }
  assert.fail("The selected theme did not persist in the real server");
 };
 for(const themeId of ["snow","cream"]){
  const theme=themes.find(t=>t.id===themeId);await appearance.getByRole("button",{name:theme.name+" "+theme.detail,exact:true}).click();
  await page.waitForFunction(id=>document.documentElement.dataset.desktopTheme===id,themeId);await savedTheme(themeId);
  for(const [name,url] of [["general",tutor+"/settings/general"],["classroom",classroom+"/#settings/course-models"]]){
   await page.goto(url,{waitUntil:"domcontentloaded"});await ready();try{await page.waitForFunction(()=>document.documentElement.dataset.themeMode==="light");}catch(error){console.log("SETTINGS theme mismatch "+JSON.stringify(await page.evaluate(async()=>{const r=await fetch("/gateway/desktop");const d=await r.json();return {mode:document.documentElement.dataset.themeMode,painted:document.documentElement.dataset.desktopTheme,saved:d.appearance?.theme,revision:d.revision,status:r.status};})));throw error;}await page.waitForTimeout(350);
   fs.writeFileSync(path.join(out,"settings-light-"+themeId+"-"+name+"-1440x900.png"),await page.screenshot({animations:"disabled"}),{flag:"wx"});
   await require("./check-home.cjs").sampleTextBackground(page,out,"settings-light-"+themeId+"-"+name);
  }
  await page.goto(tutor+"/settings/appearance",{waitUntil:"domcontentloaded"});await nativeActive("tutor","appearance");await appearance.waitFor();
 }
 const restoreTheme=themes.find(t=>t.id===originalTheme);assert.ok(restoreTheme);await appearance.getByRole("button",{name:restoreTheme.name+" "+restoreTheme.detail,exact:true}).click();await page.waitForFunction(id=>document.documentElement.dataset.desktopTheme===id,originalTheme);await savedTheme(originalTheme);
 const alternate=themes.find(t=>t.id!==originalTheme && t.mode==="dark");
 let releaseSave,writeStarted;const held=new Promise(resolve=>releaseSave=resolve),started=new Promise(resolve=>writeStarted=resolve);
 const delaySave=async route=>{if(route.request().method()!=="POST")return route.continue();writeStarted();await held;await route.continue();};
 await page.route("**/gateway/desktop/appearance",delaySave);
 await appearance.getByRole("button",{name:alternate.name+" "+alternate.detail,exact:true}).click();await started;
 await choose("classroom-course-models");await page.waitForTimeout(250);assert.equal(new URL(page.url()).origin,tutor,"Navigation waits for pending appearance persistence");
 releaseSave();await nativeActive("classroom","course-models");await page.waitForFunction(id=>document.documentElement.dataset.desktopTheme===id,alternate.id);
 await page.unroute("**/gateway/desktop/appearance",delaySave);
 await choose("tutor-appearance");await nativeActive("tutor","appearance");await appearance.getByRole("button",{name:restoreTheme.name+" "+restoreTheme.detail,exact:true}).click();await savedTheme(originalTheme);
 console.log("PASS cross-engine navigation waits for a real in-flight appearance save; new palette persists; original restored");
 page.off("request",themeWrites);
};
