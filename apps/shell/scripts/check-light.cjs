const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const {createRequire}=require('node:module');
const {chromium}=createRequire(path.resolve(__dirname,'../../../upstream/deeptutor/web/package.json'))('playwright');
const sharp=require('sharp');
async function exerciseLight(page,origins,out){
 assert.equal(origins.shell,'http://shell.localhost:18105');
 await page.emulateMedia({reducedMotion:'reduce'});
 const ready=async target=>target.locator('.desktop[data-appearance-ready="true"]').waitFor({state:'attached'});
 await page.goto(origins.shell+'/',{waitUntil:'domcontentloaded'});await ready(page);
 const original=await page.evaluate(async()=>await(await fetch('/gateway/desktop')).json());
 async function set(value){await page.evaluate(async value=>{const context=await(await fetch('/gateway/desktop')).json(),csrf=await(await fetch('/gateway/auth/csrf')).json();const r=await fetch('/gateway/desktop/appearance',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf.csrfToken},body:JSON.stringify({revision:context.revision,appearance:value})});if(!r.ok)throw new Error('Appearance acceptance write failed');},value);await page.reload({waitUntil:'domcontentloaded'});await ready(page);await page.locator('.home-dashboard[data-chats-loaded="true"]').waitFor();await page.evaluate(async()=>{await document.fonts.ready;window.scrollTo({top:0,left:0,behavior:'instant'});});await page.waitForTimeout(1000);}
 for(const theme of ['snow','cream'])for(const background of ['default','none'])for(const reducedTransparency of [false,true]){
  await set({...original.appearance,theme,background,opacity:88,reducedTransparency});
  for(const contrast of ['no-preference','more']){
   await page.emulateMedia({contrast});
   const prefix=`light-${theme}-${background}-${reducedTransparency?'solid':'glass'}-${contrast}`;
   assert.ok((await page.evaluate(()=>getComputedStyle(document.documentElement).colorScheme)).includes('only'));
   fs.writeFileSync(path.join(out,prefix+'.png'),await page.screenshot({animations:'disabled'}));
   await require('./check-home.cjs').sampleTextBackground(page,out,prefix);
  }
 }
 await page.emulateMedia({contrast:'no-preference'});await set({...original.appearance,theme:'snow',opacity:88});
 const baselineImage=await page.screenshot({animations:'disabled'});fs.writeFileSync(path.join(out,'light-forced-baseline.png'),baselineImage);const baseline=await sharp(baselineImage).raw().toBuffer();
 const forced=await chromium.launch({channel:'chrome',headless:true,args:['--enable-features=WebContentsForceDark','--force-dark-mode']});
 try{const context=await forced.newContext({storageState:await page.context().storageState(),viewport:{width:1440,height:900},colorScheme:'dark',reducedMotion:'reduce',serviceWorkers:'block'});
  await context.route('**/*',route=>Object.values(origins).some(origin=>new URL(route.request().url()).origin===origin)?route.continue():route.abort());
  const target=await context.newPage();
  await target.goto(origins.shell+'/',{waitUntil:'domcontentloaded'});await ready(target);await target.locator('.home-dashboard[data-chats-loaded="true"]').waitFor();await target.evaluate(async()=>{await document.fonts.ready;window.scrollTo({top:0,left:0,behavior:'instant'});});await target.waitForTimeout(1000);
  console.log('Forced-dark state '+JSON.stringify(await target.evaluate(async()=>({mode:document.documentElement.dataset.themeMode,scheme:getComputedStyle(document.documentElement).colorScheme,theme:(await(await fetch('/gateway/desktop')).json()).appearance?.theme}))));
  assert.equal(await target.locator('html').getAttribute('data-theme-mode'),'light');
  const image=await target.screenshot({animations:'disabled'});fs.writeFileSync(path.join(out,'light-forced-dark-protected.png'),image);
  const pixels=await sharp(image).raw().toBuffer();assert.equal(pixels.length,baseline.length);
  const difference=pixels.reduce((total,v,i)=>total+Math.abs(v-baseline[i]),0)/pixels.length;
  assert.ok(difference<2,'Forced dark mode must preserve the selected light palette, mean pixel error '+difference);
  for(const [name,origin,destination] of [['chat',origins.tutor,'/chat'],['classroom',origins.classroom,'/']]){await target.goto(origin+destination,{waitUntil:'domcontentloaded'});await ready(target);await target.waitForTimeout(500);assert.ok((await target.evaluate(()=>getComputedStyle(document.documentElement).colorScheme)).includes('only'));fs.writeFileSync(path.join(out,'light-forced-'+name+'.png'),await target.screenshot({animations:'disabled'}));await require('./check-home.cjs').sampleTextBackground(target,out,'light-forced-'+name);}
  console.log('PASS forced-dark browser: selected light palette preserved; native pages protected; pixel error '+difference.toFixed(4));
 }finally{await forced.close();await set(original.appearance);}
 console.log('PASS Daylight/Cream, wallpaper on/off, glass/solid, normal/increased contrast: 16 combinations');
}
module.exports={exerciseLight};
