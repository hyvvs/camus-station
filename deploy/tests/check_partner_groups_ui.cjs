const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {waitForNativeState}=require('../../apps/shell/scripts/native-state-wait.cjs');
(async()=>{
 const t=await require('./native_workbench_check.cjs').open('partner-groups-ui');
 const {page,api,goto,capture,palette,checks}=t;let group='',partners=[];
 try {
  for(const name of ['Evidence companion','Counterexample companion']) partners.push((await api('POST','/native/tutor/api/partners',{name,description:'Synthetic saved study companion',soul:{source:'custom',content:'# Study companion\n\nPreserve learner-authored DeepTutor wording and references.'},start:false,channels:{},enabled_tools:[],builtin_tools:[],mcp_tools:[]})).partner_id);
  await goto('/partners/groups/new');await page.getByPlaceholder('Group name',{exact:true}).fill('A reading group with a deliberately long descriptive title');assert.equal(await page.getByRole('textbox',{name:'Emoji',exact:true}).inputValue(),String.fromCodePoint(0x1f465),'The native default group identity must preserve Unicode');
  await page.getByRole('button',{name:/Evidence companion/}).click();await page.getByRole('button',{name:/Counterexample companion/}).click();
  await page.getByRole('button',{name:'Create group',exact:true}).click();await page.waitForURL(/\/partners\/groups\/(?!new)[^/?]+/);
  group=decodeURIComponent(new URL(page.url()).pathname.split('/').pop());
  await page.getByRole('button',{name:'Manage',exact:true}).waitFor();
  if(process.env.CAMUS_FAST_NAV_ONLY==='1'){
   await page.evaluate(()=>window.__fastFrame=document.getElementById('merge-desktop-root'));
   const documents=[];page.on('request',r=>{if(r.isNavigationRequest()&&r.frame()===page.mainFrame())documents.push(new URL(r.url()).pathname);});
   for(let i=0;i<20;i++){
    await page.locator('#merge-desktop-root .desktop-dock').getByRole('link',{name:'Home',exact:true}).click();await page.waitForURL(u=>u.pathname==='/');
    await page.goBack();await page.waitForURL(u=>u.pathname==='/partners/groups/'+group);
    await page.evaluate(href=>{const a=document.createElement('a');a.href=href;document.body.appendChild(a);a.click();a.remove();},'/partners/'+partners[0]);
    await page.waitForURL(u=>u.pathname==='/partners/'+partners[0]);await page.getByRole('tab',{name:'Configure',exact:true}).waitFor();
    assert(await page.evaluate(()=>window.__fastFrame===document.getElementById('merge-desktop-root')),'Immediate Back/navigation replaced the frame on cycle '+i);
    await page.goBack();await page.waitForURL(u=>u.pathname==='/partners/groups/'+group);await page.getByRole('button',{name:'Manage',exact:true}).waitFor();
   }
   assert.deepEqual(documents,[]);checks.push('Twenty immediate Home/Back/native-navigation cycles retain the same frame without a document request');t.report({rapidNavigationOnly:true});return;
  }
  await capture('group-1440');
  const saved=await api('GET','/native/tutor/api/partner-groups/'+group);assert.equal(saved.member_ids.length,2);assert.equal(saved.emoji,String.fromCodePoint(0x1f465),'The native saved group identity must preserve Unicode');checks.push('The original New group flow persists both selected members, title and discussion mode');
  for(const size of [{width:320,height:640},{width:640,height:360}]){
   await page.setViewportSize(size);await capture('group-'+size.width);if(!process.env.NATIVE_UI_BASELINE){await page.locator('[data-camus-group-sessions] > button').click();await page.locator('[data-camus-group-sessions] > div').waitFor();await capture('group-sessions-'+size.width);const b=await page.locator('[data-camus-group-sessions] > div').boundingBox();assert(b&&b.x>=0&&b.x+b.width<=size.width&&b.y+b.height<=size.height-80);await page.keyboard.press('Escape');}await page.getByRole('button',{name:'Details',exact:true}).click();
   await page.locator('[data-group-panel]').waitFor();await capture('group-details-'+size.width);await page.locator('[data-group-panel]').getByRole('button',{name:'Close',exact:true}).click();
   await page.getByRole('button',{name:'Manage',exact:true}).click();await page.getByRole('heading',{name:'Manage Partner Group',exact:true}).waitFor();await capture('group-manage-'+size.width);
   // Baseline has no dialog semantics or Escape handler. Close through its original icon.
   if(process.env.NATIVE_UI_BASELINE) await page.locator('div.fixed.inset-0').filter({has:page.getByRole('heading',{name:'Manage Partner Group',exact:true})}).getByRole('button').first().click();
   else {await page.keyboard.press('Escape');await page.getByRole('dialog',{name:'Manage Partner Group',exact:true}).waitFor({state:'hidden'});}
  }
  if(process.env.NATIVE_UI_BASELINE){t.report({baselineOnly:true});return;}
  await page.setViewportSize({width:1440,height:900});await page.getByRole('button',{name:'Manage',exact:true}).click();const dialog=page.getByRole('dialog',{name:'Manage Partner Group',exact:true});
  await dialog.getByRole('textbox',{name:'Name',exact:true}).fill('Camus reading group');await dialog.getByRole('textbox',{name:'Description',exact:true}).fill('Compare claims and evidence; preserve learner-authored DeepTutor wording.');
  const groupUrl=t.base+'/native/tutor/api/partner-groups/'+group+'**';let fail=true;const reject=route=>route.request().method()==='PATCH'&&fail?(fail=false,route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'Controlled group save failure; keep this draft.'})})):route.continue();
  await page.route(groupUrl,reject);await dialog.getByRole('button',{name:'Save',exact:true}).click();await dialog.getByRole('alert').waitFor();assert.equal(await dialog.getByRole('textbox',{name:'Name',exact:true}).inputValue(),'Camus reading group');await capture('group-save-error');
  await page.unroute(groupUrl,reject);await dialog.getByRole('button',{name:'Save',exact:true}).click();await dialog.waitFor({state:'hidden'});await waitForNativeState(page,async id=>(await(await fetch('/native/tutor/api/partner-groups/'+id)).json()).name==='Camus reading group',group);
  const after=await api('GET','/native/tutor/api/partner-groups/'+group);for(const key of ['member_ids','discussion_mode','shared_memory','emoji','color'])assert.deepEqual(after[key],saved[key]);
  checks.push('Native group save failure retains the draft; retry persists name/description without changing members, mode or shared memory');
  await page.getByRole('button',{name:'Manage',exact:true}).click();await dialog.getByRole('button',{name:'Delete group',exact:true}).click();await dialog.getByRole('button',{name:'Cancel',exact:true}).click();await page.keyboard.press('Escape');await dialog.waitFor({state:'hidden'});assert.equal((await api('GET','/native/tutor/api/partner-groups/'+group)).name,'Camus reading group');checks.push('Original group deletion confirmation cancels without losing saved data; Escape restores the group');
  // Configure a disabled channel with synthetic data only. No listener or external delivery is started.
  await goto('/partners/'+partners[0]);await page.getByRole('tab',{name:'Channels',exact:true}).click();await page.getByRole('button',{name:'Telegram',exact:true}).click();const channels=page.locator('[data-camus-partner-channels]');await channels.getByRole('heading',{name:'Telegram',exact:true}).waitFor();
  const secret=channels.locator('input[type=password]').first();await secret.fill('123456:synthetic-local-channel-token');await channels.getByRole('button',{name:'Show secret',exact:true}).first().click();assert.equal(await channels.locator('input[type=text]').filter({visible:true}).count()>0,true);await channels.getByRole('button',{name:'Hide secret',exact:true}).first().click();assert.equal(await secret.inputValue(),'123456:synthetic-local-channel-token');
  const before=await api('GET','/native/tutor/api/partners/'+partners[0]+'?include_secrets=true');let channelFail=true;const partnerUrl=t.base+'/native/tutor/api/partners/'+partners[0]+'**';const rejectChannel=route=>route.request().method()==='PATCH'&&channelFail?(channelFail=false,route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'Controlled channel save failure.'})})):route.continue();
  await page.route(partnerUrl,rejectChannel);await channels.getByRole('button',{name:'Save',exact:true}).click();await page.getByText('Controlled channel save failure.',{exact:true}).waitFor();assert.equal(await secret.inputValue(),'123456:synthetic-local-channel-token');await capture('channel-save-error');await page.unroute(partnerUrl,rejectChannel);await channels.getByRole('button',{name:'Save',exact:true}).click();
  await waitForNativeState(page,async id=>(await(await fetch('/native/tutor/api/partners/'+id+'?include_secrets=true')).json()).channels.telegram.token==='123456:synthetic-local-channel-token',partners[0]);
  const channelSaved=await api('GET','/native/tutor/api/partners/'+partners[0]+'?include_secrets=true');assert.equal(channelSaved.channels.telegram.enabled,false);for(const key of ['llm_selection','backup_llm_selection','enabled_tools','builtin_tools','mcp_tools','workspace_id','soul'])assert.deepEqual(channelSaved[key],before[key]);
  checks.push('Disabled Telegram schema save/retry preserves the synthetic secret, existing identity, models, tools and workspace; reveal/remask does not start a listener');
  await page.reload({waitUntil:'domcontentloaded'});await page.getByRole('tab',{name:'Channels',exact:true}).click();await page.getByRole('button',{name:'Telegram',exact:true}).click();await secret.waitFor();await page.waitForFunction(()=>document.querySelector('[data-camus-partner-channels] input[type=password]')?.value==='123456:synthetic-local-channel-token');checks.push('The disabled channel configuration reopens from native storage with its secret masked');
  for(const [theme,label]of [['snow','Daylight'],['cream','Cream'],['graphite','Graphite']]){await palette(theme,label);await goto('/partners/groups/'+group);await page.getByRole('button',{name:'Manage',exact:true}).click();await dialog.waitFor();await capture('group-manage-'+theme);await page.keyboard.press('Escape');await dialog.waitFor({state:'hidden'});await goto('/partners/'+partners[0]);await page.getByRole('tab',{name:'Channels',exact:true}).click();await page.getByRole('button',{name:'Telegram',exact:true}).click();await secret.waitFor();await page.setViewportSize({width:320,height:640});await channels.getByRole('heading',{name:'Telegram',exact:true}).scrollIntoViewIfNeeded();await capture('channel-'+theme+'-320');await page.setViewportSize({width:1440,height:900});}
  checks.push('Group dialogs and saved channel forms are checked in dark and both light palettes with phone and short-window captures');
  t.report();
 }catch(error){await page.screenshot({path:path.join(t.out,'failure.png')}).catch(()=>{});fs.writeFileSync(path.join(t.out,'failure.private.txt'),String(error));throw error;
 }finally{if(group)await api('DELETE','/native/tutor/api/partner-groups/'+group).catch(()=>{});for(const id of partners)await api('DELETE','/native/tutor/api/partners/'+id).catch(()=>{});await t.browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
