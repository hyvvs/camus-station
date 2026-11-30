// Production browser acceptance against a disposable, synthetic owner.
const assert = require("node:assert/strict"), fs = require("node:fs"), path = require("node:path");
const themes = require("../lib/themes.json");
async function exerciseAppearance(page, origins, out) {
 const {shell,tutor,classroom}=origins;
 page.on("request",request=>{if(request.method()==="POST" && new URL(request.url()).pathname==="/gateway/desktop/appearance"){const body=request.postDataJSON();console.log("APPEARANCE write theme="+body.appearance.theme+" revision="+body.revision);}});
 const ready=async()=>page.locator('.desktop[data-appearance-ready="true"]').waitFor({state:"attached"});
 const until=async(test,arg)=>{
  const deadline=Date.now()+15000;
  while(Date.now()<deadline){ if(await page.evaluate(test,arg))return; await page.waitForTimeout(100); }
  assert.fail("The saved appearance did not reach the expected state");
 };
 const saved=async(field,value)=>until(async ([field,value])=>{
  const r=await fetch("/gateway/desktop",{cache:"no-store"}); if(!r.ok)return false; const x=await r.json(); return x.appearance?.[field]===value;
 },[field,value]);
 const paint=()=>page.evaluate(()=>{const s=getComputedStyle(document.documentElement); return {text:s.getPropertyValue("--text").trim(),surface:s.getPropertyValue("--surface-rgb").trim(),mode:document.documentElement.dataset.themeMode};});
 await page.goto(shell+"/settings/appearance",{waitUntil:"domcontentloaded"}); await ready();
 assert.equal(await page.locator(".workspace-settings").evaluate(e=>getComputedStyle(e).backdropFilter),"blur(3px)");
 for(const theme of themes){
  console.log("APPEARANCE preset "+theme.id);
  await page.getByRole("button",{name:theme.name+" "+theme.detail,exact:true}).click();
  await saved("theme",theme.id); const actual=await paint();
  assert.equal(actual.text,theme.colors.text); assert.equal(actual.mode,theme.mode);
  assert.equal(actual.surface,theme.colors.surface.slice(1).match(/../g).map(v=>parseInt(v,16)).join(" "));
  // Check painted text, not just the stored preference.
  const colour=await page.locator(".workspace-settings-content h1").evaluate(e=>getComputedStyle(e).color);
  assert.equal(colour,"rgb("+theme.colors.text.slice(1).match(/../g).map(v=>parseInt(v,16)).join(", ")+")");
 }
 console.log("APPEARANCE system mode");
 await page.getByRole("button",{name:"System Follow your device",exact:true}).click(); await saved("theme","system");
 await page.emulateMedia({colorScheme:"light"}); await page.waitForFunction(()=>document.documentElement.dataset.themeMode==="light");
 await page.emulateMedia({colorScheme:"dark"}); await page.waitForFunction(()=>document.documentElement.dataset.themeMode==="dark");
 await page.getByRole("button",{name:"Daylight Cool light glass",exact:true}).click(); await saved("theme","snow");
 console.log("APPEARANCE before reload "+JSON.stringify(await page.evaluate(async()=>{const d=await(await fetch("/gateway/desktop")).json();return {saved:d.appearance.theme,revision:d.revision,painted:document.documentElement.dataset.desktopTheme,mode:document.documentElement.dataset.themeMode};})));
 await page.reload({waitUntil:"domcontentloaded"}); await ready();
 console.log("APPEARANCE after reload "+JSON.stringify(await page.evaluate(async()=>{const d=await(await fetch("/gateway/desktop")).json();return {saved:d.appearance.theme,revision:d.revision,painted:document.documentElement.dataset.desktopTheme,mode:document.documentElement.dataset.themeMode};})));
 assert.equal((await paint()).mode,"light");
 console.log("APPEARANCE light reload");
 for(const [name,url] of [["tutor",tutor+"/chat"],["classroom",classroom+"/"]]){
  await page.goto(url,{waitUntil:"domcontentloaded"}); await ready();
  await page.waitForFunction(()=>document.documentElement.dataset.themeMode==="light");
  assert.equal((await paint()).text,themes.find(t=>t.id==="snow").colors.text);
  fs.writeFileSync(path.join(out,"appearance-light-"+name+"-1440x900.png"),await page.screenshot({animations:"disabled"}),{flag:"wx"});
  await require("./check-home.cjs").sampleTextBackground(page,out,"light-"+name);
 }
 console.log("PASS all seven full palettes change rendered colours; light mode persists and applies on both native origins");
 // Existing native Appearance page must edit the same controls, without a second theme store.
 await page.goto(tutor+"/settings/appearance",{waitUntil:"domcontentloaded"}); await ready();
 const slot=page.locator('[data-merge-slot="appearance"]'); await slot.locator('[data-appearance-panel]').waitFor();
 await slot.getByRole("button",{name:"Ember Warm copper",exact:true}).click(); await saved("theme","warm");
 await slot.getByRole("combobox",{name:"Editor syntax theme",exact:true}).selectOption("nord"); await saved("editorTheme","nord");
 assert.equal(await slot.getByRole("combobox",{name:"Editor syntax theme"}).locator("option").count(),47);
 await page.waitForFunction(()=>document.documentElement.dataset.editorTheme==="nord");
 await page.locator(".md-code-block").first().waitFor();
 const nord=require("../lib/editor-themes.json").find(t=>t.id==="nord");
 await page.waitForFunction(expected=>{const e=document.querySelector(".md-code-block");return e&&getComputedStyle(e).backgroundColor===expected;},"rgb("+nord.background.slice(1).match(/../g).map(v=>parseInt(v,16)).join(", ")+")");
 // Applying native learning/code preferences cannot restore an old independent app theme.
 await page.getByRole("switch").first().click();
 const applied=page.waitForResponse(r=>new URL(r.url()).pathname==="/api/settings/apply" && r.request().method()==="POST");
 await page.getByRole("button",{name:"Apply changes",exact:true}).click();
 assert.equal((await applied).status(),200);
 await page.getByRole("button",{name:"Apply changes",exact:true}).waitFor();
 await page.waitForTimeout(500); await saved("theme","warm");
 assert.equal((await paint()).text,themes.find(t=>t.id==="warm").colors.text);
 await page.waitForFunction(()=>document.documentElement.dataset.editorTheme==="nord");
 fs.writeFileSync(path.join(out,"appearance-native-1440x900.png"),await page.screenshot({animations:"disabled"}),{flag:"wx"});
 await page.goto(shell+"/settings/appearance",{waitUntil:"domcontentloaded"}); await ready();
 assert.equal(await page.getByRole("combobox",{name:"Editor syntax theme"}).inputValue(),"nord");
 assert.equal(await page.getByRole("button",{name:"Ember Warm copper",exact:true}).getAttribute("aria-pressed"),"true");
 await page.getByRole("button",{name:"Create",exact:true}).click();
 await page.getByRole("textbox",{name:"Theme name",exact:true}).fill("Forest study");
 await page.getByRole("combobox",{name:"Theme mode",exact:true}).selectOption("dark");
 await page.getByLabel("Accent colour",{exact:true}).fill("#8ad9a1");
 await page.getByRole("button",{name:"Save theme",exact:true}).click();
 await page.getByRole("button",{name:"Forest study Custom theme",exact:true}).waitFor();
 await until(async()=>{const d=await(await fetch("/gateway/desktop")).json();return d.appearance?.theme?.startsWith("custom-");});
 const download=page.waitForEvent("download"); await page.getByRole("button",{name:"Export",exact:true}).click();
 const item=await download, file=await item.path(); const exported=JSON.parse(fs.readFileSync(file,"utf8"));
 assert.equal(exported.name,"Forest study"); assert.equal(exported.colors.accent,"#8ad9a1");
 await page.getByRole("button",{name:"Edit theme",exact:true}).click();
 await page.getByRole("textbox",{name:"Theme name",exact:true}).fill("Forest dusk");
 await page.getByRole("button",{name:"Save theme",exact:true}).click();
 await page.getByRole("button",{name:"Forest dusk Custom theme",exact:true}).waitFor();
 const themeChooser=page.waitForEvent("filechooser"); await page.getByRole("button",{name:"Import",exact:true}).click();
 await (await themeChooser).setFiles({name:"import.theme.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify({...exported,name:"Forest mist"}))});
 await page.getByRole("button",{name:"Save theme",exact:true}).click();
 await page.getByRole("button",{name:"Forest mist Custom theme",exact:true}).waitFor();
 page.once("dialog",d=>d.accept()); await page.getByRole("button",{name:"Delete theme",exact:true}).click();
 await saved("theme","graphite");
 await page.getByRole("button",{name:"Forest dusk Custom theme",exact:true}).click();
 await page.getByRole("button",{name:"Duplicate",exact:true}).click();
 await page.getByRole("textbox",{name:"Theme name",exact:true}).fill("Forest copy");
 await page.getByRole("button",{name:"Save theme",exact:true}).click();
 await page.getByRole("button",{name:"Forest copy Custom theme",exact:true}).waitFor();
 page.once("dialog",d=>d.accept()); await page.getByRole("button",{name:"Delete theme",exact:true}).click(); await saved("theme","graphite");
 const image={name:"synthetic-wall.png",mimeType:"image/png",buffer:Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=","base64")};
 { const chooser=page.waitForEvent("filechooser"); await page.getByRole("button",{name:/^(Replace image|Choose image)$/}).click(); await(await chooser).setFiles(image); }
 await page.getByRole("button",{name:"Cancel image",exact:true}).click();
 assert.equal(await page.evaluate(async()=>(await(await fetch("/gateway/desktop")).json()).backgrounds.length),0);
 { const chooser=page.waitForEvent("filechooser"); await page.getByRole("button",{name:/^(Replace image|Choose image)$/}).click(); await(await chooser).setFiles(image); }
 await page.getByRole("button",{name:"Apply background",exact:true}).click();
 await page.getByRole("button",{name:"Use background synthetic-wall.png",exact:true}).waitFor();
 await until(async()=>{const d=await(await fetch("/gateway/desktop")).json();return d.backgrounds.some(b=>b.id===d.appearance.background);});
 await page.getByRole("combobox",{name:"Image fitting",exact:true}).selectOption("contain"); await saved("backgroundScale","contain");
 await page.getByRole("slider",{name:"Horizontal position",exact:true}).press("Home"); await saved("backgroundX",0);
 await page.reload({waitUntil:"domcontentloaded"}); await ready();
 assert.equal(await page.getByRole("combobox",{name:"Image fitting",exact:true}).inputValue(),"contain");
 assert.equal(await page.getByRole("slider",{name:"Horizontal position",exact:true}).inputValue(),"0");
 page.once("dialog",d=>d.accept()); await page.getByRole("button",{name:"Delete background synthetic-wall.png",exact:true}).click(); await saved("background","none");
 await page.getByRole("button",{name:"Reset appearance",exact:true}).click(); await saved("background","default"); await saved("editorTheme","auto");
 for(const [w,h] of [[1440,900],[1024,768],[768,1024],[390,844],[320,640]]){
  await page.setViewportSize({width:w,height:h});
  await page.evaluate(()=>window.scrollTo(0,0));
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),"Appearance overflow at "+w);
  fs.writeFileSync(path.join(out,`appearance-settings-${w}x${h}.png`),await page.screenshot({animations:"disabled"}),{flag:"wx"});
  if(w===1440) await require("./check-home.cjs").sampleTextBackground(page,out,"appearance-settings");
 }
 await page.setViewportSize({width:1440,height:900});
 console.log("PASS native Appearance uses canonical theme/editor; custom create/edit/import/export/delete; private background preview/cancel/apply/framing/reload/delete; five settings widths");
}
module.exports={exerciseAppearance};
