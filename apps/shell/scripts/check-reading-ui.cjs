const {waitForNativeState} = require('./native-state-wait.cjs');
// Saved original Reading collections/sessions/PDF: isolated owned fixtures only.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
module.exports.exerciseReadingUi=async({page,out,conversationPath,extendReading})=>{
 const seedResponses=[];
 const rawApi=(route,method='GET',body)=>page.evaluate(async({route,method,body})=>{
  let payload,headers={};if(body?.pdf){const bytes=Uint8Array.from(atob(body.pdf),c=>c.charCodeAt(0));payload=new FormData();payload.append('file',new Blob([bytes],{type:'application/pdf'}),'camus-reading.pdf');payload.append('filename','camus-reading.pdf');payload.append('mime_type','application/pdf');}else if(body){payload=JSON.stringify(body);headers={'Content-Type':'application/json'};}
  const r=await fetch(route,{method,headers,body:payload});let value;try{value=await r.json();}catch{}return {status:r.status,value};
 },{route,method,body});
 const api=async(...args)=>{const response=await rawApi(...args);seedResponses.push({path:args[0],method:args[1]||'GET',...response});fs.writeFileSync(path.join(out,'reading-ui-api.private.json'),JSON.stringify(seedResponses,null,2));return response;};
 const base='/native/tutor/api/reading',pdf=require('./check-native-documents.cjs').syntheticPdf().toString('base64');
 const material=await api(base+'/materials?dt_workspace=','POST',{pdf});assert.equal(material.status,200);const mid=material.value.material_id;
 const made=await api(base+'/workspaces?dt_workspace=','POST',{title:'Camus reading collection',material_ids:[mid]});assert.equal(made.status,201);const id=made.value.workspace.workspace_id;
 const active=await api(base+'/workspaces/'+id+'/materials/'+mid+'/active?dt_workspace=','PUT');assert.equal(active.status,200);
 const created=await api(base+'/workspaces/'+id+'/sessions?dt_workspace=','POST',{title:'A saved reading conversation',active_material_id:mid});assert.equal(created.status,201);const sid=created.value.session.session_id;
 const loaded=await api(base+'/workspaces/'+id+'?dt_workspace=');assert.equal(loaded.status,200);assert.equal(loaded.value.workspace.active_material_id,mid);assert.ok(loaded.value.sessions.some(s=>s.session_id===sid));
 const label=key=>require('../../../upstream/deeptutor/web/locales/en/app.json')[key]||key;
 const rows=[],findings=[],errors=[];page.on('pageerror',e=>errors.push(e.name+': '+e.message));
 const checkDraft=async kind=>{const started=Date.now();try{await page.waitForFunction(expected=>document.querySelector('.dt-reading-companion textarea')?.value===expected,'A question kept with this document',{timeout:5000});console.log('READING draft restored '+kind+' in '+(Date.now()-started)+'ms');}catch{findings.push({kind,value:await page.locator('.dt-reading-companion textarea:visible').first().inputValue()});}};
 const navigate=async href=>{await page.evaluate(href=>{const a=document.createElement('a');a.href=href;document.body.appendChild(a);a.click();a.remove();},href);await page.locator('.workspace-opening').waitFor({state:'hidden',timeout:30000});await page.waitForTimeout(900);if(href.startsWith('/learning/reading/')&&!href.includes('/folders/')){await page.locator('[data-reading-workspace]').waitFor();await page.locator('[data-reader-unit] canvas').first().waitFor();}};
 const capture=async(route,state)=>{
  await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
  const row=await page.evaluate(()=>{
   const visible=e=>e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})&&!e.closest('[inert],[hidden],[aria-hidden="true"]');
   const main=document.getElementById('merge-native-content'),desk=document.querySelector('[data-reading-workspace]');
   const issues=[];for(const e of document.querySelectorAll('h1,h2,h3,[title],[aria-label],[alt]')){if(!visible(e)||e.closest('pre,code,[data-chat-message-role],.ProseMirror,[data-reader-unit],.dt-reading-navigator li'))continue;const ownText=[...e.childNodes].filter(n=>n.nodeType===Node.TEXT_NODE).map(n=>n.textContent).join(' ');const text=[e.matches('h1,h2,h3')?e.textContent:ownText,e.getAttribute('title'),e.getAttribute('aria-label'),e.getAttribute('alt')].filter(Boolean).join(' ');if(/DeepTutor|OpenMAIC|\bDito\b/.test(text))issues.push({kind:'system-brand',text:text.slice(0,200)});}
   return {viewport:{width:innerWidth,height:innerHeight},width:document.documentElement.scrollWidth,header:document.querySelector('.desktop-header')?.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}),frame:window.__continuousFrame===document.getElementById('merge-desktop-root'),main:main?.getBoundingClientRect().toJSON(),desk:desk?.getBoundingClientRect().toJSON(),text:main?.innerText.slice(0,2000),issues};
  });row.route=route;row.state=state;rows.push(row);
  findings.push(...row.issues.map(x=>({...x,route,state})));if(!row.frame)findings.push({route,state,kind:'frame-replaced'});if(!row.header)findings.push({route,state,kind:'shared-header-hidden'});if(row.width>row.viewport.width+1)findings.push({route,state,kind:'document-overflow'});
  if(row.desk&&(row.desk.left<row.main.left-1||row.desk.top<row.main.top-1||row.desk.right>row.main.right+1||row.desk.bottom>row.main.bottom+1))findings.push({route,state,kind:'desk-outside-workspace'});
  const unnamed=await page.getByRole('button',{name:'',exact:true}).evaluateAll(nodes=>nodes.filter(e=>e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})&&!e.closest('[inert],[hidden],[aria-hidden="true"]')).map(e=>({kind:'unnamed-button',html:e.outerHTML.slice(0,300)})));findings.push(...unnamed.map(x=>({...x,route,state})));
  const name='reading-ui-'+String(rows.length).padStart(3,'0')+'-'+row.viewport.width;await page.screenshot({path:path.join(out,name+'.png'),animations:'disabled'});await require('./check-home.cjs').sampleTextBackground(page,out,name);
  fs.writeFileSync(path.join(out,'reading-ui-progress.json'),JSON.stringify({id,mid,sid,rows,findings},null,2));console.log('READING UI '+state+' '+row.viewport.width+': '+findings.length+' cumulative findings');
 };
 try{
  const routes=['/learning/reading/folders/'+id,'/learning/reading/'+id,'/learning/reading/'+id+'/sessions','/learning/reading/'+id+'/sessions/'+sid];
  for(const route of routes){await page.setViewportSize({width:1440,height:900});await navigate(route+'?dt_workspace=');await capture(route,'entry');await page.setViewportSize({width:390,height:844});await page.waitForTimeout(350);await capture(route,'phone');}
  const route=routes[3];await page.setViewportSize({width:1440,height:900});await navigate(route+'?dt_workspace=');for(const size of [{width:2560,height:1440},{width:1024,height:768},{width:768,height:1024},{width:320,height:640},{width:640,height:360}]){await page.setViewportSize(size);await page.waitForTimeout(300);await capture(route,'saved-session-resize');}
  const sessionRoute=routes[3]+'?dt_workspace=';await page.setViewportSize({width:1440,height:900});await navigate(sessionRoute);
  const companion=()=>page.locator('.dt-reading-companion'),input=()=>companion().locator('textarea:visible').first(),draft='A question kept with this document';
  if(!await companion().isVisible())await page.getByRole('button',{name:label('Open the companion'),exact:true}).click();
  await input().fill(draft);await capture(route,'companion-draft');
  await companion().getByRole('button',{name:label('Put the companion away'),exact:true}).click();await companion().waitFor({state:'hidden'});
  const reopen=page.getByRole('button',{name:label('Open the companion'),exact:true});await reopen.focus();await page.keyboard.press('Enter');await input().waitFor();
  await checkDraft('draft-lost-on-companion-reopen');
  await capture(route,'companion-reopened');
  await page.setViewportSize({width:390,height:844});await page.waitForTimeout(300);await checkDraft('draft-lost-on-resize');await capture(route,'companion-phone');
  await companion().getByRole('button',{name:label('Put the companion away'),exact:true}).click();await companion().waitFor({state:'hidden'});await capture(route,'document-phone');
  await page.getByRole('button',{name:label('Expand contents'),exact:true}).click();const contents=page.locator('.dt-reading-navigator');await contents.waitFor();await capture(route,'contents-phone');
  const annotations=contents.getByRole('tab',{name:new RegExp(label('Annotations'))});if(await annotations.isVisible()){await annotations.click();await capture(route,'annotations-empty');}
  await contents.getByRole('button',{name:label('Close contents'),exact:true}).click();await contents.waitFor({state:'hidden'});
  const more=page.locator('.dt-reading-bar').getByRole('button',{name:label('More'),exact:true});await more.click();await page.getByRole('menu',{name:label('More'),exact:true}).waitFor();await capture(route,'workspace-menu-phone');await page.keyboard.press('Escape');await page.getByRole('menu',{name:label('More'),exact:true}).waitFor({state:'hidden'});
  await page.getByRole('button',{name:label('Open the companion'),exact:true}).click();await input().waitFor();await checkDraft('draft-lost-after-contents-menu');
  await page.setViewportSize({width:1440,height:900});await page.waitForTimeout(300);const focus=companion().getByRole('button',{name:label('Focus reading companion'),exact:true});if(await focus.isVisible()){await focus.click();await capture(route,'companion-focus');await companion().getByRole('button',{name:label('Exit companion focus'),exact:true}).click();}
  await input().fill('');
  const themes=require('../lib/themes.json'),theme=(await api('/gateway/desktop')).value.appearance?.theme||'graphite';
  const pick=async key=>{await page.setViewportSize({width:1440,height:900});await navigate('/settings/appearance');const option=themes.find(t=>t.id===key);await page.locator('[data-appearance-panel]').getByRole('button',{name:option.name+' '+option.detail,exact:true}).click();await waitForNativeState(page,async key=>((await(await fetch('/gateway/desktop')).json()).appearance?.theme||'graphite')===key,key);await navigate(sessionRoute);};
  for(const key of ['snow','cream']){await pick(key);if(!await companion().isVisible())await page.getByRole('button',{name:label('Open the companion'),exact:true}).click();await capture(route,'palette-'+key);await page.setViewportSize({width:390,height:844});await page.waitForTimeout(300);await capture(route,'palette-'+key+'-sheet');await companion().getByRole('button',{name:label('Put the companion away'),exact:true}).click();await page.getByRole('button',{name:label('Expand contents'),exact:true}).click();await capture(route,'palette-'+key+'-contents');await contents.getByRole('button',{name:label('Close contents'),exact:true}).click();}
  await pick(theme);
  if(extendReading)await extendReading({page,out,id,mid,api,capture,route});
  fs.writeFileSync(path.join(out,'reading-ui-baseline.json'),JSON.stringify({states:rows.length,findings,errors,scope:'Original saved PDF/collection/conversation entry and responsive UI only; companion draft/reopen, contents/empty annotations, workspace menu, focus and light palettes are exercised; no AI study/generation, annotation creation, tool execution or whole Reading acceptance is implied.'},null,2));assert.deepEqual(errors,[]);assert.deepEqual(findings,[]);
 }catch(error){fs.writeFileSync(path.join(out,'reading-ui-failure.private.json'),JSON.stringify({error:String(error.stack),text:await page.locator('body').innerText()},null,2));await page.screenshot({path:path.join(out,'reading-ui-failure.png'),animations:'disabled'});throw error;
 }finally{await navigate(conversationPath);assert.equal((await api(base+'/workspaces/'+id+'?dt_workspace=','DELETE')).status,200);assert.equal((await api(base+'/materials/'+mid+'?dt_workspace=','DELETE')).status,200);}
};
