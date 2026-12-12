const {waitForNativeState} = require('./native-state-wait.cjs');
// Actual saved native Book, native progress/export and shared Camus presentation.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
module.exports.exerciseSavedBookUi=async({page,shell,out,dock,at,conversationPath})=>{
 const words=require('../../../upstream/deeptutor/web/locales/en/app.json'),w=key=>words[key]||key;
 const id='bk_11111111111111111111111111111111',pageId=n=>'pg_'+String(n).repeat(32),route=n=>'/learning/books/'+id+'/pages/'+pageId(n);
 const native=page.locator('#merge-native-content'),reader=page.getByTestId('chapter-scroll-container');
 const navigationAudit=[];const documentRequest=r=>{if(r.isNavigationRequest()&&r.frame()===page.mainFrame())navigationAudit.push({kind:'document',step,path:new URL(r.url()).pathname});};page.on('request',documentRequest);
 const audit=async label=>{step=label;navigationAudit.push({kind:'history',step,...await page.evaluate(()=>({path:location.pathname,query:location.search,historyLength:history.length,keys:Object.keys(history.state||{}),nextEntry:history.state?.__NA===true,framePresent:!!window.__continuousFrame}))});};
 const consoleJournal=message=>{if(message.type()==='error')navigationAudit.push({kind:'console-error',step,text:message.text().slice(0,4000)});};const failedJournal=request=>navigationAudit.push({kind:'request-failed',step,path:new URL(request.url()).pathname,error:request.failure()?.errorText});const flightJournal=response=>{const request=response.request();if(request.headers().rsc==='1')navigationAudit.push({kind:'flight',step,path:new URL(response.url()).pathname,status:response.status(),type:response.headers()['content-type']});};page.on('console',consoleJournal);page.on('requestfailed',failedJournal);page.on('response',flightJournal);
 const states=[],findings=[],errors=[];let step='entry';const note=e=>errors.push(e.message);page.on('pageerror',note);
 const api=(url,method='GET')=>page.evaluate(async({url,method})=>{const r=await fetch(url,{method});return {status:r.status,value:await r.json()};},{url:'/native/tutor/api'+url,method});
 const navigate=async href=>{await page.evaluate(href=>{const a=document.createElement('a');a.href=href;document.body.appendChild(a);a.click();a.remove();},href);if(href==='/settings/appearance'){await page.waitForURL(u=>u.pathname===href);await page.locator('[data-appearance-panel]').waitFor();assert.equal(await page.evaluate(()=>window.__continuousFrame===document.getElementById('merge-desktop-root')),true);}else await at(href,'tutor');};
 const showReader=async()=>{const collapse=native.getByRole('button',{name:w('Collapse chapters'),exact:true});if(await collapse.isVisible())await collapse.click();await reader.waitFor();};
 const capture=async name=>{
  step=name;assert.equal(await page.evaluate(()=>window.__continuousFrame===document.getElementById('merge-desktop-root')),true,'Book reading replaced the continuous frame');assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'Saved Book overflows the window');
  const geometry=await reader.evaluate(el=>{
   const issues=[],root=el.parentElement,header=root.querySelector(':scope > header'),footer=root.querySelector(':scope > footer');
   const overlap=(a,b)=>a&&b&&Math.min(a.right,b.right)-Math.max(a.left,b.left)>1&&Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>1;
   if(header){const title=header.querySelector('h1'),controls=header.firstElementChild?.lastElementChild;if(overlap(title?.getBoundingClientRect(),controls?.getBoundingClientRect()))issues.push('chapter-title-controls-overlap');for(const button of header.querySelectorAll('button')){const b=button.getBoundingClientRect(),r=header.getBoundingClientRect();if(b.right>r.right+1||b.left<r.left-1)issues.push('chapter-control-clipped');}}
   if(footer){const rows=[...footer.firstElementChild.children].map(e=>e.getBoundingClientRect());for(let i=0;i<rows.length;i++)for(let j=i+1;j<rows.length;j++)if(overlap(rows[i],rows[j]))issues.push('chapter-footer-overlap');const chat=[...document.querySelectorAll('#merge-native-content button')].find(e=>e.textContent?.trim()==='Chat'&&e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}));if(chat&&overlap(chat.getBoundingClientRect(),footer.getBoundingClientRect()))issues.push('book-chat-covers-navigation');}
   const outline=root.querySelector('[data-camus-book-outline][data-collapsed="true"]');const article=el.querySelector('article');if(outline&&article&&article.getBoundingClientRect().right>outline.firstElementChild.getBoundingClientRect().left-3)issues.push({kind:'outline-handle-covers-text',article:article.getBoundingClientRect().toJSON(),handle:outline.firstElementChild.getBoundingClientRect().toJSON(),wrapper:outline.getBoundingClientRect().toJSON(),paddingEnd:getComputedStyle(el).paddingInlineEnd,scrollLeft:el.scrollLeft});
   return issues;
  });
  fs.writeFileSync(path.join(out,'saved-book-geometry.private.json'),JSON.stringify({name,geometry,viewport:page.viewportSize()},null,2));
  const brands=await native.locator('img').evaluateAll(nodes=>nodes.filter(n=>n.getClientRects().length&&/DeepTutor|OpenMAIC/.test(n.alt)).map(n=>n.alt));assert.deepEqual(brands,[]);
  await page.screenshot({path:path.join(out,'book-ui-'+name+'.png'),animations:'disabled'});await require('./check-home.cjs').sampleTextBackground(page,out,'book-ui-'+name);states.push({name,route:new URL(page.url()).pathname,viewport:page.viewportSize(),geometry});findings.push(...geometry.map(issue=>({state:name,issue})));fs.writeFileSync(path.join(out,'saved-book-ui-progress.private.json'),JSON.stringify({states,findings},null,2));
 };
 const original=(await page.evaluate(async()=>(await(await fetch('/gateway/desktop')).json()))).appearance?.theme||'graphite';
 const themes=require('../lib/themes.json');
 const palette=async key=>{await page.setViewportSize({width:1440,height:900});await navigate('/settings/appearance');const option=themes.find(t=>t.id===key);await page.locator('[data-appearance-panel]').getByRole('button',{name:option.name+' '+option.detail,exact:true}).click();await waitForNativeState(page,async key=>(await(await fetch('/gateway/desktop')).json()).appearance?.theme===key,key);await navigate(route(2));await showReader();};
 try{
  await page.setViewportSize({width:1440,height:900});await navigate('/learning/books/'+id);await native.getByText('A saved study book with a long title for responsive navigation',{exact:true}).filter({visible:true}).first().waitFor();await capture('book-entry');
  await navigate(route(2));await showReader();await native.getByRole('heading',{name:'Current chapter',exact:true}).waitFor();await capture('chapter-entry');
  await native.getByRole('button',{name:w('Bookmark this chapter'),exact:true}).click();await native.getByRole('button',{name:w('Remove bookmark'),exact:true}).waitFor();
  await waitForNativeState(page,async({id,pid})=>{const r=await fetch('/native/tutor/api/books/'+id+'?dt_workspace=');return r.ok&&(await r.json()).progress.bookmarked_page_ids.includes(pid);},{id,pid:pageId(2)});await capture('bookmarked');
  await reader.evaluate(e=>{e.scrollTop=0;});await reader.click({position:{x:50,y:50}});const before=await reader.evaluate(e=>e.scrollTop);await page.keyboard.press('ArrowRight');await page.waitForFunction(()=>document.querySelector('[data-testid="chapter-scroll-container"]').scrollTop>0);assert.equal(new URL(page.url()).pathname,route(2));assert.ok(await reader.evaluate(e=>e.scrollTop)>before);await capture('keyboard-reading');
  await audit('keyboard-reading');
  await reader.evaluate(e=>{e.scrollTop=e.scrollHeight;});await page.waitForTimeout(100);await page.keyboard.press('ArrowRight');await page.waitForURL(u=>u.pathname===route(3));await native.getByRole('heading',{name:'Next chapter',exact:true}).waitFor();await capture('next-chapter');
  assert.equal(navigationAudit.some(r=>r.step==='keyboard-reading'&&(r.kind==='document'||(r.kind==='flight'&&(r.path===route(3)||r.path.startsWith('/knowledge-bases/'))))),false,'A chapter turn must stay in the reader');
  for(const [number,label] of [[2,'Current chapter'],[3,'Next chapter']]){
   if(number===2)await page.goBack();else await page.goForward();
   await page.waitForURL(u=>u.pathname===route(number));await native.getByRole('heading',{name:label,exact:true}).waitFor();
   assert.ok(await page.evaluate(()=>window.__continuousFrame===document.getElementById('merge-desktop-root')));
  }
  for(let cycle=0;cycle<10;cycle++){await audit('cycle-'+cycle+'-before-home');await dock('Home').click();await page.waitForURL(u=>u.pathname==='/');await page.locator('.home-dashboard[data-chats-loaded="true"]').waitFor();await page.waitForFunction(()=>document.documentElement.dataset.camusRoute==='/');await audit('cycle-'+cycle+'-before-back');await page.goBack();await page.waitForURL(u=>u.pathname===route(3));await reader.waitFor();await page.waitForFunction(path=>document.documentElement.dataset.camusRoute===path,route(3));await native.getByRole('heading',{name:'Next chapter',exact:true}).waitFor();await audit('cycle-'+cycle+'-after-back');await navigate(route(2));await audit('cycle-'+cycle+'-page-two');await navigate(route(3));}
  await navigate(route(2));await showReader();await native.getByRole('button',{name:w('Remove bookmark'),exact:true}).waitFor();await capture('reopened');
  for(const [width,height] of [[2560,1440],[1024,768],[768,1024],[390,844],[320,640],[640,360]]){await page.setViewportSize({width,height});await showReader();await page.waitForTimeout(200);await capture(width+'x'+height);}
  for(const [width,height] of [[1440,900],[390,844],[640,360]]){
   await page.setViewportSize({width,height});await showReader();
   const trigger=native.getByRole('button',{name:w('Chat'),exact:true});assert.equal(await trigger.count(),1);if(width===390){await trigger.focus();await page.keyboard.press('Enter');}else await trigger.click();
   const panel=native.locator('[data-camus-book-chat]');await panel.waitFor();
   const bounds=await panel.evaluate(e=>{const r=e.getBoundingClientRect(),p=document.getElementById('merge-native-content').getBoundingClientRect();return {left:r.left,top:r.top,right:r.right,bottom:r.bottom,parent:{left:p.left,top:p.top,right:p.right,bottom:p.bottom}};});assert.ok(bounds.left>=bounds.parent.left-1&&bounds.right<=bounds.parent.right+1&&bounds.top>=bounds.parent.top-1&&bounds.bottom<=bounds.parent.bottom+1,'Native Book Chat is outside its workspace');
   const input=panel.getByPlaceholder(w('Ask about this page…'),{exact:true});await input.fill('A question about this chapter.');await capture('native-chat-'+width+'x'+height);
   if(width===1440){const grip=panel.getByRole('separator',{name:w('Drag to resize'),exact:true});const value=Number(await grip.getAttribute('aria-valuenow'));await grip.focus();await page.keyboard.press('ArrowLeft');assert.equal(Number(await grip.getAttribute('aria-valuenow')),value+16);await page.waitForTimeout(100);assert.equal(new URL(page.url()).pathname,route(2),'Resizing Book Chat changed the selected chapter');}
   if(width===1440)await panel.getByRole('button',{name:w('Close'),exact:true}).click();else await page.keyboard.press('Escape');await panel.waitFor({state:'hidden'});await page.waitForFunction(()=>document.activeElement?.hasAttribute('data-camus-book-chat-trigger'));assert.equal(await trigger.evaluate(e=>document.activeElement===e),true,'Book Chat did not return focus to its header trigger');
  }
  await page.setViewportSize({width:390,height:844});await showReader();const expandHeader=native.getByRole('button',{name:w('Expand header'),exact:true});if(await expandHeader.isVisible())await expandHeader.click();await capture('phone-expanded-header');
  const outline=native.locator('[data-camus-book-outline]');await outline.getByRole('button',{name:w('Show outline'),exact:true}).click();await page.waitForTimeout(350);await capture('phone-outline-expanded');await outline.getByRole('button',{name:/Section 2/}).click();await page.waitForFunction(()=>document.querySelector('[data-testid="chapter-scroll-container"]').scrollTop>100);await outline.getByRole('button',{name:w('Hide outline'),exact:true}).click();await page.mouse.move(20,40);await page.waitForFunction(()=>{const e=document.querySelector('[data-camus-book-outline][data-collapsed="true"]');return e&&e.firstElementChild.getBoundingClientRect().width<26;});await capture('phone-outline-collapsed');
  for(const key of ['snow','cream']){
   // Make the fleeting chapter status measurable, then let the real request finish.
   // Delay delivery of the unmodified native fetch response in this disposable
   // page only. No replacement data or interception of framework requests.
   await page.evaluate(path=>{
    const original=window.fetch;
    let resume;
    const pending=new Promise(resolve=>{resume=resolve;});
    const timeout=setTimeout(resume,12000);
    window.__releaseBookFetch=()=>{
     window.fetch=original;
     clearTimeout(timeout);
     resume();
     delete window.__releaseBookFetch;
    };
    window.fetch=async function(input,...args){
     const result=await original.call(this,input,...args);
     if(new URL(result.url,location.href).pathname.endsWith(path))await pending;
     return result;
    };
   },'/api/books/'+id+'/pages/'+pageId(2));
   try{
    await palette(key);
    const loading=reader.getByText(w('Loading this chapter…'),{exact:true});
    await loading.waitFor({timeout:12000});
    assert.equal(await loading.evaluate(el=>getComputedStyle(el).opacity),'1');
    await capture(key+'-loading');
   }finally{await page.evaluate(()=>window.__releaseBookFetch());}
   await reader.locator('[data-block-id]').first().waitFor();
   await capture(key+'-desktop');await page.setViewportSize({width:390,height:844});await showReader();await capture(key+'-phone');
  }
  await palette(original);const expand=native.getByRole('button',{name:w('Expand chapters'),exact:true});if(await expand.isVisible())await expand.click();
  const exportLink=native.getByRole('link',{name:w('Export Markdown'),exact:true});await exportLink.waitFor();await capture('export-controls');const pending=page.waitForEvent('download');await exportLink.click();const download=await pending;await download.saveAs(path.join(out,'saved-book-export.private.md'));const content=fs.readFileSync(path.join(out,'saved-book-export.private.md'),'utf8');assert.ok(content.includes('Current chapter')&&content.includes('Compare an explanation with its evidence'));
  const stored=await api('/books/'+id+'?dt_workspace=');assert.equal(stored.status,200);assert.ok(stored.value.progress.bookmarked_page_ids.includes(pageId(2)));assert.ok(stored.value.progress.visited_page_ids.includes(pageId(3)));assert.deepEqual(errors,[]);assert.deepEqual(findings,[],'Book controls overlap or clip');
  fs.writeFileSync(path.join(out,'saved-book-ui-acceptance.private.json'),JSON.stringify({states,originalNativeStorage:true,keyboardChapterReading:true,bookmarkedAndReopened:true,sharedHomeAndBack:true,progressNativeReadback:true,markdownExport:true,nativeChatHeaderTrigger:true,nativeChatInputAndKeyboardResize:true,nativeChatWorkspaceBounds:true,escapeCloseAndFocusReturn:true,pageErrors:errors,modelRequests:false,limit:'Saved text chapters, bookmark/visit progress and native Markdown only; compilation, quizzes, actual chat turns/draft persistence, source anchors, other block types and complete recovery remain open.'},null,2));
  console.log('PASS saved native Book: scoped original text pages, keyboard chapter reading, bookmark/visit readback/reopen, responsive palettes and actual Markdown export');
 }catch(error){fs.writeFileSync(path.join(out,'saved-book-ui-failure.private.json'),JSON.stringify({step,navigationAudit,error:String(error.stack),route:new URL(page.url()).pathname,text:await native.innerText(),states},null,2));await page.screenshot({path:path.join(out,'saved-book-ui-failure.png'),animations:'disabled'});throw error;
 }finally{page.off('console',consoleJournal);page.off('requestfailed',failedJournal);page.off('response',flightJournal);page.off('request',documentRequest);fs.writeFileSync(path.join(out,'book-navigation-audit.private.json'),JSON.stringify(navigationAudit,null,2));page.off('pageerror',note);await page.setViewportSize({width:1440,height:900});await navigate(conversationPath);const removed=await api('/books/'+id+'?dt_workspace=','DELETE');assert.equal(removed.status,200);}
};
