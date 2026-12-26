// Expire only this harness's disposable gateway sessions, never owner state.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),{spawnSync}=require('node:child_process');
module.exports.exerciseContinuousExpiry=async({page,shell,out,dock,composer,at,conversationPath})=>{
 const project=path.basename(out);assert.match(project,/^merge-kit-combined-[a-f0-9]{10}$/);
 const docker=(...args)=>{const r=spawnSync('docker',args,{encoding:'utf8',timeout:20000,windowsHide:true});assert.equal(r.status,0,'Disposable session fixture command failed');return r.stdout.trim();};
 const id=docker('ps','-q','--filter','label=com.docker.compose.project='+project,'--filter','label=com.docker.compose.service=gateway');assert.match(id,/^[a-f0-9]{12,64}$/);
 const labels=JSON.parse(docker('inspect','--format','{{json .Config.Labels}}',id));assert.equal(labels['com.docker.compose.project'],project);assert.equal(labels['com.docker.compose.service'],'gateway');
 await composer().fill('A draft through session recovery.');
 docker('exec',id,'python','-B','-c',"import sqlite3; c=sqlite3.connect('/state/gateway-identity.sqlite3'); r=c.execute('update sessions set expires=0'); c.commit(); assert r.rowcount>0");
 const denied=await page.evaluate(async()=>(await fetch('/native/tutor/api/auth/status')).status);assert.equal(denied,401,'Native API must reject the expired authority session');
 let transientRenewals=0;
 const transientOpen=async route=>{if(transientRenewals++===0)return route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'Synthetic restarting engine'})});return route.continue();};
 await page.route('**/gateway/workspace/open',transientOpen);
 await dock('Settings').click();await at('/settings/general','tutor');await page.getByRole('combobox',{name:'Model output language',exact:true}).waitFor();await dock('Chat').click();await at(conversationPath,'tutor');
 await page.waitForFunction(()=>[...document.querySelectorAll('#merge-native-content textarea')].some(e=>e.getClientRects().length&&e.value==='A draft through session recovery.'),null,{timeout:5000});assert.equal(await composer().inputValue(),'A draft through session recovery.');
 const restored=await page.evaluate(async()=>{const r=await fetch('/native/tutor/api/auth/status');return {status:r.status,authenticated:r.ok&&(await r.json()).authenticated};});assert.equal(restored.status,200);assert.equal(restored.authenticated,true);
 await page.unroute('**/gateway/workspace/open',transientOpen);assert.ok(transientRenewals>=2,'Transient renewal must be retried through the actual workspace boundary');await page.locator('.workspace-recovery').filter({hasText:'Your learning engine is unavailable'}).waitFor({state:'hidden'});
 fs.writeFileSync(path.join(out,'continuous-expiry-acceptance.json'),JSON.stringify({serverSessionExpired:true,expiredNativeRequestDenied:true,recoveredByOrdinaryNavigation:true,transient503RenewalRecovered:true,draftRetained:true,limit:'Direct personal workspace authority-session expiry. Provider OAuth expiry and other identity modes remain separate acceptance.'},null,2),{flag:'wx'});
 console.log('PASS expired authority session: native access denied, ordinary Settings/Chat navigation recovers in place and retains draft');
};
