const {waitForNativeState} = require('./native-state-wait.cjs');
// Real native turn cancellation and session-load recovery; disposable data only.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
module.exports.exerciseChatRecovery = async ({page,shell,out,dock,at,conversationPath}) => {
 const words=require('../../../upstream/deeptutor/web/locales/en/app.json');
 const states=[], coldPages=[], coldContexts=[], errors=[], requests=[];let releaseHeld,step="cancel";
 const native=page.locator('#merge-native-content');
 const composer=()=>native.locator('textarea:visible').first();
 const sessionId=conversationPath.split('/').pop();
 const coldPage=async viewport=>{
  const context=await page.context().browser().newContext({storageState:{cookies:await page.context().cookies(),origins:[]},viewport});coldContexts.push(context);
  await context.route('**/*',route=>new URL(route.request().url()).origin===shell?route.continue():route.abort());
  const target=await context.newPage();coldPages.push(target);target.on('pageerror',e=>errors.push(e.message));target.on('request',r=>{if(new URL(r.url()).pathname.includes('/sessions/'))requests.push({path:new URL(r.url()).pathname,method:r.method()});});return target;
 };
 const read=()=>page.evaluate(async id=>{const r=await fetch('/native/tutor/api/sessions/'+encodeURIComponent(id)+'?dt_workspace=');return {status:r.status,value:await r.json()};},sessionId);
 const capture=async (target,name)=>{
  assert.ok(await target.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'Recovery UI overflows the window');
  const upstream=await target.locator('#merge-native-content img').evaluateAll(nodes=>nodes.filter(n=>n.getClientRects().length&&/DeepTutor|OpenMAIC/.test(n.alt)).map(n=>n.alt));assert.deepEqual(upstream,[],'Recovery exposes upstream branding');
  await target.screenshot({path:path.join(out,'chat-recovery-'+name+'.png'),animations:'disabled'});
  await require('./check-home.cjs').sampleTextBackground(target,out,'chat-recovery-'+name);
  states.push({name,viewport:target.viewportSize()});
 };
 try {
  for(const [width,height,keyboard] of [[1440,900,false],[390,844,true]]) {
   await page.setViewportSize({width,height});
   const marker='CAMUS_CHAT_CANCEL_CHECK_'+width;
   await composer().fill(marker);await native.getByRole('button',{name:'Send',exact:true}).click();
   const stop=native.getByRole('button',{name:'Stop generating',exact:true});await stop.waitFor();
   await waitForNativeState(page,marker=>{
    const nodes=[...document.querySelectorAll('#merge-native-content [data-chat-message-role]')].filter(e=>e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}));
    const user=nodes.find(e=>e.dataset.chatMessageRole==='user'&&e.textContent.includes(marker));
    return !!user&&nodes.some(e=>e.dataset.chatMessageRole==='assistant'&&e.textContent.includes('Cancellation check is running.')&&(user.compareDocumentPosition(e)&Node.DOCUMENT_POSITION_FOLLOWING));
   },marker);
   await capture(page,'running-'+width);
   if(keyboard){await stop.focus();await page.keyboard.press('Enter');}else await stop.click();
   await stop.waitFor({state:'hidden',timeout:20000});
   await waitForNativeState(page,async id=>{const r=await fetch('/native/tutor/api/sessions/'+encodeURIComponent(id)+'?dt_workspace=');if(!r.ok)return false;const s=await r.json();return !s.active_turn_id&&!(s.active_turns||[]).some(t=>t.status==='running');},sessionId);
   const cancelled=await read();assert.equal(cancelled.status,200);const userIndex=cancelled.value.messages.findIndex(m=>m.role==='user'&&m.content?.includes(marker));assert(userIndex>=0);const reply=cancelled.value.messages.slice(userIndex+1).find(m=>m.role==='assistant');assert(reply?.content?.includes('Cancellation check is running.'));assert(!reply.content.includes('Cancellation check was not stopped.'));
   assert.equal(await native.locator('[data-chat-message-role="user"]:visible').filter({hasText:marker}).count(),1);
   const stoppedReply=native.locator('[data-chat-message-role="assistant"]:visible').last();assert.match(await stoppedReply.getByText(/^Stopped(?:\s|$)/).first().innerText(),/^Stopped(?:\s|$)/,'Cancelled turn summary says Done');
   await capture(page,'stopped-'+width);
   await composer().fill('Continue learning after the stopped turn '+width);await native.getByRole('button',{name:'Send',exact:true}).click();
   await stop.waitFor({state:'hidden',timeout:20000});
   await waitForNativeState(page,async({id,marker})=>{const r=await fetch('/native/tutor/api/sessions/'+encodeURIComponent(id)+'?dt_workspace=');if(!r.ok)return false;const s=await r.json();return !s.active_turn_id&&s.messages.some(m=>m.role==='user'&&m.content?.includes(marker))&&s.messages.at(-1)?.content?.includes('Synthetic transport verification completed.');},{id:sessionId,marker:'Continue learning after the stopped turn '+width});
   await dock('Classroom').click();await at('/classroom','classroom');await dock('Chat').click();await at(conversationPath,'tutor');
   await native.locator('[data-chat-message-role="assistant"]:visible').filter({hasText:'Synthetic transport verification completed.'}).last().waitFor();await capture(page,'continued-'+width);
  }
  // Cold native session load: delay, cancel, then reject and retry the real fetch.
  step='cold-loading';const target=await coldPage({width:1440,height:900});
  const sessionUrl=shell+'/native/tutor/api/sessions/'+encodeURIComponent(sessionId);
  let release,held=false;const gate=new Promise(resolve=>{release=resolve;releaseHeld=resolve;});
  const hold=async route=>{held=true;await gate;await route.continue().catch(()=>{});};
  await target.route(url=>url.origin===shell&&url.pathname===new URL(sessionUrl).pathname,hold);
  await target.goto(shell+conversationPath+'?dt_workspace=',{waitUntil:'domcontentloaded'});
  await target.getByText(words['Loading conversation'],{exact:true}).waitFor();assert.ok(held);await capture(target,'load-pending');
  await target.evaluate(()=>{window.__recoveryFrame=document.getElementById('merge-desktop-root');});
  await target.locator('#merge-native-content').getByRole('button',{name:'Cancel',exact:true}).click();await target.waitForURL(u=>u.pathname==='/chat');release();
  await target.waitForTimeout(500);assert.equal(new URL(target.url()).pathname,'/chat');assert.equal(await target.evaluate(()=>window.__recoveryFrame===document.getElementById('merge-desktop-root')),true);await capture(target,'load-cancelled');await target.close();
  step='cold-failure';const retry=await coldPage({width:390,height:844});
  let fail=true,failures=0;
  const reject=route=>{if(fail){failures++;return route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'Synthetic temporary session read outage'})});}return route.continue();};
  await retry.route(url=>url.origin===shell&&url.pathname===new URL(sessionUrl).pathname,reject);
  await retry.goto(shell+conversationPath+'?dt_workspace=',{waitUntil:'domcontentloaded'});
  await retry.getByText('Failed to load session',{exact:true}).waitFor();assert.ok(failures);assert.equal(new URL(retry.url()).pathname,conversationPath);await capture(retry,'load-failed-phone');
  await retry.evaluate(()=>{window.__recoveryFrame=document.getElementById('merge-desktop-root');});fail=false;
  const retryButton=retry.locator('#merge-native-content').getByRole('button',{name:'Retry',exact:true});await retryButton.focus();await retry.keyboard.press('Enter');
  await retry.locator('[data-chat-message-role="assistant"]:visible').filter({hasText:'Synthetic transport verification completed.'}).last().waitFor();assert.equal(await retry.evaluate(()=>window.__recoveryFrame===document.getElementById('merge-desktop-root')),true);await capture(retry,'load-retried-phone');
  assert.deepEqual(errors,[]);const persisted=await read();assert.equal(persisted.status,200);assert.ok(!persisted.value.active_turn_id);
  fs.writeFileSync(path.join(out,'chat-recovery-acceptance.private.json'),JSON.stringify({states,cancelledNativeTurns:2,pointerAndKeyboardStop:true,continuedAfterStop:true,crossEngineReopen:true,coldFetchCancelled:true,lateFetchDidNotRestoreCancelledRoute:true,failedLoadKeepsSessionUrl:true,keyboardRetryRestoresTranscript:true,frameRetained:true,pageErrors:errors,model:'disposable synthetic fixture',limit:'Native Chat Stop and cold session GET only; provider errors, socket outages, all tools and other engine jobs remain open.'},null,2));
  console.log('PASS native Chat interruption: pointer/keyboard Stop, released ownership, continued turn/reopen; cold load Cancel, retained error URL and keyboard Retry');
 }catch(error){
  const pages=[];for(const p of coldPages)if(!p.isClosed()){pages.push({url:new URL(p.url()).pathname,text:await p.locator('body').innerText()});await p.screenshot({path:path.join(out,'chat-recovery-failure-'+pages.length+'.png'),animations:'disabled'});}
  fs.writeFileSync(path.join(out,'chat-recovery-failure.private.json'),JSON.stringify({step,error:String(error.stack),requests,pages,states},null,2));throw error;
 }finally{releaseHeld?.();for(const c of coldContexts)await c.close();await page.setViewportSize({width:1440,height:900});}
};
