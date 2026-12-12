// Missing-target and recovery checks run only in a disposable desktop installation.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const routes=[
 '/chat/unified_1777777777777_00000bad','/settings/no-such-section','/classroom/missing-classroom','/project-workspace/missing-project',
 '/learning/reading/missing-reader','/learning/reading/missing-reader/sessions','/learning/reading/missing-reader/sessions/missing-session','/learning/reading/folders/missing-folder',
 '/learning/books/bk_'+'a'.repeat(32),'/learning/books/bk_'+'a'.repeat(32)+'/pages/pg_'+'b'.repeat(32),'/learning/watching/missing-video',
 '/learning/mastery/missing-path','/learning/mastery/missing-path/sessions','/learning/mastery/missing-path/sessions/missing-session',
 '/knowledge-bases/missing-collection','/notebooks/missing-notebook','/co-writer/missing-document','/partners/missing-partner',
 '/partners/groups/missing-group','/memory/l2/missing-surface','/memory/l3/missing-slot'];

const exits=[
 '/chat','/settings/general','/','/classroom',
 ...Array(4).fill('/learning/reading'),'/learning/books','/learning/books','/learning/reading',
 ...Array(3).fill('/learning/mastery'),'/knowledge-bases','/notebooks','/co-writer',
 '/partners','/partners','/memory/l2','/memory/l3'];
const special={0:'[data-camus-new-chat]',1:'text=Back to settings',2:'text=Back to home',17:'text=Back to Partners',18:'text=Back to Partners'};
const widths=[{width:1440,height:900},{width:360,height:640}];
const rawFailure=/Request failed: \d|Failed to load topic \(|book api \/|workspace 'missing-|Error: Document|gateway:8000|OpenMAIC|DeepTutor/i;
(async()=>{
 const {out,page,browser,context,base,api,pause,checks,errors,measurements,report,capture,palette,goto}=await require('./native_workbench_check.cjs').open('conditional-ui');
 const data=[],dialogs=[],http=[],findings=[];
 const save=()=>fs.writeFileSync(path.join(out,'cases.private.json'),JSON.stringify(data,null,2));
 await context.route(/^https?:\/\//,r=>new URL(r.request().url()).origin===base?r.continue():r.abort());
 page.on('dialog',async d=>{dialogs.push(d.type());await d.dismiss()});
 page.on('response',r=>{if(r.status()>=400) http.push([r.status(),new URL(r.url()).pathname])});
 const wait=async path=>page.waitForURL(u=>u.pathname===path,{timeout:6000});
 try{
 // A child route can go stale while its parent and all saved material still exist.
 await page.emulateMedia({reducedMotion:'reduce'});
 const reading='/native/tutor/api/reading';
 const pdf=require('../../apps/shell/scripts/check-native-documents.cjs').syntheticPdf().toString('base64');
 const mid=await page.evaluate(async ({reading,pdf})=>{
  const data=new FormData(),name='camus-retry.pdf';
  data.append('file',new Blob([Uint8Array.from(atob(pdf),c=>c.charCodeAt(0))],{type:'application/pdf'}),name);
  data.append('filename',name);data.append('mime_type','application/pdf');
  const response=await fetch(reading+'/materials?dt_workspace=',{method:'POST',body:data});
  if(!response.ok)throw Error('Reading source creation failed');
  return (await response.json()).material_id;
 },{reading,pdf});
 assert(mid);
 const made=await api('POST',reading+'/workspaces?dt_workspace=',{title:'Recovery collection',material_ids:[mid]});
 const wid=made.workspace.workspace_id, detail=reading+'/workspaces/'+wid;
 await api('PUT',detail+'/materials/'+mid+'/active?dt_workspace=');
 const valid=await api('POST',detail+'/sessions?dt_workspace=',{title:'Retained conversation',active_material_id:mid});
 const sid=valid.session.session_id;
 const entry='/learning/reading/'+wid+'/sessions/';
 let attempts=0,restricted=true;
 const exact=url=>url.pathname===detail;
 await page.route(exact,async route=>{
  if(route.request().method()!=='GET')return route.continue();
  attempts++;
  if(!restricted)return route.continue();
  await pause(450);
  return route.fulfill({status:attempts===1?403:503,json:{detail:'PRIVATE_FAILURE_MARKER'}});
 });
 await goto(entry+sid);
 const recovery=page.locator('.camus-recovery');
 const retry=recovery.getByRole('button',{name:'Retry'});
 await retry.waitFor({timeout:9000});
 const first=attempts;
 await retry.focus();await page.keyboard.press('Enter');
 await recovery.locator('button:disabled').waitFor({timeout:2500});
 await page.keyboard.press('Enter');
 await recovery.getByText(/Still unable/).waitFor({timeout:8000});
 assert.equal(attempts,first+1);
 assert.doesNotMatch(await recovery.innerText(),/PRIVATE_FAILURE_MARKER/);
 await page.setViewportSize({width:640,height:360});
 await capture('reading-busy-recovery');
 restricted=false;
 await retry.focus();await page.keyboard.press('Enter');
 await page.locator('[data-reading-workspace]').waitFor({timeout:12000});
 await recovery.waitFor({state:'hidden',timeout:3000});
 assert.equal(new URL(page.url()).pathname,entry+sid);
 assert.equal(attempts,first+2);
 await page.unroute(exact);
 await page.setViewportSize(widths[0]);
 await pause(700);
 const checkReading=async()=>{
  const saved=await api('GET',detail+'?dt_workspace=');
  assert.equal(saved.workspace.active_material_id,mid);
  assert.deepEqual(saved.sessions.map(s=>s.session_id),[sid]);
 };
 await checkReading();
 checks.push('Reading refusal, busy double Enter and second failure recover the same PDF and session');
 const sessionTarget=url=>url.pathname==='/native/tutor/api/sessions/'+sid;
 await page.route(sessionTarget,route=>route.fulfill({status:503,json:{detail:'PRIVATE_FAILURE_MARKER'}}));
 await goto(entry+sid);
 await retry.waitFor({timeout:9000});
 await page.unroute(sessionTarget);
 await retry.focus();await page.keyboard.press('Enter');
 await page.locator('[data-reading-workspace]').waitFor({timeout:9000});
 assert.equal(new URL(page.url()).pathname,entry+sid);
 await checkReading();
 checks.push('A failed companion read retries the same conversation without creating a row');
 await goto(entry+'missing-session');
 await recovery.getByRole('link',{name:'Open collection'}).waitFor({timeout:9000});
 await retry.click();
 await recovery.getByText(/Still unable/).waitFor({timeout:6000});
 assert.equal(await page.locator('.dt-reading-companion textarea:visible').count(),0);
 await capture('reading-missing-session');
 await page.setViewportSize(widths[1]);await capture('reading-missing-session-phone');
 await recovery.getByRole('link',{name:'Open collection'}).focus();
 await page.keyboard.press('Enter');await wait('/learning/reading/'+wid);
 await page.locator('[data-reading-workspace]').waitFor({timeout:9000});
 await checkReading();
 checks.push('A missing conversation returns to its own collection, keeping the real PDF and sessions');
 await page.setViewportSize(widths[0]);
 const book='/learning/books/bk_'+'8'.repeat(32);
 const realChapter=book+'/pages/pg_'+'8'.repeat(32);
 await goto(book+'/pages/pg_'+'b'.repeat(32));
 await wait(realChapter);
 const reader=page.getByTestId('chapter-scroll-container');
 await reader.getByText(/Think about what can be checked/).first().waitFor({timeout:6500});
 const notice=page.locator('[data-camus-notices]');
 await notice.getByText(/Chapter unavailable/).waitFor({timeout:5000});
 assert.match(await notice.innerText(),/Comparing claims/);
 assert.match(await page.locator('#merge-native-content').innerText(),/\b1 chapter\b/i);
 await capture('book-missing-page');
 await notice.getByRole('button').first().click();
 await notice.waitFor({state:'hidden',timeout:2000});
 await capture('book-resumed-hint');
 const verifyAnswer=async label=>{
  const face=reader.locator('[data-camus-flash-face]').first();
  await face.focus();await page.keyboard.press('Enter');
  await face.getByText('Evidence from a source.',{exact:false}).first().waitFor({timeout:4000});
  await capture(label+'-answer');
  await page.keyboard.press('Enter');
  await face.getByText(/Think about what can be checked/).first().waitFor({timeout:4000});
 };
 await verifyAnswer('book-resumed');
 assert.match(await reader.innerText(),/Learner notes mention DeepTutor and OpenMAIC/);
 await page.reload({waitUntil:'domcontentloaded'});
 await reader.waitFor({timeout:10000});
 assert.equal(new URL(page.url()).pathname,realChapter);
 assert.equal(await page.getByText(/Chapter unavailable/).count(),0);
 checks.push('A missing chapter announces the native fallback and reloads at the actual page, retaining user copy');
 await page.emulateMedia({reducedMotion:'no-preference'});
 for (const [i,href] of routes.entries()){
  http.length=0;
  const row={i,href};data.push(row);
  try{
   await page.setViewportSize(widths[0]);
   await goto(href);
   await page.locator('.workspace-opening').waitFor({state:'hidden',timeout:12000});
   const isBook=i===8||i===9;
   const control=page.locator(special[i]||'.camus-recovery a').first();
   if(isBook)await wait(exits[i]);
   else await control.waitFor({state:'visible',timeout:6000});
   await pause(250);
   row.text=(await page.locator('body').innerText()).slice(0,1200);
   row.http=[...http];
   assert(!rawFailure.test(row.text),'Unexpected internal error text');
   if(i===16)assert(!/\bSaved\b/.test(row.text),'Saved without a document');
   if(i===0){
    assert.match(row.text,/chat link is unavailable/);
    assert.equal(await page.locator('.workspace-recovery:visible').count(),0);
    await page.getByRole('button',{name:'Retry',exact:true}).click({trial:true,timeout:3000});
   }
   if(isBook)assert.match(row.text,/Book not found/);
   for(const size of widths){
    await page.setViewportSize(size);await pause(180);
    if(i===0){
     await page.waitForTimeout(170);
     assert(await page.locator('[data-camus-session-failed]').evaluate(e=>{
      const slot=e.getBoundingClientRect();
      return [...e.querySelectorAll('p,button,a')].every(node=>{
       const b=node.getBoundingClientRect(),x=b.left+b.width/2,y=b.top+b.height/2;
       return b.top>=slot.top-1&&b.bottom<=slot.bottom+1&&node.contains(document.elementFromPoint(x,y));
      });
     }),'Show the chat failure, Cancel and both actions together at '+size.width);
    }
    if(isBook){
     const close=page.locator('[data-camus-notices] button').first();
     await close.click({trial:true,timeout:2500});
     assert(await close.evaluate(e=>e.getBoundingClientRect().bottom<document.querySelector('.desktop-dock').getBoundingClientRect().top||innerWidth>650));
    }
    if(!isBook){
     await control.scrollIntoViewIfNeeded({timeout:3000});
     const visible=await control.evaluate(e=>{
      const b=e.getBoundingClientRect();
      return b.left>=-1&&b.right<=innerWidth+1&&b.top>=-1&&b.bottom<=innerHeight+1&&e.contains(document.elementFromPoint(b.left+b.width/2,b.top+b.height/2));
     });
     assert(visible,'Exit outside viewport or covered at '+size.width);
    }
    await capture('case-'+i+'-'+size.width);
   }
   if(isBook){
    const toast=page.locator('[data-camus-notices]');
    await toast.getByRole('button').first().click();
    await toast.waitFor({state:'hidden',timeout:1500});
   }
   if(!isBook){
    await page.evaluate(()=>{window.camusFrame=document.querySelector('#merge-desktop-root')});
    await control.focus();await page.keyboard.press('Enter');
    await wait(exits[i]);
    assert(await page.evaluate(()=>window.camusFrame&&window.camusFrame===document.querySelector('#merge-desktop-root')),'Replaced frame during return');
    await page.locator('.camus-recovery').waitFor({state:'hidden',timeout:5000});
   }
   row.ok=true;checks.push('Destination '+i+' returned to '+exits[i]);
  }catch(e){
   row.failure=e.message.split('\n')[0];row.where=page.url().replace(base,'');
   row.text=(await page.locator('body').innerText()).slice(-400);
   await page.screenshot({path:path.join(out,'failure-'+i+'.png')});
   findings.push({i,error:row.failure});
  }
  save();
 }
 await page.setViewportSize(widths[0]);await goto('/');
 const note=await api('POST','/native/tutor/api/documents',{title:'Working from evidence',content:'This paragraph must survive a failed read.'});
 const notePath='/native/tutor/api/documents/'+note.id;
 // A legacy text-only page intentionally initializes native blocks on first open.
 // Complete that one conversion before testing failed reads of a settled document.
 await goto('/co-writer/'+note.id);
 await require('../../apps/shell/scripts/native-state-wait.cjs').waitForNativeState(page,async path=>{
  const result=await (await fetch(path)).json();
  return result.blocks?.length>0 && JSON.stringify(result.blocks).includes('This paragraph must survive');
 },notePath,{timeout:15000});
 await page.getByText('Saved',{exact:true}).first().waitFor({timeout:8000});
 const before=await api('GET',notePath);
 assert(before.blocks.length);
 checks.push('Native text import creates persisted editor blocks before interruption');
 await goto('/');
 let condition=503,reads=0,mutations=0;
 await page.route(url=>url.pathname===notePath,async route=>{
  if(route.request().method()!=='GET'){mutations++;await route.continue();return;}
  reads++;
  if(!condition)return route.continue();
  return route.fulfill({status:condition,json:{detail:'PRIVATE_FAILURE_MARKER'}});
 });
 for(const status of [503,403]){
  condition=status;
  await goto('/co-writer/'+note.id);
  const surface=page.locator('.camus-recovery');
  await surface.waitFor({timeout:9000});
  assert.doesNotMatch(await page.locator('body').innerText(),/PRIVATE_FAILURE_MARKER|\bSaved\b/);
  const count=reads;
  await capture('unavailable-'+status);
  condition=0;
  await surface.getByRole('button').focus();await page.keyboard.press('Enter');
  await surface.waitFor({state:'hidden'});
  await page.getByText('This paragraph must survive a failed read.',{exact:false}).first().waitFor({timeout:9000});
  await pause(1250);assert(reads>count);assert.equal(mutations,0);
  const after=await api('GET',notePath);
  assert.deepEqual(after.blocks,before.blocks);assert.equal(after.revision,before.revision);assert.equal(after.content,before.content);
  checks.push('CoWriter '+status+' reads the same page on keyboard retry with no writes');
 }
 await goto('/');
 // Every registered Memory area must remain reachable through the unchanged native allowlists.
 for(const [layer,keys] of [['l2',['chat','notebook','quiz','kb','book','partner','cowriter']],['l3',['recent','profile','scope']]]){
  for(const key of keys){
   const href='/memory/'+layer+'/'+key;
   await page.evaluate(url=>{const a=document.createElement('a');a.href=url;document.body.appendChild(a);a.click();a.remove();},href);
   await wait(href);
   await page.waitForFunction(url=>document.documentElement.dataset.camusRoute===url,href,{timeout:6000});
   await pause(500);
   assert.equal(await page.locator('.camus-recovery').count(),0);
   const text=await page.locator('#merge-native-content').innerText();
   assert(text.length>30&&!rawFailure.test(text),'Memory section failed: '+href);
  }
  checks.push('All '+keys.length+' native Memory '+layer+' entries remain available');
 }
 // A stale alias may become available while the learner is still on the page.
 const kbName='camus_retry_collection';
 await goto('/knowledge-bases/'+kbName);
 const unavailable=page.locator('.camus-recovery');
 await unavailable.waitFor({timeout:8000});
 await unavailable.getByRole('button',{name:'New knowledge base',exact:true}).click({trial:true});
 const kb=await page.evaluate(async name=>{
  const body=new FormData();body.append('name',name);body.append('rag_provider','llamaindex');
  const r=await fetch('/native/tutor/api/knowledge-bases?dt_workspace=',{method:'POST',body});
  if(!r.ok)throw Error('Failed to populate test knowledge base');
  return r.json();
 },kbName);
 assert(kb.id);
 await unavailable.getByRole('button',{name:'Retry'}).click();
 await page.locator('[data-camus-kb-detail]').waitFor({state:'visible',timeout:12000});
 await page.getByRole('heading',{name:kbName,exact:true}).waitFor({timeout:8000});
 await page.locator('#merge-native-content nav').getByRole('button',{name:'Settings',exact:true}).click();
 await page.getByRole('button',{name:'Delete knowledge base',exact:true}).waitFor({timeout:8000});
 assert((await page.locator('#merge-native-content').innerText()).includes(kbName));
 checks.push('A stale Knowledge link resolves to its exact newly available collection after Retry');
 await goto('/');await palette('cream','Cream');
 for(const i of [3,4,14,16,19]){
  await goto(routes[i]);await page.locator('.camus-recovery').waitFor({timeout:7000});await capture('cream-'+i);
 }
 await goto(realChapter);
 await reader.getByText(/Think about what can be checked/).first().waitFor({timeout:6500});
 await capture('cream-book-hint');
 await verifyAnswer('cream-book');
 checks.push('Keyboard flip and return on both flash-card faces in the default palette and Cream');
 fs.writeFileSync(path.join(out,'findings.private.json'),JSON.stringify({findings,dialogs,errors},null,2));
 assert.deepEqual(findings,[]);assert.deepEqual(dialogs,[]);
 assert(measurements.every(m=>!m.geometry.wide.length&&m.geometry.scrollWidth<=m.geometry.clientWidth+1));
 report({dialogs});
 } catch(e){
  await page.screenshot({path:path.join(out,'unexpected.png')});
  fs.writeFileSync(path.join(out,'unexpected.private.json'),JSON.stringify({error:e.message,findings,errors,dialogs,checks,body:(await page.locator('body').innerText()).slice(-370)},null,2));
  throw e;
 }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
