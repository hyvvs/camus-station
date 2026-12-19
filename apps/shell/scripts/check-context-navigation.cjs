const {waitForNativeState} = require('./native-state-wait.cjs');
// Real native view navigation and account metadata; no browser response stubs.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
module.exports.exerciseContextNavigation=async({page,out,conversationPath,workspace,call})=>{
 const browser=page.context().browser(),origin=new URL(page.url()).origin;
 const context=await browser.newContext({storageState:await page.context().storageState()});
 const documents=[],handoffs=[],errors=[];let tracking=false;
 const target=await context.newPage();
 await context.route('**/*',route=>new URL(route.request().url()).origin===origin?route.continue():route.abort());
 target.on('pageerror',e=>errors.push(e.name));target.on('request',r=>{const u=new URL(r.url());if(tracking&&r.isNavigationRequest()&&r.frame()===target.mainFrame())documents.push(u.pathname);if(tracking&&u.pathname.startsWith('/gateway/auth/sso/'))handoffs.push(u.pathname);});
 const dock=name=>target.locator('.desktop-dock a[aria-label="'+name+'"]');
 const composer=()=>target.locator('#merge-native-content textarea:visible').first();
 const selected=async(id,kind='workspace')=>waitForNativeState(target,async({id,kind})=>{const r=await fetch('/gateway/study-context',{cache:'no-store'});if(!r.ok)return false;const v=await r.json();return v.selection?.reference.kind===kind&&v.selection.reference.id===id;},{id,kind});
 const opened=async()=>{await target.locator('.desktop[data-appearance-ready="true"]').waitFor();await target.locator('.workspace-opening').waitFor({state:'hidden'});};
 const chatReady=async()=>{await target.waitForURL(u=>/^\/chat(?:\/|$)/.test(u.pathname));await target.locator('html[data-merge-native="tutor"]').waitFor();await target.locator('.workspace-opening').waitFor({state:'hidden'});await composer().waitFor();};
 const draftRetained=async()=>{await chatReady();await target.waitForFunction(()=>[...document.querySelectorAll('#merge-native-content textarea')].some(e=>e.getClientRects().length&&e.value==='Keep this scoped draft while other tabs change.'),null,{timeout:5000});assert.equal(await composer().inputValue(),'Keep this scoped draft while other tabs change.');};
 try{
  await target.goto(origin+'/',{waitUntil:'domcontentloaded'});await opened();
  assert.equal(new URL(await dock('Chat').getAttribute('href'),origin).pathname,conversationPath);
  await target.evaluate(()=>{window.__contextFrame=document.getElementById('merge-desktop-root');});tracking=true;
  await dock('Chat').click();await target.waitForURL(u=>u.pathname===conversationPath);await composer().waitFor();
  await dock('Home').click();await target.waitForURL(u=>u.pathname==='/');
  await target.getByRole('link',{name:'Start a chat',exact:true}).click();await target.waitForURL(u=>u.pathname==='/chat'&&u.searchParams.get('dt_workspace')==='');await composer().waitFor();await selected('');
  // A fresh draft must remain fresh after native Settings and history return,
  // even when an older conversation was selected earlier in the same runtime.
  await composer().fill('Keep this new unsent draft through Settings.');
  await dock('Classroom').click();await target.waitForURL(u=>u.pathname==='/classroom');
  await dock('Chat').click();await target.waitForURL(u=>u.pathname==='/chat');
  assert.equal(await composer().inputValue(),'Keep this new unsent draft through Settings.');
  await dock('Settings').click();await target.waitForURL(u=>u.pathname==='/settings/general');
  await target.getByRole('combobox',{name:'Model output language',exact:true}).waitFor();
  await target.goBack();await target.waitForURL(u=>u.pathname==='/chat');
  await target.waitForFunction(()=>[...document.querySelectorAll('#merge-native-content textarea')].some(e=>e.getClientRects().length&&e.value==='Keep this new unsent draft through Settings.'),null,{timeout:5000});
  assert.equal(new URL(target.url()).pathname,'/chat');
  await target.goForward();await target.waitForURL(u=>u.pathname==='/settings/general');
  await dock('Chat').click();await target.waitForURL(u=>u.pathname==='/chat');
  await target.waitForFunction(()=>[...document.querySelectorAll('#merge-native-content textarea')].some(e=>e.getClientRects().length&&e.value==='Keep this new unsent draft through Settings.'),null,{timeout:5000});
  assert.equal(await composer().inputValue(),'Keep this new unsent draft through Settings.');
  await selected('');
  assert.equal(new URL(target.url()).pathname,'/chat');
  assert.equal(await target.locator('[data-chat-message-role]:visible').count(),0);
  console.log('PASS new native draft: prior conversation, Classroom round trip, Settings, Back/Forward and dock return');
  // A deliberate scoped direct entry starts a new document. Subsequent links
  // must retain its scope and frame; it must not load a General conversation.
  tracking=false;await target.goto(origin+'/chat?dt_workspace='+encodeURIComponent(workspace.id),{waitUntil:'domcontentloaded'});await composer().waitFor();await selected(workspace.id);
  await target.evaluate(()=>{window.__contextFrame=document.getElementById('merge-desktop-root');});tracking=true;
  await composer().fill('Keep this scoped draft while other tabs change.');
  await dock('Classroom').click();await target.waitForURL(u=>u.pathname==='/classroom');assert.equal(new URL(await dock('Chat').getAttribute('href'),origin).searchParams.get('dt_workspace'),workspace.id);
  await dock('Chat').click();await draftRetained();
  // This fresh browser has no local native scope and must use the verified
  // saved scope. Opening Home never automatically moves an existing tab.
  const cold=await browser.newContext({storageState:{cookies:(await context.storageState()).cookies,origins:[]}});
  try{
   await cold.route('**/*',route=>new URL(route.request().url()).origin===origin?route.continue():route.abort());const view=await cold.newPage();await view.goto(origin+'/',{waitUntil:'domcontentloaded'});await view.locator('.workspace-opening').waitFor({state:'hidden'});assert.equal(new URL(await view.locator('.desktop-dock a[aria-label="Chat"]').getAttribute('href'),origin).searchParams.get('dt_workspace'),workspace.id);
   await view.goto(origin+'/chat?dt_workspace=',{waitUntil:'domcontentloaded'});await view.locator('#merge-native-content textarea:visible').first().waitFor();await waitForNativeState(view,async()=>{const v=await(await fetch('/gateway/study-context',{cache:'no-store'})).json();return v.selection?.reference.kind==='workspace'&&v.selection.reference.id==='';});
  }finally{await cold.close();}
  const refresh=target.waitForResponse(r=>new URL(r.url()).pathname==='/gateway/study-context'&&r.request().method()==='GET');await target.evaluate(()=>window.dispatchEvent(new Event('focus')));assert.equal((await refresh).status(),200);
  assert.equal(new URL(target.url()).searchParams.get('dt_workspace'),workspace.id);assert.equal(await composer().inputValue(),'Keep this scoped draft while other tabs change.');assert.equal(await target.evaluate(()=>window.__contextFrame===document.getElementById('merge-desktop-root')),true);
  // Another tab wins a genuine CAS race. The current native view remains
  // usable; only an explicit retry may refresh the revision and save again.
  const before=await target.evaluate(async()=>(await(await fetch('/gateway/study-context',{cache:'no-store'})).json()));
  const general={engine:'tutor',kind:'workspace',id:''};const other=await call('/study-context/select',{revision:before.revision,reference:general,workspace:null});assert.equal(other.status,200);
  let writes=0;target.on('request',r=>{if(new URL(r.url()).pathname==='/gateway/study-context/select'&&r.method()==='POST')writes++;});
  const conflict=target.waitForResponse(r=>new URL(r.url()).pathname==='/gateway/study-context/select'&&r.status()===409);await dock('Classroom').click();await target.waitForURL(u=>u.pathname==='/classroom');await dock('Chat').click();await draftRetained();await conflict;
  const notice=target.locator('.workspace-recovery');await notice.getByText('Your study context could not sync. Your current view is still open.',{exact:true}).waitFor();await target.waitForTimeout(300);assert.equal(writes,1,'Conflicting selection must not replay automatically');assert.equal(await composer().inputValue(),'Keep this scoped draft while other tabs change.');
  const retry=target.waitForResponse(r=>new URL(r.url()).pathname==='/gateway/study-context/select'&&r.status()===200);await notice.getByRole('button',{name:'Try again',exact:true}).click();await retry;await notice.waitFor({state:'hidden'});await selected(workspace.id);assert.equal(writes,2);
  assert.deepEqual(documents,[]);assert.deepEqual(handoffs,[]);assert.deepEqual(errors,[]);
  fs.writeFileSync(path.join(out,'context-navigation-acceptance.json'),JSON.stringify({coldHomeResumesSavedConversation:true,explicitStartChatCreatesNewView:true,automaticNativeScopeSelection:true,coldBrowserUsesVerifiedScope:true,explicitGeneralOverridesSavedScope:true,otherTabFocusDoesNotRedirectOrLoseDraft:true,scopedChatAcrossClassroom:true,realConflictPreservesDraft:true,noAutomaticMutationReplay:true,explicitRetryResolvesConflict:true,documentRequests:documents,ssoHandoffs:handoffs,pageErrors:errors,limit:'Tutor scopes/conversations only; composed resource/Classroom context and owner installation remain.'},null,2),{flag:'wx'});
  console.log('PASS context navigation: native resume/new Chat, cold saved scope, explicit General, cross-engine scoped draft and independent existing tabs');
 }finally{await context.close();}
};
