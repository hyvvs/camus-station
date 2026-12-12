const {waitForNativeState} = require('./native-state-wait.cjs');
// Isolated production route/state inventory. Never drives the owner's browser.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
module.exports.exerciseUiInventory=async({page,out,dock,at,conversationPath})=>{
 if(process.env.UI_BRANDING_AUDIT==='reading')return require('./check-reading-ui.cjs').exerciseReadingUi({page,out,conversationPath});
 if(process.env.UI_BRANDING_AUDIT==='classroom')return require('./check-classroom-ui.cjs').exerciseClassroomUi({page,out,dock,at,conversationPath});
 const baseline=process.env.UI_BRANDING_AUDIT==='baseline',rows=[],findings=[];
 const routes=JSON.parse(process.env.UI_AUDIT_ROUTES),settings=require('../lib/settings-routes.json');
 const targets=baseline?[{engine:'tutor',path:'/settings/general'},{engine:'tutor',path:'/settings/agent-hermes'},{engine:'tutor',path:conversationPath},{engine:'classroom',path:'/classroom'},{engine:'tutor',path:'/co-writer'}]:[
 ...routes.filter(r=>!r.path.includes('[')&&!['/session-handoff','/handoff','/workbench/new','/sandbox-lab','/generation-preview','/pbl-v3'].includes(r.path)),
 ...settings.filter(r=>!r.alias&&r.engine!=='shell').map(r=>({engine:r.engine,path:r.engine==='classroom'?'/classroom'+r.path.slice(1):r.path})),
 {engine:'tutor',path:conversationPath}];
 const unique=process.env.UI_BRANDING_AUDIT==='probe'?[]:[...new Map(targets.map(r=>[r.path,r])).values()];
 const navigate=async href=>{await page.evaluate(href=>{const a=document.createElement('a');a.href=href;document.body.appendChild(a);a.click();a.remove();},href);await page.waitForTimeout(500);await page.locator('.workspace-opening').waitFor({state:'hidden',timeout:30000});await page.waitForTimeout(250);
  if(href.startsWith('/classroom#settings/')){const section=href.split('#settings/')[1];await page.waitForFunction(section=>!!document.querySelector('[data-settings-engine="classroom"][data-settings-active="'+section+'"]')||!!document.querySelector('[data-settings-engine="classroom"][data-camus-unavailable="'+section+'"]'),section,{timeout:15000});
   const unavailable=page.locator('[data-camus-runtime-prerequisite]');if(await unavailable.count())assert.ok(await unavailable.getByRole('link',{name:'View runtime status',exact:true}).isVisible());}
 };
 const inspect=async(route,state)=>{
  await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
  const result=await page.evaluate(()=>{
   const issues=[],visible=e=>e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})&&!e.closest('[inert],[hidden],[aria-hidden="true"]');
   const exempt=e=>e.closest('script,style,pre,code,textarea,[contenteditable],[data-chat-message-role],[data-camus-attribution],canvas,svg,.tiptap,.ProseMirror');
   const old=/DeepTutor|OpenMAIC|\bDito\b|\b(?:MAIC Agent|agent MAIC)\b/,walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
   while(walker.nextNode()){const node=walker.currentNode,e=node.parentElement;if(!e||!visible(e)||exempt(e))continue;const text=node.nodeValue.trim();if(old.test(text)&&!/^https?:\/\//.test(text))issues.push({kind:'brand-text',text:text.slice(0,200)});}
   for(const e of document.querySelectorAll('[title],[aria-label],[alt],[placeholder]'))if(visible(e)&&!exempt(e))for(const attr of ['title','aria-label','alt','placeholder']){const text=e.getAttribute(attr);if(text&&old.test(text))issues.push({kind:'brand-attribute',attr,text:text.slice(0,200)});}
   if(document.documentElement.scrollWidth>innerWidth+1)issues.push({kind:'document-overflow',width:document.documentElement.scrollWidth,viewport:innerWidth});
   const controls=[...document.querySelectorAll('button,a,input,select,textarea,[role="tab"],[role="menuitem"]')].filter(e=>visible(e)&&!exempt(e)).map(e=>({tag:e.tagName,role:e.getAttribute('role'),name:e.getAttribute('aria-label')||e.getAttribute('title')||e.textContent?.trim().slice(0,100)||e.getAttribute('placeholder')||'',disabled:e.disabled||e.getAttribute('aria-disabled')==='true'}));
   return {issues,controls,engine:document.documentElement.dataset.mergeNative,title:document.title,frame:window.__continuousFrame===document.getElementById('merge-desktop-root'),mainText:document.querySelector('#merge-native-content:not([hidden]),.desktop-main')?.textContent?.trim().length||0};
  });
  if(route==='/'&&state==='entry'){
   const home=await page.evaluate(()=>({hour:new Date().getHours(),greeting:document.querySelector('.home-heading h1')?.textContent}));
   const expected=home.hour<5||home.hour>=22?'Welcome back':home.hour<12?'Good morning':home.hour<17?'Good afternoon':'Good evening';
   assert.equal(home.greeting?.split(', ')[0],expected,'Home and Chat must use matching local time boundaries');
  }
  if(route==='/classroom'&&state==='entry'){
   const home=page.locator('.home-page');
   await home.locator('.home-slogan').filter({hasText:'What would you like to learn?'}).waitFor();
   assert.doesNotMatch(await home.innerText(),/\b1 slides\b/);
  }
  const hiddenChrome=await page.evaluate(()=>{const modal=[...document.querySelectorAll('dialog[open],[role="dialog"]:not([aria-modal="false"]):not([data-camus-settings])')].some(e=>e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})&&(e.tagName==='DIALOG'||e.getAttribute('aria-modal')==='true'||e.dataset.state==='open'));return {modal,hidden:!modal&&!document.querySelector('.desktop-header')?.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})};});if(hiddenChrome.hidden){result.issues.push({kind:'app-chrome-hidden-without-modal'});result.chromeDiagnostics=await page.evaluate(()=>({customModal:document.documentElement.dataset.camusModal,nativeMatch:document.body.matches(':has([role="dialog"][data-state="open"]:not([data-camus-settings="true"]))'),header:{visibility:getComputedStyle(document.querySelector('.desktop-header')).visibility,display:getComputedStyle(document.querySelector('.desktop-header')).display,opacity:getComputedStyle(document.querySelector('.desktop-header')).opacity},dialogs:[...document.querySelectorAll('[role="dialog"],dialog[open]')].map(e=>({label:e.getAttribute('aria-label'),modal:e.getAttribute('aria-modal'),state:e.dataset.state,settings:e.dataset.camusSettings,visible:e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}),className:e.className?.toString().slice(0,200)}))}));await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));result.chromeDiagnostics.afterPaintVisible=await page.locator('.desktop-header').evaluate(e=>e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}));}if(hiddenChrome.modal&&/^(entry|narrow|palette-)/.test(state))result.issues.push({kind:'unexpected-modal-in-entry-state'});
  if(!result.frame)result.issues.push({kind:'frame-replaced'});if(/DeepTutor|OpenMAIC|\b(?:MAIC Agent|agent MAIC)\b/.test(result.title))result.issues.push({kind:'brand-title',text:result.title});
  const unnamed=await page.getByRole('button',{name:'',exact:true}).evaluateAll(nodes=>nodes.filter(e=>e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})&&!e.closest('[inert],[hidden],[aria-hidden="true"]')).map(e=>({kind:'unnamed-button',context:e.outerHTML.slice(0,350)})));result.issues.push(...unnamed);
  const switches=await page.getByRole('switch',{name:'',exact:true}).evaluateAll(nodes=>nodes.filter(e=>e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})&&!e.closest('[inert],[hidden]')).map(e=>({kind:'unnamed-switch',context:e.outerHTML.slice(0,250)})));result.issues.push(...switches);
  for(const role of ['textbox','combobox','checkbox','radio','slider','spinbutton','searchbox','link','tab','menuitem','menuitemcheckbox','menuitemradio','option','listbox']){const empty=await page.getByRole(role,{name:'',exact:true}).evaluateAll(nodes=>nodes.filter(e=>e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})&&!e.closest('[inert],[hidden],[contenteditable],.monaco-editor')).map(e=>({kind:'unnamed-control',tag:e.tagName,context:e.outerHTML.slice(0,350)})));result.issues.push(...empty.map(issue=>({...issue,role})));}
  const viewport=page.viewportSize();for(const issue of result.issues)findings.push({route,state,viewport,...issue});rows.push({route,state,viewport,...result});
  const name='ui-inventory-'+String(rows.length).padStart(3,'0')+'-'+viewport.width;await page.screenshot({path:path.join(out,name+'.png'),animations:'disabled'});
  if(process.env.UI_AUDIT_CONTRAST==='1'&&viewport.width===1440)await require('./check-home.cjs').sampleTextBackground(page,out,name);
  fs.writeFileSync(path.join(out,'ui-inventory-progress.json'),JSON.stringify({baseline,rows,findings},null,2));
  console.log('UI AUDIT '+route+' '+state+' '+viewport.width+': '+result.issues.length+' findings, '+result.controls.length+' controls');
 };
 await page.emulateMedia({reducedMotion:'reduce'});
 if(!baseline){
  // Reproduce the retained Settings -> other engine -> plain Classroom race
  // before spending time on the route inventory. No native settings are saved.
  await navigate('/classroom#settings/providers');await navigate('/settings/general');await navigate('/classroom');
  await page.getByRole('button',{name:'New folder',exact:true}).waitFor();
  assert.equal(await page.locator('[data-camus-settings="true"]:visible').count(),0,'Plain Classroom must close retained Settings');
  console.log('PASS native Classroom settings retention: exact section after cross-engine return; plain launcher closes it');
 }

 for(const row of unique){await page.setViewportSize({width:1440,height:900});await navigate(row.path);await inspect(row.path,'entry');
  if(!baseline){await page.setViewportSize({width:390,height:844});await page.waitForTimeout(120);await inspect(row.path,'narrow');}
 }
 if(!baseline){
  for(const item of [{route:'/space/skills',name:'New skill'},{route:'/learning/reading',name:'New collection'},{route:'/notebooks',name:'New collection'},{route:'/learning/books',name:'New book'},{route:'/classroom',name:'New folder'}]){
   await page.setViewportSize({width:1440,height:900});await navigate(item.route);const trigger=page.getByRole('button',{name:item.name,exact:true}).first();await trigger.waitFor();await trigger.click();await page.waitForTimeout(300);
   const folderDraft='Camus resize check';
   if(item.name==='New folder')await page.getByRole('textbox',{name:'Folder name',exact:true}).fill(folderDraft);
   for(const size of [{width:1440,height:900},{width:390,height:844}]){await page.setViewportSize(size);if(item.name==='New folder')assert.equal(await page.getByRole('textbox',{name:'Folder name',exact:true}).inputValue(),folderDraft,'Native folder name survives its responsive container change');await inspect(item.route,'open-'+item.name);}

   const modal=page.locator('[role="dialog"]:not([aria-modal="false"]):not([data-camus-settings]):visible,dialog[open]:visible').last();
   if(await modal.count()){
    await page.keyboard.press('Escape');await page.waitForTimeout(150);
    if(await modal.isVisible()){
     findings.push({route:item.route,state:item.name,kind:'escape-does-not-dismiss'});
     const cancel=modal.getByRole('button',{name:/^(Cancel|Close|Not now)$/}).first();
     if(await cancel.count())await cancel.click();else {const last=modal.locator('button').last();if(await last.count())await last.click();}
    }
    await modal.waitFor({state:'hidden',timeout:3000});
   }
  }
  await page.setViewportSize({width:1440,height:900});await navigate('/classroom');await page.getByRole('button',{name:'New folder',exact:true}).click();
  const pendingName='Camus pending resize';await page.getByRole('textbox',{name:'Folder name',exact:true}).fill(pendingName);
  let release,started;const held=new Promise(resolve=>release=resolve),requestStarted=new Promise(resolve=>started=resolve);let createRequests=0;
  const delayed=async route=>{if(route.request().method()!=='POST')return route.continue();createRequests++;started();await held;await route.continue();};
  await page.route('**/api/folders',delayed);
  try{
   const response=page.waitForResponse(r=>new URL(r.url()).pathname==='/api/folders'&&r.request().method()==='POST');await page.getByRole('button',{name:'Create',exact:true}).click();await requestStarted;
   for(const size of [{width:390,height:844},{width:1440,height:900}]){await page.setViewportSize(size);const field=page.getByRole('textbox',{name:'Folder name',exact:true});await field.waitFor();assert.equal(await field.inputValue(),pendingName);assert.equal(await page.getByRole('button',{name:'Create',exact:true}).isDisabled(),true,'Original pending creation must stay disabled across remount');await field.press('Enter');assert.equal(createRequests,1,'Resize must not allow a duplicate submit');await inspect('/classroom','folder-pending-create');}
   release();const saved=await response;assert.equal(saved.status(),200);const folder=(await saved.json()).folder;assert.ok(folder.id);assert.equal(folder.name,pendingName);
   await page.getByRole('textbox',{name:'Folder name',exact:true}).waitFor({state:'hidden'});
   const deleted=await page.evaluate(async id=>(await fetch('/api/folders/'+encodeURIComponent(id),{method:'DELETE'})).status,folder.id);assert.ok([200,204].includes(deleted));
   const folders=await page.evaluate(async()=>(await(await fetch('/api/folders')).json()).folders);assert.ok(!folders.some(f=>f.id===folder.id));assert.equal(createRequests,1);
   console.log('PASS original folder create/readback/delete; name and pending state survive both resize directions; Enter cannot duplicate the held real request');
  }finally{release();await page.unroute('**/api/folders',delayed);}
  await page.setViewportSize({width:1440,height:900});await navigate('/space/skills');
  const creator=page.getByText('skill-creator',{exact:true}).first();await creator.waitFor();await creator.click();await page.waitForTimeout(300);await inspect('/space/skills','builtin-detail');
  const viewer=page.getByRole('dialog').last();await viewer.waitFor();await page.keyboard.press('Escape');await page.waitForTimeout(150);if(await viewer.isVisible()){findings.push({route:'/space/skills',state:'builtin-detail',kind:'escape-does-not-dismiss'});await viewer.locator('button').last().click();}
  // Every original legacy logo URL must decode to the canonical Camus asset.
  const assets=process.env.UI_AUDIT_ASSETS?JSON.parse(process.env.UI_AUDIT_ASSETS):require('../lib/native-branding.json').assets;
  for(const row of assets){const same=await page.evaluate(async row=>{const bytes=async url=>new Uint8Array(await(await fetch(url)).arrayBuffer());const [actual,canonical]=await Promise.all([bytes('/'+row.path),bytes('/desktop/brand/'+row.canonical)]);return actual.length===canonical.length&&actual.every((v,i)=>v===canonical[i]);},row);assert.equal(same,true,'Canonical native logo '+row.path);}
 }
 await page.setViewportSize({width:1440,height:900});await navigate(conversationPath);
 // Original answerer menu and side-chat default names are dynamic system copy.
 const mode=page.getByRole('button',{name:/^Mode/}).first();if(await mode.isVisible()){await mode.click();await inspect(conversationPath,'mode-menu');await page.keyboard.press('Escape');}
 if(!baseline){
  const themes=require('../lib/themes.json'),originalTheme=await page.evaluate(async()=>((await(await fetch('/gateway/desktop')).json()).appearance?.theme||'graphite'));
  const pick=async id=>{await page.setViewportSize({width:1440,height:900});await navigate('/settings/appearance');const theme=themes.find(row=>row.id===id);await page.locator('[data-appearance-panel]').getByRole('button',{name:theme.name+' '+theme.detail,exact:true}).click();await waitForNativeState(page,async id=>((await(await fetch('/gateway/desktop')).json()).appearance?.theme||'graphite')===id,id);};
  for(const id of ['snow','cream']){await pick(id);for(const route of ['/learning/reading/materials','/settings/tools','/classroom#settings/token-plan','/admin/users']){await navigate(route);for(const size of [{width:1440,height:900},{width:390,height:844}]){await page.setViewportSize(size);await inspect(route,'palette-'+id);}}}
  await pick(originalTheme);await navigate(conversationPath);
 }
 await page.emulateMedia({reducedMotion:'no-preference'});
 fs.writeFileSync(path.join(out,process.env.UI_BRANDING_AUDIT==='probe'?'ui-inventory-probe.json':'ui-inventory-acceptance.json'),JSON.stringify({mode:process.env.UI_BRANDING_AUDIT,baseline,routes:unique.length,states:rows.length,findings,scope:'Rendered entry/narrow states, original dialogs/mode menu and focused Daylight/Paper routes; each control is inventoried, not implicitly claimed exercised. Source literal/resource/assets coverage is separately checked.'},null,2));
 if(!baseline)assert.deepEqual(findings,[],'Every recorded system-branding/layout finding must be resolved');
 console.log('PASS production UI inventory '+process.env.UI_BRANDING_AUDIT+': '+unique.length+' routes, '+rows.length+' states, '+findings.length+' findings');
 if(process.env.UI_CLASSROOM_CHECKS==='1')await require('./check-classroom-ui.cjs').exerciseClassroomUi({page,out,conversationPath});
};
