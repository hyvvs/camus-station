// Production branding acceptance; disposable synthetic owner and fixed loopback origins only.
const assert = require("node:assert/strict"), fs = require("node:fs"), path = require("node:path");
const {createHash}=require("node:crypto"), brand=require("../lib/brand.json");
async function exerciseBrand(page,origins,out) {
 const {shell,tutor,classroom}=origins;assert.equal(shell,"http://shell.localhost:18105");
 const errors=[];page.on("pageerror",error=>errors.push(error.name));
 let iconHash=null,appleHash=null;const metrics=[];
 const ready=async()=>page.locator('.desktop[data-appearance-ready="true"]').waitFor({state:"attached"});
 // Playwright 1.57 deliberately aborts intercepted URLs ending /favicon.ico
 // (server/frames.js requestStarted). A harmless query preserves the real route
 // while allowing browser decoding and byte checks; exact paths also get HTTP probes.
 const asset=async(url)=>{
  const result=await page.evaluate(async url=>{const r=await fetch(url,{cache:"no-store"});return {status:r.status,bytes:[...new Uint8Array(await r.arrayBuffer())]};},url.endsWith("/favicon.ico")?url+"?brand-acceptance":url);
  assert.equal(result.status,200);return createHash("sha256").update(Buffer.from(result.bytes)).digest("hex");
 };
 for(const [name,url,native] of [["home",shell+"/",false],["skill-chat",shell+"/skill-chat",false],["appearance",shell+"/settings/appearance",false],["chat",tutor+"/chat",true],["classroom",classroom+"/",true],["connections",tutor+"/settings/connections",true]]) {
  await page.setViewportSize({width:1440,height:900}); await page.goto(url,{waitUntil:"domcontentloaded"});await ready();
  if(name==="home") {await page.locator('.home-dashboard[data-chats-loaded="true"]').waitFor();await page.waitForTimeout(800);}
  if(name==="skill-chat") { await page.getByRole("button",{name:"Start Socratic chat",exact:true}).waitFor();assert.equal(await page.locator(".skill-bar small").textContent(),"Guided practice"); }
  assert.equal(await page.title(),brand.name,name+" browser title");
  const signature=page.locator('.desktop-header .workspace-identity');
  assert.equal(await signature.getAttribute("aria-label"),brand.name+" Home");
  assert.equal(await signature.locator(".brand-wordmark").textContent(),brand.shortName || brand.name);
  assert.equal(await signature.locator("svg path").getAttribute("d"),brand.mark.path);
  const icons=await page.locator('link[rel="icon"]').evaluateAll(els=>els.map(e=>e.getAttribute("href")));
  assert.ok(icons.some(url=>url==="/desktop/brand/icon.svg"),name+" canonical SVG favicon");
  const hash=await asset("/desktop/brand/favicon.ico"),apple=await asset("/desktop/brand/apple-touch-icon.png");
  if(iconHash){assert.equal(hash,iconHash);assert.equal(apple,appleHash);}else{iconHash=hash;appleHash=apple;}
  if(native){assert.equal(await asset("/favicon.ico"),iconHash);assert.equal(await asset("/apple-icon.png"),appleHash);}
  assert.ok(await page.evaluate(async()=>{const image=new Image();image.src="/desktop/brand/favicon.ico?brand-acceptance";await image.decode();return image.naturalWidth>0;}),name+" decodable browser icon");
  if(name==="classroom"){
   await page.locator('.home-footer [data-merge-slot="brand"] a').waitFor();
   assert.equal(await page.locator('.home-footer [data-merge-slot="brand"]').innerText(),brand.shortName || brand.name);
   assert.ok((await page.locator('.home-footer [data-native-credit]').innerText()).includes("Your learning workspace"));
  }
  for(const [width,height] of [[1440,900],[1024,768],[768,1024],[390,844],[320,640]]){
   await page.setViewportSize({width,height});await page.evaluate(()=>window.scrollTo(0,0));await page.waitForTimeout(250);
   const value=await signature.evaluate(e=>{const r=e.getBoundingClientRect();return {left:r.left,right:r.right,width:r.width,display:getComputedStyle(e).display,document:document.documentElement.scrollWidth,viewport:innerWidth};});
   assert.ok(value.width>=20 && value.left>=0 && value.right<=width && value.display!=="none",name+" visible brand at "+width);
   assert.ok(value.document<=width+1,name+" document overflow at "+width);
   const header=await page.locator('.desktop-header').evaluate(e=>[...e.children].filter(child=>getComputedStyle(child).display!=="none").map(child=>{const r=child.getBoundingClientRect();return {left:r.left,right:r.right};}));
   assert.ok(header.every(r=>r.left>=0 && r.right<=width+1),name+" header controls fit "+width);
   fs.writeFileSync(path.join(out,`brand-${name}-${width}x${height}.png`),await page.screenshot({animations:"disabled"}),{flag:"wx"});
   if(width===1440)await require("./check-home.cjs").sampleTextBackground(page,out,"brand-"+name);
   metrics.push({name,width,height,...value});
  }
  console.log("PASS Camus Station "+name+": title, canonical mark/favicon, native icon redirects and five viewports");
 }
 await page.setViewportSize({width:1440,height:900});await page.goto(shell+"/",{waitUntil:"domcontentloaded"});await ready();
 await page.getByRole("button",{name:"Appearance",exact:true}).click();
 await page.getByRole("button",{name:"Daylight Cool light glass",exact:true}).click();
 await page.getByRole("button",{name:"Save now",exact:true}).click();
 await page.getByRole("button",{name:"Done",exact:true}).click();
 await page.reload({waitUntil:"domcontentloaded"});await ready();
 assert.equal(await page.locator('html').getAttribute('data-theme-mode'),"light");
 const mark=await page.locator('.workspace-symbol svg path').evaluate(e=>({stroke:getComputedStyle(e).stroke,ink:getComputedStyle(document.documentElement).getPropertyValue("--text").trim()}));
 assert.ok(mark.stroke && mark.ink);fs.writeFileSync(path.join(out,"brand-light-1440x900.png"),await page.screenshot({animations:"disabled"}),{flag:"wx"});
 await page.getByRole("button",{name:"Appearance",exact:true}).click();await page.getByRole("button",{name:"Reset appearance",exact:true}).click();await page.getByRole("button",{name:"Done",exact:true}).click();
 fs.writeFileSync(path.join(out,"brand-layout-metrics.json"),JSON.stringify({iconHash,appleHash,metrics},null,2));
 await require("./check-light.cjs").exerciseLight(page,origins,out);
 assert.deepEqual(errors,[]);console.log("PASS theme-aware identity, 30 layouts, canonical assets on all three origins; zero browser exceptions");
}
module.exports={exerciseBrand};
