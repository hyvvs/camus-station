const {waitForNativeState} = require('./native-state-wait.cjs');
// Joined real UI + native API acceptance; fresh synthetic owner and model only.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
module.exports.exerciseContinuousFrontend=async(page,{shell,tutor,classroom},out)=>{
 const documents=[],handoffs=[],errors=[],visits=[];let tracking=false;
 page.on('pageerror',e=>errors.push({name:e.name,message:e.message.slice(0,200)}));
 page.on('request',r=>{const url=new URL(r.url());if(tracking&&r.isNavigationRequest()&&r.frame()===page.mainFrame())documents.push(url.pathname);if(tracking&&url.pathname.startsWith('/gateway/auth/sso/'))handoffs.push(url.pathname);});
 const dock=name=>page.locator('.desktop-dock a[aria-label="'+name+'"]');
 const composer=()=>page.locator('#merge-native-content textarea:visible').first();
 const at=async(route,engine)=>{console.log('CONTINUOUS UI expecting '+route+' / '+engine);await page.waitForURL(u=>u.origin===shell&&u.pathname===route);await page.locator('html[data-merge-native="'+engine+'"]').waitFor();await page.waitForTimeout(150);const frame=await page.evaluate(()=>({same:window.__continuousFrame===document.getElementById('merge-desktop-root'),markerPresent:!!window.__continuousFrame,oldConnected:window.__continuousFrame?.isConnected,route:document.documentElement.dataset.camusRoute}));if(!frame.same)fs.writeFileSync(path.join(out,'continuous-navigation-failure.private.json'),JSON.stringify({route,engine,frame,documents,handoffs},null,2));assert.equal(frame.same,true);visits.push({route,engine});};
 const save=async(name)=>fs.writeFileSync(path.join(out,name),await page.screenshot({animations:'disabled'}),{flag:'wx'});
 const call=async(route,body)=>page.evaluate(async({route,body})=>{const c=await(await fetch('/gateway/auth/csrf')).json();const r=await fetch('/gateway'+route,{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':c.csrfToken},body:JSON.stringify(body)});return {status:r.status,value:await r.json()};},{route,body});
 await page.goto(shell+'/',{waitUntil:'domcontentloaded'});await page.getByRole('link',{name:'Start a chat',exact:true}).waitFor();
 // Server-rendered links can precede client startup. Anchor the continuity
 // assertion to the actual initialized application, not an absent frame.
 await page.locator('#merge-desktop-root').waitFor();await page.locator('html[data-merge-continuous="true"]').waitFor();await page.locator('.workspace-opening').waitFor({state:'hidden'});
 if(process.env.PROVIDER_LIFECYCLE_CHECKS==='1'){
  await verifyNativeAction(page);
  await require('./check-provider-lifecycle.cjs').exercise({page,out,call});
  assert.deepEqual(errors,[]);
  return;
 }
 if(process.env.SOURCE_PROVIDER_CHECKS==='1'){
  await require('./check-source-provider.cjs').exercise({page,out,dock,shell,call});
  assert.deepEqual(errors,[]);
  return;
 }
 if(process.env.STUDY_HOME_CHECKS==='1'){
  await require('./check-study-home.cjs').exercise({page,out,dock,shell});
  assert.deepEqual(errors,[]);
  return;
 }
 if(process.env.CHATGPT_RECOVERY_UI_CHECKS==='1'){
  await page.goto(shell+'/settings/connections?chatgpt=failed&reason=invalid_grant',{waitUntil:'domcontentloaded'});
  await page.getByRole('alert').filter({hasText:'OpenAI rejected the sign-in code. ChatGPT has not been reconnected.'}).waitFor();
  await page.getByRole('link',{name:'AI settings',exact:true}).waitFor();
  await page.goto(shell+'/',{waitUntil:'domcontentloaded'});await page.locator('.workspace-opening').waitFor({state:'hidden'});
  console.log('PASS failed OAuth return displays the specific safe cause inside Settings; it cannot silently imply success');
 }
 assert.equal(await page.evaluate(()=>{window.__continuousFrame=document.getElementById('merge-desktop-root');return !!window.__continuousFrame;}),true);tracking=true;
 if(process.env.CHATGPT_RECOVERY_UI_CHECKS==='1'){
  const settings=page.getByRole('link',{name:'AI settings',exact:true});await settings.waitFor();
  assert.equal(await page.getByRole('link',{name:'Reconnect ChatGPT',exact:true}).count(),0);
  await settings.click();await at('/settings/connections','shell');
  await page.getByText('Reconnect required',{exact:true}).waitFor();
  assert.equal(await page.getByRole('button',{name:'Reconnect',exact:true}).count(),1);
  assert.equal(await page.getByText('Your saved model and conversations are kept.',{exact:false}).count(),0);
  await save('chatgpt-reconnect-1440x900.png');
  await dock('Home').click();await at('/','shell');
  console.log('PASS actual disconnected ChatGPT metadata: existing quiet account status and Reconnect control; normal AI settings header; no added recovery banner or model call');
 }
 if(process.env.ADAPTIVE_BACKGROUND_UI_ONLY==='1'){await require('./check-adaptive-backgrounds.cjs').exerciseAdaptiveBackgrounds({page,shell,out,dock,at});return;}
 if(process.env.COMPOSER_BACKGROUND_UI_ONLY==='1'){await require('./check-composer-background.cjs').exerciseComposerBackground({page,shell,out,dock,at}).catch(error=>{console.error('Composer/background: '+error.message);throw error;});return;}
 if(process.env.SAVED_BOOK_UI_ONLY==='1'){await require('./check-saved-book-ui.cjs').exerciseSavedBookUi({page,shell,out,dock,at,conversationPath:'/chat'});assert.deepEqual(documents,[]);assert.deepEqual(handoffs,[]);assert.deepEqual(errors,[]);console.log('PASS bounded saved Book UI profile; full continuity has separate evidence');return;}
 if(process.env.UI_TOOL_PERMISSION_ONLY==='1'){await require('./configure-synthetic-provider.cjs').configureSyntheticProvider({page,at});await require('./check-tool-permissions.cjs').exerciseToolPermissions({page,out,conversationPath:'/chat'});assert.deepEqual(documents,[]);assert.deepEqual(handoffs,[]);assert.deepEqual(errors,[]);console.log('PASS bounded native tool-permission profile; full continuity/material suites have separate evidence');return;}
 await page.getByRole('link',{name:'Start a chat',exact:true}).click();await at('/chat','tutor');await composer().waitFor();
 await composer().fill('A tutor draft across engines.');await save('continuous-chat-1440x900.png');
 await dock('Classroom').click();await at('/classroom','classroom');await composer().waitFor();await composer().fill('A classroom draft across engines.');await save('continuous-classroom-1440x900.png');
 await dock('Chat').click();await at('/chat','tutor');assert.equal(await composer().inputValue(),'A tutor draft across engines.');
 await dock('Classroom').click();await at('/classroom','classroom');assert.equal(await composer().inputValue(),'A classroom draft across engines.');
 await page.goBack();await at('/chat','tutor');assert.equal(await composer().inputValue(),'A tutor draft across engines.');
 await page.goForward();await at('/classroom','classroom');assert.equal(await composer().inputValue(),'A classroom draft across engines.');
 await dock('Settings').click();await at('/settings/general','tutor');
 const output=page.getByRole('combobox',{name:'Model output language',exact:true});await output.waitFor();const original=await output.inputValue();const changed=(await output.locator('option').evaluateAll(nodes=>nodes.map(n=>n.value))).find(value=>value!==original);
 await output.selectOption(changed);await page.getByText('Unsaved changes',{exact:true}).waitFor();await dock('Classroom').click();await page.getByRole('heading',{name:'Keep your changes?',exact:true}).waitFor();
 await page.getByRole('button',{name:'Keep editing',exact:true}).click();assert.equal(new URL(page.url()).pathname,'/settings/general');assert.equal(await output.inputValue(),changed);
 // Revert through the original field before this first navigation probe. The
 // separately approved-discard path is exercised after retention is verified.
 await output.selectOption(original);await page.getByText('Unsaved changes',{exact:true}).waitFor({state:'hidden'});
 await dock('Classroom').click();await at('/classroom','classroom');assert.equal(await composer().inputValue(),'A classroom draft across engines.');
 await dock('Settings').click();await at('/settings/general','tutor');assert.equal(await output.inputValue(),original);await save('continuous-settings-1440x900.png');
 assert.deepEqual(documents,[]);assert.deepEqual(handoffs,[]);
 // Same-origin canonical provider setup calls the real reviewed two-engine
 // preview/apply contract, against the isolated local model fixture only.
 const learning=await require('./configure-synthetic-provider.cjs').configureSyntheticProvider({page,at});

 if(process.env.CAPABILITY_READINESS_CHECKS==='1'){
  const panel=page.locator('.capability-readiness');
  await panel.getByRole('table',{name:'Learning capability settings'}).waitFor();
  await page.waitForFunction(()=>{const row=[...document.querySelectorAll('.capability-row')].find(e=>e.querySelector('[role="rowheader"]')?.textContent==='Chat and study');return row?.querySelectorAll('[data-capability-status="configured"]').length===2;});
  const readback=await page.evaluate(async()=>(await(await fetch('/gateway/connections/readiness')).json()));
  assert.equal(readback.modelRequestsMade,false);assert.ok(readback.engines.every(e=>e.status==='available'));
  assert.equal(readback.engines.find(e=>e.engine==='tutor').rows.length,8);
  assert.equal(readback.engines.find(e=>e.engine==='tutor').rows.find(r=>r.id==='task').status,'follows_chat');await panel.locator('[data-capability-status="follows_chat"]').waitFor();
  await panel.getByText('Individual lesson and tool roles',{exact:true}).click();
  assert.equal(await panel.locator('.capability-role-row').count(),readback.engines.find(e=>e.engine==='classroom').rows.length);
  for(const [width,height] of [[1440,900],[768,1024],[390,844]]){
   await page.setViewportSize({width,height});await panel.evaluate(e=>{e.scrollIntoView({block:'start'});window.scrollBy(0,-96);});await page.waitForTimeout(100);
   assert.ok(await panel.evaluate(e=>e.scrollWidth<=e.clientWidth+1),'Capability panel must fit each viewport');
   await save('capability-readiness-'+width+'x'+height+'.png');
  }
  await page.setViewportSize({width:1440,height:900});
  const failedRead='**/gateway/connections/readiness';await page.route(failedRead,route=>route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'Synthetic transient readiness outage'})}));
  await panel.getByRole('button',{name:'Refresh',exact:true}).click();await panel.getByRole('alert').waitFor();
  assert.equal(await panel.getByRole('table').count(),0,'Failed refresh must not retain stale configured status');
  await page.unroute(failedRead);await panel.getByRole('button',{name:'Refresh',exact:true}).click();await panel.getByRole('table').waitFor();
  const links=await panel.locator('a').evaluateAll(nodes=>nodes.map(e=>e.getAttribute('href')));assert.ok(links.length>8);assert.ok(links.every(href=>href.startsWith('/')&&!href.includes('/gateway/auth/sso/')));
  await panel.locator('a[href="/settings/voice"]').first().click();await at('/settings/voice','tutor');
  await page.goBack();await at('/settings/connections','shell');await page.locator('.capability-readiness[data-readiness-ready="true"]').waitFor();
  console.log('PASS unified original capability readback:8 Tutor services, every Classroom role, configured learning-default propagation, three viewports and native-control/history return');
 }
 await dock('Chat').click();await at('/chat','tutor');await composer().fill('Verify this learning connection.');
 const terminal=[],frameTypes=[],loads=[];page.on('response',async r=>{if(r.request().method()==='GET'&&/^\/native\/tutor\/api\/sessions\/[^/]+$/.test(new URL(r.url()).pathname)){try{const v=await r.json();loads.push({at:Date.now(),http:r.status(),status:v.status,active:v.active_turns?.length});}catch{}}});page.on('websocket',socket=>socket.on('framereceived',frame=>{try{const e=JSON.parse(String(frame.payload));frameTypes.push({at:Date.now(),type:e.type,seq:e.seq,status:e.metadata?.status});if(e.type==='done')terminal.push(e.metadata?.status||'completed');}catch{}}));
 await page.getByRole('button',{name:'Send',exact:true}).click();await page.locator('[data-chat-message-role="assistant"]:visible').filter({hasText:'Synthetic transport verification completed.'}).waitFor({timeout:45000});
 await page.getByRole('button',{name:'Stop generating',exact:true}).waitFor({state:'hidden'}).catch(async error=>{
  fs.writeFileSync(path.join(out,'native-terminal-types.json'),JSON.stringify({frames:frameTypes,loads}));
  const states=await page.locator('#merge-native-content textarea:visible').first().evaluate(element=>{const key=Object.keys(element).find(k=>k.startsWith('__reactFiber$')),result=[];let f=element[key];for(let depth=0;f&&depth<100;f=f.return,depth++){for(const n of [f,f.alternate]){let h=n?.memoizedState;for(let i=0;h&&i<100;i++,h=h.next){const v=h.memoizedState;if(v?.sessions&&typeof v.selectedKey==='string')result.push({depth,selected:v.selectedKey,sessions:Object.fromEntries(Object.entries(v.sessions).map(([k,s])=>[k,{status:s.status,streaming:s.isStreaming,lastSeq:s.lastSeq,activeTurnId:s.activeTurnId,events:s.messages?.at(-1)?.events?.map(e=>({type:e.type,seq:e.seq}))}]))});}}}return result;});fs.writeFileSync(path.join(out,'native-terminal-render-state.private.json'),JSON.stringify(states));
  const session=await page.evaluate(async()=>{const id=location.pathname.split('/').pop();const r=await fetch('/native/tutor/api/sessions/'+encodeURIComponent(id)+'?dt_workspace=');return {status:r.status,value:await r.json()};});fs.writeFileSync(path.join(out,'native-terminal-session.private.json'),JSON.stringify(session));throw error;
 });assert.ok(terminal.includes('completed'));
 await page.waitForURL(u=>/^\/chat\/[^/]+$/.test(u.pathname));const conversationPath=new URL(page.url()).pathname;
 await dock('Classroom').click();await at('/classroom','classroom');await dock('Chat').click();await at(conversationPath,'tutor');await page.locator('[data-chat-message-role="assistant"]:visible').filter({hasText:'Synthetic transport verification completed.'}).last().waitFor();
 if(process.env.CONTINUOUS_WORK_CHECKS==='1'){
  await composer().fill('CONTINUOUS_BACKGROUND_ACCEPTANCE');await page.getByRole('button',{name:'Send',exact:true}).click();
  await page.getByRole('button',{name:'Stop generating',exact:true}).waitFor();await page.locator('[data-chat-message-role="assistant"]:visible').filter({hasText:'Working through this.'}).waitFor();
  await dock('Classroom').click();await at('/classroom','classroom');
  await waitForNativeState(page,async id=>{const r=await fetch('/native/tutor/api/sessions/'+encodeURIComponent(id)+'?dt_workspace=');if(!r.ok)return false;const d=await r.json();return (d.messages||[]).some(m=>m.role==='assistant'&&JSON.stringify(m).includes('Synthetic background verification completed.'));},conversationPath.split('/').pop(),{timeout:20000});
  await dock('Chat').click();await at(conversationPath,'tutor');
  await page.locator('[data-chat-message-role="assistant"]:visible').filter({hasText:'Synthetic background verification completed.'}).waitFor({timeout:20000});await page.getByRole('button',{name:'Stop generating',exact:true}).waitFor({state:'hidden'});
  assert.equal(await page.locator('[data-chat-message-role="user"]:visible').filter({hasText:'CONTINUOUS_BACKGROUND_ACCEPTANCE'}).count(),1);
  fs.writeFileSync(path.join(out,'continuous-work-acceptance.json'),JSON.stringify({partialNativeStream:true,completedWhileOtherEngineVisible:true,originalTranscriptResumed:true,singleUserTurn:true,limit:'Synthetic delayed native Chat turn only; full Classroom generation/jobs and account provider limits remain.'},null,2),{flag:'wx'});
  console.log('PASS native running work: partial streamed Chat turn completes across Classroom and resumes once');
 }
 await verifyNativeAction(page);
 assert.deepEqual(documents,[]);assert.deepEqual(handoffs,[]);assert.deepEqual(errors,[]);
 const boundaryFailure=error=>{const location=String(error.stack).match(/(check-(?:native-context|context-navigation|native-modules|material-resolution|material-selection)\.cjs:\d+:\d+)/);if(location)console.error('Native boundary assertion: '+location[1]);if(['number','boolean'].includes(typeof error.actual))console.error('Native boundary actual='+error.actual+', expected='+error.expected);throw error;};
 if(process.env.SAVED_MASTERY_UI_CHECKS==='1')await require('./check-saved-mastery-ui.cjs').exerciseSavedMasteryUi({page,shell,out,dock,at,conversationPath});
 if(process.env.SAVED_VIDEO_UI_CHECKS==='1')await require('./check-saved-video-ui.cjs').exerciseSavedVideoUi({page,shell,out,dock,at,conversationPath});
 if(process.env.KNOWLEDGE_UI_CHECKS==='1')await require('./check-knowledge-ui.cjs').exerciseKnowledgeUi({page,shell,out,dock,at,conversationPath});
 if(process.env.SAVED_BOOK_UI_CHECKS==='1')await require('./check-saved-book-ui.cjs').exerciseSavedBookUi({page,shell,out,dock,at,conversationPath});
 if(process.env.CHAT_RECOVERY_CHECKS==='1')await require('./check-chat-recovery.cjs').exerciseChatRecovery({page,shell,out,dock,at,conversationPath});
 if(process.env.SETTINGS_SYNC_CHECKS==='1')await require('./check-settings-sync.cjs').exerciseSettingsSync({page,out,call,dock,at,conversationPath}).catch(error=>{console.error('Settings assertion location: '+(String(error.stack).match(/check-settings-sync\.cjs:(\d+:\d+)/)||[])[1]);if(['number','boolean','string'].includes(typeof error.actual))console.error('Settings assertion actual='+String(error.actual).slice(0,100)+', expected='+String(error.expected).slice(0,100));throw error;});
 if(process.env.UI_BRANDING_AUDIT)await require('./check-ui-inventory.cjs').exerciseUiInventory({page,out,dock,at,conversationPath}).catch(error=>{console.error('UI inventory location: '+(String(error.stack).match(/check-ui-inventory\.cjs:(\d+:\d+)/)||[])[1]);throw error;});
 if(process.env.UI_COHERENCE_CHECKS)await require('./check-ui-coherence.cjs').exerciseUiCoherence({page,out,dock,at,conversationPath});
 if(process.env.UI_TOOL_PERMISSION_CHECKS)await require('./check-tool-permissions.cjs').exerciseToolPermissions({page,out,conversationPath});
 if(process.env.MATERIAL_RESOLUTION_CHECKS==='1')await require('./check-material-resolution.cjs').exerciseMaterialResolution({page,out,call,conversationPath}).catch(boundaryFailure);
 if(process.env.CONTEXT_RESOLUTION_CHECKS==='1')await require('./check-native-context.cjs').exerciseNativeContext({page,out,call,conversationPath}).catch(boundaryFailure);
 const documentsCheck=process.env.KNOWLEDGE_MODULE_CHECKS==='1'?await require('./check-native-documents.cjs').exerciseNativeDocuments({page,out,dock,at}):null;
 const calendar=process.env.CALENDAR_MODULE_CHECKS==='1'?await require('./check-native-calendar.cjs').exerciseNativeCalendar({page,out,dock,at}):null;
 if(process.env.NATIVE_MODULE_CHECKS==='1')await require('./check-native-modules.cjs').exerciseNativeModules({page,out,dock,at}).catch(boundaryFailure);
 if(calendar)await calendar.afterRestart();
 if(documentsCheck)await documentsCheck.afterRestart();
 if(process.env.SKILL_LIBRARY_CHECKS==='1')await require('./check-skill-library.cjs').exerciseSkillLibrary({page,out});
 if(process.env.CONTINUOUS_SCROLL_CHECKS==='1')await require('./check-continuous-scroll.cjs').exerciseContinuousScroll({page,out,dock,composer,at,conversationPath});
 if(process.env.CONTINUOUS_EXPIRY_CHECKS==='1')await require('./check-continuous-expiry.cjs').exerciseContinuousExpiry({page,shell,out,dock,composer,at,conversationPath});
 if(process.env.CONTINUOUS_STATE_CHECKS==='1'){
  await require('./check-continuous-state.cjs').exerciseContinuousState({page,shell,out,dock,composer,at,enter:async target=>{
   tracking=false;await page.goto(shell+target,{waitUntil:'domcontentloaded'});await composer().waitFor();await page.evaluate(()=>{window.__continuousFrame=document.getElementById('merge-desktop-root');});tracking=true;
  }}).catch(error=>{console.error('State check location: '+(String(error.stack).match(/check-continuous-state\.cjs:(\d+:\d+)/)||[])[1]);if(['boolean','number'].includes(typeof error.actual))console.error('State actual='+error.actual+', expected='+error.expected);throw error;});
  assert.deepEqual(documents,[]);assert.deepEqual(handoffs,[]);assert.deepEqual(errors,[]);
 }
 if(process.env.CONTINUOUS_APPEARANCE_CHECKS==='1'){
  await require('./check-continuous-appearance.cjs').exerciseContinuousAppearance({page,shell,out,dock,at}).catch(error=>{console.error('Appearance check location: '+(String(error.stack).match(/check-continuous-appearance\.cjs:(\d+:\d+)/)||[])[1]);console.error('Appearance assertion: '+error.message);throw error;});
  assert.deepEqual(documents,[]);assert.deepEqual(handoffs,[]);assert.deepEqual(errors,[]);
 }
 if(process.env.CONTINUOUS_ASSET_FAILURE_CHECKS==='1')await require('./check-continuous-assets.cjs').exerciseContinuousAssets(page,shell,out);
 if(process.env.CONTINUOUS_STATE_CHECKS==='1'||process.env.CONTINUOUS_APPEARANCE_CHECKS==='1'){
  // Deliberate direct entry resumes the General conversation for durable reload.
  tracking=false;await page.goto(shell+conversationPath+'?dt_workspace=',{waitUntil:'domcontentloaded'});
 }
 tracking=false;await page.reload({waitUntil:'domcontentloaded'});await page.locator('[data-chat-message-role="assistant"]:visible').filter({hasText:'Synthetic transport verification completed.'}).last().waitFor();
 assert.equal((await call('/connections/restore',{review:learning.review})).status,200);
 fs.writeFileSync(path.join(out,'continuous-frontend-acceptance.json'),JSON.stringify({visits,documentRequests:documents,ssoHandoffs:handoffs,pageErrors:errors,sharedFrameRetained:true,tutorDraftRetained:true,classroomDraftRetained:true,backForward:true,originalSettingsGuard:true,nativeStreamedSyntheticReply:true,replyAcrossEnginesAndReload:true,nativeActionOriginalResponse:true,limit:'Bounded current personal-workspace profile; expanded checks have separate receipts. Full optional runtime/parity, old-origin browser data and owner visual approval remain.'},null,2),{flag:'wx'});
 console.log('PASS joined native UI: persistent frame, both drafts, Back/Forward, Settings guard, streamed native reply/reload, original native action; zero cross-engine document requests or SSO');
};

async function verifyNativeAction(page) {
 const result=await page.evaluate(async()=>{
  const {csrfToken}=await (await fetch('/gateway/auth/csrf')).json();
  const response=await fetch('/gateway/engines/classroom/actions/delete-workspace',{
   method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrfToken},
   body:JSON.stringify({id:'missing-synthetic-session'})
  });
  return {status:response.status,type:response.headers.get('content-type'),body:await response.text()};
 });
 assert.equal(result.status,200);
 assert.ok(result.type.startsWith('text/x-component'));
 assert.ok(result.body.includes('deleted'));
 console.log('PASS Classroom action manifest and original response for absent synthetic session');
}
