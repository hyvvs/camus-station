const {waitForNativeState} = require('./native-state-wait.cjs');
// Actual native workspace_export dispatch, pending state, choices and file effects.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
module.exports.exerciseToolPermissions = async ({page, out, conversationPath}) => {
 const states = [], findings = [], sessions = [];
 if(process.env.NATIVE_RUNTIME_COPY_CHECKS==='1') {
  const calendar=await page.evaluate(async()=>{const r=await fetch('/native/tutor/api/calendar/export.ics');return {status:r.status,type:r.headers.get('content-type'),disposition:r.headers.get('content-disposition'),body:await r.text()};});
  assert.equal(calendar.status,200);assert.ok(calendar.type.startsWith('text/calendar'));assert.match(calendar.disposition,/filename="camus-station\.ics"/);assert.match(calendar.body,/X-WR-CALNAME:Camus Station/);assert.match(calendar.body,/PRODID:-\/\/HKUDS\/\/DeepTutor\/\/EN/);
  fs.writeFileSync(path.join(out,'native-calendar-export.private.json'),JSON.stringify(calendar,null,2));
 }

 let reopened,releaseDeferredRich; const reopenedErrors=[];
 const native = page.locator('#merge-native-content');
 const navigate = async href => {
  const target=new URL(href,page.url());
  await page.evaluate(href => { const a=document.createElement('a'); a.href=href; document.body.appendChild(a); a.click(); a.remove(); }, href);
  await page.waitForURL(u=>u.pathname===target.pathname&&u.hash===target.hash);
  await page.waitForFunction(path=>document.documentElement.dataset.camusRoute===path,target.pathname);
  await page.locator('.workspace-opening').waitFor({state:'hidden',timeout:30000});
 };
 const snapshot = async name => {
  const text=await native.innerText();
  if(text.includes('DeepTutor requests one')) findings.push({name,kind:'upstream-permission-copy'});
  assert.equal(await page.evaluate(()=>window.__continuousFrame===document.getElementById('merge-desktop-root')),true);
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
  await page.screenshot({path:path.join(out,'permission-'+name+'.png'),animations:'disabled'});
  await require('./check-home.cjs').sampleTextBackground(page,out,'permission-'+name);
  states.push({name,viewport:page.viewportSize()});
 };
 const pending = () => native.getByRole('button',{name:/Allow once/});
 const completed = async () => {
  await native.getByText('Native permission verification resumed.',{exact:false}).last().waitFor({timeout:30000});
  await native.locator('.camus-awaiting-input').waitFor({state:'hidden'});
  const id=new URL(page.url()).pathname.split('/').pop();
  await waitForNativeState(page,async id=>{
   const r=await fetch('/native/tutor/api/sessions/'+encodeURIComponent(id));if(!r.ok)return false;
   const s=await r.json();return !s.active_turn_id && s.messages.some(m=>m.role==='assistant' && m.content?.includes('Native permission verification resumed.'));
  },id);
 };
 const themes=require('../lib/themes.json');
 const theme=(await page.evaluate(async()=>(await(await fetch('/gateway/desktop')).json()))).appearance?.theme || 'graphite';
 const pickTheme=async (key,route) => {
  await page.setViewportSize({width:1440,height:900});await navigate('/settings/appearance');
  const option=themes.find(t=>t.id===key);
  await page.locator('[data-appearance-panel]').getByRole('button',{name:option.name+' '+option.detail,exact:true}).click();
  await waitForNativeState(page,async key=>((await(await fetch('/gateway/desktop')).json()).appearance?.theme||'graphite')===key,key);
  await navigate(route);await pending().waitFor();await native.locator('.camus-awaiting-input').waitFor();
 };
 try {
  for(const verb of ['deny','allow','overwrite','skip']) {
   await page.setViewportSize({width:1440,height:900});await navigate('/chat');
   const composer=native.locator('textarea:visible').first();await composer.waitFor();
   await composer.fill('CAMUS_NATIVE_PERMISSION_'+verb.toUpperCase());
   await native.getByRole('button',{name:'Send',exact:true}).click();
   await pending().waitFor({timeout:45000});
   await native.getByText(/^Camus Station requests one /).waitFor();
   const route=new URL(page.url()).pathname;assert.ok(route.startsWith('/chat/'));sessions.push({verb,route});
   if(process.env.UI_TOOL_PERMISSION_CHECKS==='acceptance') {
    const waiting=native.locator('.camus-awaiting-input');await waiting.waitFor();
    assert.match(await waiting.innerText(),/Waiting/);
    assert.doesNotMatch(await native.innerText(),/\b1 tool calls\b/);
    assert.equal(await waiting.locator('.dt-breathing-text,canvas').count(),0,'Waiting work must be still');
   }
   if(verb==='deny') {
    for(const size of [{width:1440,height:900},{width:390,height:844},{width:320,height:640},{width:1440,height:500}]) {
     await page.setViewportSize(size);
     const scroll=native.locator('[data-chat-scroll-root]');await scroll.evaluate(e=>{e.scrollTop=0;});
     await snapshot('pending-'+size.width+'x'+size.height+'-top');
     await pending().scrollIntoViewIfNeeded();
     await native.getByRole('button',{name:'Submit',exact:true}).scrollIntoViewIfNeeded();
     await snapshot('pending-'+size.width+'x'+size.height+'-actions');
    }
    await page.setViewportSize({width:1440,height:900});
    for(const key of ['snow','cream']) { await pickTheme(key,route);await snapshot('pending-'+key); }
    await pickTheme(theme,route);
    const deny=native.getByRole('button',{name:/Deny/});await deny.focus();await page.keyboard.press('Space');
    assert.equal(await deny.getAttribute('aria-pressed'),'true');
    await snapshot('deny-selected');
    // Preserve the actual paused turn across both native routes and Settings.
    await navigate('/classroom');await navigate('/settings/connections');await navigate(route);await pending().waitFor();await native.locator('.camus-awaiting-input').waitFor();
    assert.equal(await native.getByRole('button',{name:/Deny/}).getAttribute('aria-pressed'),'true','Pending choice survives ordinary navigation');
    // A second isolated tab loads and reloads the actual persisted paused turn.
    reopened=await page.context().newPage();reopened.on('pageerror',e=>reopenedErrors.push(e.name));
    const richChunks=JSON.parse(process.env.UI_TOOL_RICH_CHUNKS||'[]');assert.ok(richChunks.length);
    let releaseRich;const heldRich=new Promise(resolve=>releaseRich=resolve);releaseDeferredRich=releaseRich;let requestedRich=false;
    await reopened.route('**/_next/static/chunks/*.js',async route=>{
     if(richChunks.some(f=>new URL(route.request().url()).pathname==='/_next/'+f)){requestedRich=true;await heldRich;}
     await route.continue();
    });
    const reopenedUrl=new URL(route,page.url()).href;
    await reopened.goto(reopenedUrl,{waitUntil:'domcontentloaded'});
    const other=reopened.locator('#merge-native-content');
    await other.getByRole('button',{name:/Allow once/}).waitFor();await other.locator('.camus-awaiting-input').waitFor();
    await other.getByText(/^Camus Station requests one /).waitFor();assert.equal(requestedRich,true,'Actually hold the native rich-renderer chunk');
    assert.match(await other.innerText(),/`outputs\/camus-permission-source.txt`/,'Original text remains visible while formatting code is delayed');
    await reopened.screenshot({path:path.join(out,'permission-formatting-delayed.png'),animations:'disabled'});
    await require('./check-home.cjs').sampleTextBackground(reopened,out,'permission-formatting-delayed');states.push({name:'formatting-delayed',viewport:reopened.viewportSize()});
    releaseRich();await reopened.unrouteAll({behavior:'wait'});
    await reopened.reload({waitUntil:'domcontentloaded'});
    await other.getByRole('button',{name:/Allow once/}).waitFor();await other.locator('.camus-awaiting-input').waitFor();
    await reopened.screenshot({path:path.join(out,'permission-reopened-paused.png'),animations:'disabled'});
    await require('./check-home.cjs').sampleTextBackground(reopened,out,'permission-reopened-paused');states.push({name:'reopened-paused',viewport:reopened.viewportSize()});
    await other.getByRole('button',{name:/Allow once/}).click();
    await native.getByRole('button',{name:'Submit',exact:true}).focus();await page.keyboard.press('Enter');
    await completed();
    // The first reply wins. A late conflicting Allow must never perform a write.
    await other.getByText('Native permission verification resumed.',{exact:false}).last().waitFor();
    await other.locator('.camus-awaiting-input').waitFor({state:'hidden'});
    const late=other.getByRole('button',{name:'Submit',exact:true});
    let lateOutcome=(await late.isVisible())?'disabled':'closed';
    if(await late.isVisible() && await late.isEnabled()) {
     lateOutcome='rejected';
     await late.click();await other.getByText('This question is no longer active, so your answer could not be sent. Send a new message to continue.',{exact:true}).waitFor();
     assert.equal(await other.getByRole('button',{name:/Allow once/}).getAttribute('aria-pressed'),'true','Rejected late answer retains the selected choice');
    }
    await reopened.screenshot({path:path.join(out,'permission-late-reply.png'),animations:'disabled'});
    await require('./check-home.cjs').sampleTextBackground(reopened,out,'permission-late-reply');states.push({name:'late-reply',outcome:lateOutcome,viewport:reopened.viewportSize()});
    assert.deepEqual(reopenedErrors,[]);await reopened.close();reopened=null;
   } else if(verb==='skip') {
    await snapshot('skip-pending');await native.getByRole('button',{name:'Skip',exact:true}).click();
   } else {
    if(verb==='overwrite') assert.match(await native.innerText(),/requests one overwrite/);
    await pending().click();assert.equal(await pending().getAttribute('aria-pressed'),'true');
    await snapshot(verb+'-selected');await native.getByRole('button',{name:'Submit',exact:true}).click();
   }
   await completed();await snapshot(verb+'-completed');
   if(verb==='overwrite') {
    reopened=await page.context().newPage();reopened.on('pageerror',e=>reopenedErrors.push(e.name));
    const url=new URL(route,page.url()).href;await reopened.goto(url,{waitUntil:'domcontentloaded'});
    const stored=reopened.locator('#merge-native-content');await stored.getByText('Native permission verification resumed.',{exact:false}).last().waitFor();
    await stored.locator('.camus-activity-status').waitFor();assert.equal(await stored.locator('.camus-awaiting-input').count(),0,'Stored completed trace cannot claim it is still waiting');
    await reopened.reload({waitUntil:'domcontentloaded'});await stored.getByText('Native permission verification resumed.',{exact:false}).last().waitFor();
    await stored.locator('.camus-activity-status').waitFor();assert.equal(await stored.locator('.camus-awaiting-input').count(),0);
    await reopened.screenshot({path:path.join(out,'permission-completed-reload.png'),animations:'disabled'});
    await require('./check-home.cjs').sampleTextBackground(reopened,out,'permission-completed-reload');states.push({name:'completed-reload',viewport:reopened.viewportSize()});
    assert.deepEqual(reopenedErrors,[]);await reopened.close();reopened=null;
   }
  }
  fs.writeFileSync(path.join(out,'native-tool-permission-ui.private.json'),JSON.stringify({states,findings,sessions},null,2));
  if(process.env.UI_TOOL_PERMISSION_CHECKS==='acceptance')assert.deepEqual(findings,[]);
 } catch(error) {
  const id=new URL(page.url()).pathname.split('/').pop();
  const saved=await page.evaluate(async id=>{try{return await(await fetch('/native/tutor/api/sessions/'+encodeURIComponent(id))).json();}catch{return null;}},id);
  fs.writeFileSync(path.join(out,'tool-permission-session.private.json'),JSON.stringify(saved,null,2));
  const trace=native.getByText('Workspace Export',{exact:true}).first();if(await trace.isVisible())await trace.click().catch(()=>{});
  fs.writeFileSync(path.join(out,'tool-permission-failure.private.json'),JSON.stringify({error:String(error.stack),text:await native.innerText(),path:new URL(page.url()).pathname},null,2));
  await page.screenshot({path:path.join(out,'tool-permission-failure.png'),animations:'disabled'});throw error;
 } finally { releaseDeferredRich?.();if(reopened){await reopened.unrouteAll({behavior:"ignoreErrors"});await reopened.close();}await navigate(conversationPath); }
};
