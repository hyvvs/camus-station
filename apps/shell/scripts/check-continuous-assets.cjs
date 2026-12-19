// Real failed native stylesheet, recoverable in the same frame. Synthetic owner only.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
module.exports.exerciseContinuousAssets=async(page,shell,out)=>{
 const context=await page.context().browser().newContext({storageState:await page.context().storageState(),viewport:{width:1440,height:900},reducedMotion:'reduce',serviceWorkers:'block'});
 try{
  await context.route('**/*',route=>new URL(route.request().url()).origin===shell?route.continue():route.abort());
  const abort=route=>route.abort();await context.route('**/native-assets/tutor/native.css*',abort);
  const target=await context.newPage(),documents=[],errors=[];let tracking=false;
  target.on('pageerror',e=>errors.push(e.name));target.on('request',r=>{if(tracking&&r.isNavigationRequest()&&r.frame()===target.mainFrame())documents.push(new URL(r.url()).pathname);});
  await target.goto(shell+'/',{waitUntil:'domcontentloaded'});await target.getByRole('link',{name:'Start a chat',exact:true}).waitFor();await target.evaluate(()=>{window.__assetFrame=document.getElementById('merge-desktop-root');});tracking=true;
  await target.getByRole('link',{name:'Start a chat',exact:true}).click();await target.waitForURL(u=>u.pathname==='/chat');
  await target.locator('.surface-error').waitFor({timeout:18000});assert.equal(await target.locator('.workspace-opening:visible').count(),0,'Failed styles must replace the loading notice');
  await context.unroute('**/native-assets/tutor/native.css*',abort);await target.locator('.surface-error').getByRole('button',{name:'Try again',exact:true}).click();await target.locator('#merge-native-content textarea:visible').first().waitFor();assert.equal(await target.evaluate(()=>window.__assetFrame===document.getElementById('merge-desktop-root')),true);assert.deepEqual(documents,[]);assert.deepEqual(errors,[]);
  fs.writeFileSync(path.join(out,'continuous-assets-acceptance.json'),JSON.stringify({failedStylesReported:true,retryRestoresNativePage:true,frameRetained:true,documentRequests:documents,pageErrors:errors,limit:'Native stylesheet failure only; full offline/media/provider/job recovery remains.'},null,2),{flag:'wx'});
  console.log('PASS native asset recovery: stylesheet failure has one useful notice, retry restores original page without replacing the frame');
 }finally{await context.close();}
};
