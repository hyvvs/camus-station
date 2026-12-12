// Native consolidator/job/SSE checks; only a disposable no-egress deterministic provider is used.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),{spawnSync}=require('node:child_process');
const {waitForNativeState}=require('../../apps/shell/scripts/native-state-wait.cjs');
(async()=>{
 const t=await require('./native_workbench_check.cjs').open('memory-jobs-ui');const {page,api,goto,capture,palette,checks}=t;
 const container=process.env.CAMUS_MEMORY_MODEL_CONTAINER;assert.equal(container,path.basename(t.fixture)+'-memory-model');
 function control(mode){const program="import http.client,json,sys; c=http.client.HTTPConnection('127.0.0.1',9001,timeout=5); m=sys.argv[1]; c.request('POST' if m else 'GET','/_control',json.dumps({'mode':m}) if m else None,{'Authorization':'Bearer synthetic-fixture-key','Content-Type':'application/json'}); r=c.getresponse(); assert r.status==200; print(r.read().decode())";const r=spawnSync('docker',['exec',container,'python','-c',program,mode||''],{encoding:'utf8'});assert.equal(r.status,0,r.stderr);return JSON.parse(r.stdout);}
 const docPath='/native/tutor/api/memory/doc/L2/chat',runs='/native/tutor/api/memory/runs';
 const original='# Synthetic study memory\n\n## Learning preferences\n- CAMUS_MEMORY_DUPLICATE: compare claims with evidence. [^1] <!--m_01ARZ3NDEKTSV4RRFFQ69G5FAV-->\n- CAMUS_MEMORY_DUPLICATE: compare claims with evidence. [^1] <!--m_01ARZ3NDEKTSV4RRFFQ69G5FAW-->\n\n---\n\n[^1]: chat:synthetic-source\n';
 const panel=page.locator('[data-camus-memory="workbench"] > .grid > aside').last();
 async function start(mode){await panel.getByRole('button',{name:mode,exact:true}).click();const response=page.waitForResponse(r=>new URL(r.url()).pathname===runs+'/start'&&r.request().method()==='POST');await panel.getByRole('button',{name:'Run',exact:true}).click();const r=await response;assert.equal(r.status(),200);return r.json();}
 async function terminal(id,status){await waitForNativeState(page,async ({runs,id,status})=>(await(await fetch(runs+'/'+id)).json()).status===status,{runs,id,status},{timeout:45000});}
 try {
  control('edit');await goto('/settings/connections');await page.locator('[data-connections-ready=true]').waitFor();
  await page.getByRole('button',{name:'Add provider',exact:true}).click();await page.getByLabel('Name',{exact:true}).fill('Memory protocol fixture');await page.getByLabel('Provider type',{exact:true}).selectOption('ollama');await page.getByLabel('API endpoint',{exact:true}).fill('http://model-fixture:9001/v1');await page.getByLabel('API key',{exact:true}).fill('synthetic-fixture-key');await page.getByLabel('Model IDs',{exact:true}).fill('study-model');await page.getByRole('button',{name:'Save provider',exact:true}).click();
  const card=page.locator('.connection-card').filter({has:page.getByRole('heading',{name:'Memory protocol fixture',exact:true})});await card.getByLabel('Learning model',{exact:true}).selectOption('study-model');await card.getByRole('checkbox',{name:'Classroom',exact:true}).setChecked(false);await card.getByRole('button',{name:'Use for learning',exact:true}).click();await page.getByRole('dialog').getByRole('button',{name:'Apply model',exact:true}).click();await page.getByRole('button',{name:'Restore previous defaults',exact:true}).waitFor();
  const selected=(await api('GET','/native/tutor/api/settings/llm-options')).active;assert(selected);checks.push('The canonical Settings provider flow supplies the native Memory model selection in the isolated runtime');
  await api('PUT',docPath,{content:original});await goto('/memory/l2/chat');await panel.getByRole('button',{name:'Dedup',exact:true}).waitFor();
  control('slow');const cancelled=await start('Dedup');await panel.getByRole('button',{name:'Cancel',exact:true}).waitFor();
  const busy=await page.evaluate(async ({runs,selected})=>{const r=await fetch(runs+'/start',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({layer:'L2',key:'chat',mode:'audit',llm_selection:selected})});return r.status;},{runs,selected});assert.equal(busy,409);
  await page.locator('#merge-desktop-root .desktop-dock').getByRole('link',{name:'Home',exact:true}).click();await page.waitForURL(u=>u.pathname==='/');await page.goBack();await page.waitForURL(u=>u.pathname==='/memory/l2/chat');await panel.getByRole('button',{name:'Cancel',exact:true}).waitFor();
  await page.reload({waitUntil:'domcontentloaded'});await panel.getByRole('button',{name:'Cancel',exact:true}).waitFor();assert.equal((await api('GET',runs+'?layer=L2&key=chat')).runs.filter(r=>['queued','running'].includes(r.status)).length,1);await panel.getByRole('button',{name:'Cancel',exact:true}).click();await terminal(cancelled.id,'cancelled');await panel.getByRole('button',{name:'Run',exact:true}).waitFor();assert.equal((await api('GET',docPath)).content,original);await panel.getByRole('button',{name:'Run',exact:true}).scrollIntoViewIfNeeded();await capture('memory-cancelled');
  checks.push('An actual native running job survives Home/Back and page reload, refuses a duplicate run and cancels without changing the saved document');
  control('edit');const edited=await start('Dedup');await terminal(edited.id,'done');await waitForNativeState(page,async endpoint=>((await(await fetch(endpoint)).json()).content.match(/CAMUS_MEMORY_DUPLICATE/g)||[]).length===1,docPath);const undo=panel.getByRole('button',{name:'Undo last memory edit',exact:true});await undo.waitFor();await page.waitForFunction(()=>{const e=[...document.querySelectorAll('button')].find(e=>e.getAttribute('aria-label')==='Undo last memory edit');return e&&!e.disabled;});assert.equal((await api('GET',runs+'/'+edited.id)).undo_count,1);await capture('memory-edited');await undo.click();await waitForNativeState(page,async ({endpoint,original})=>(await(await fetch(endpoint)).json()).content===original,{endpoint:docPath,original});assert.equal((await api('GET',runs+'/'+edited.id)).undo_count,0);await capture('memory-undone');
  const replay=await page.evaluate(async endpoint=>await(await fetch(endpoint)).text(),runs+'/'+edited.id+'/events?since=0');const events=replay.split('\n').filter(l=>l.startsWith('data:')).map(l=>JSON.parse(l.slice(5)));assert(events.some(e=>e.stage==='doc_updated')&&events.some(e=>e.stage==='undo_applied'));assert.equal(new Set(events.map(e=>e.seq)).size,events.length);const cursor=events.at(-1).seq;const tail=await page.evaluate(async endpoint=>await(await fetch(endpoint)).text(),runs+'/'+edited.id+'/events?since='+cursor);const last=tail.split('\n').filter(l=>l.startsWith('data:')).map(l=>JSON.parse(l.slice(5)));assert(last.length>0&&last.every(e=>e.seq>=cursor));
  checks.push('The original dedup runner streams a controlled edit, persists its checkpoint and undoes back to the exact original content; native SSE cursor replay is ordered and unique');
  control('empty');let fail=true;const reject=route=>route.request().method()==='POST'&&fail?(fail=false,route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'Controlled Memory start failure; try again.'})})):route.continue();await page.route(t.base+runs+'/start**',reject);await panel.getByRole('button',{name:'Run',exact:true}).click();await panel.getByRole('alert').getByText('Controlled Memory start failure; try again.',{exact:true}).waitFor();await capture('memory-start-error');assert.equal((await api('GET',docPath)).content,original);await page.unroute(t.base+runs+'/start**',reject);const retried=await start('Audit memory');await terminal(retried.id,'done');checks.push('A failed start is visible and retry uses the original audit runner while retaining the saved document');
  const calls=control().calls;assert(calls>=2,'The tests reach the actual local model protocol');
  await api('PUT','/native/tutor/api/memory/doc/L3/profile',{content:'# Synthetic learner profile\n\n## Learning preferences\n- Retain learner-authored DeepTutor wording. [^1] <!--m_01ARZ3NDEKTSV4RRFFQ69G5FAX-->\n\n---\n\n[^1]: chat\n'});await goto('/memory/l3/profile');await panel.getByRole('button',{name:'Update memory',exact:true}).waitFor();const updated=await start('Update memory');await terminal(updated.id,'done');assert(control().calls>calls,'L3 update reaches the protocol fixture');checks.push('The original L3 update job processes the separate L2 context with a controlled empty-facts response');
  const profilePath='/native/tutor/api/memory/doc/L3/profile',profileBefore=(await api('GET',profilePath)).content;
  control('failure');const failed=await start('Audit memory');await terminal(failed.id,'done');const failedReplay=await page.evaluate(async endpoint=>await(await fetch(endpoint)).text(),runs+'/'+failed.id+'/events?since=0');assert(failedReplay.split('\n').filter(l=>l.startsWith('data:')).map(l=>JSON.parse(l.slice(5))).some(e=>e.stage==='llm_io_end'&&typeof e.error==='string'&&e.error.length>0));await panel.getByRole('alert').waitFor();assert.equal((await api('GET',profilePath)).content,profileBefore);await capture('memory-provider-error');control('empty');const beforeRetry=control().calls;const recovered=await start('Audit memory');await terminal(recovered.id,'done');const recoveredReplay=await page.evaluate(async endpoint=>await(await fetch(endpoint)).text(),runs+'/'+recovered.id+'/events?since=0');assert(control().calls>beforeRetry);assert(!recoveredReplay.split('\n').filter(l=>l.startsWith('data:')).map(l=>JSON.parse(l.slice(5))).some(e=>e.stage==='llm_io_end'&&e.error));assert.equal((await api('GET',profilePath)).content,profileBefore);checks.push('A provider authentication rejection is recorded in the original job trace without changing saved content; the native runner finishes and its original retry succeeds');
  const otherMemoryBeforeReset=(await api('GET',docPath)).content;
  const reset=panel.getByRole('button',{name:'Reset memory (delete md + seen-id state)',exact:true}),dialog=page.getByRole('dialog',{name:'Reset',exact:true});
  await reset.click();await dialog.waitFor();await dialog.getByText('Reset will delete the current memory file AND its seen-id state. The next Update will re-ingest every L1 entity from scratch. Continue?',{exact:true}).waitFor();await capture('memory-reset-confirm');await page.keyboard.press('Escape');await dialog.waitFor({state:'hidden'});assert.equal((await api('GET',profilePath)).content,profileBefore);
  await reset.click();await dialog.waitFor();await dialog.getByRole('button',{name:'Cancel',exact:true}).click();await dialog.waitFor({state:'hidden'});assert.equal((await api('GET',profilePath)).content,profileBefore);checks.push('The original Reset warning is retained in Camus chrome; Escape and Cancel preserve the exact saved document');
  await reset.click();await dialog.waitFor();await page.evaluate(()=>{const a=document.createElement('a');a.href='/memory/l2/chat';document.body.appendChild(a);a.click();a.remove();});await page.waitForURL(u=>u.pathname==='/memory/l2/chat');await dialog.waitFor({state:'hidden'});assert.equal((await api('GET',profilePath)).content,profileBefore);await goto('/memory/l3/profile');await reset.waitFor();checks.push('Changing the memory document cancels a pending confirmation without resetting the previous target');
  let resetFail=true;const rejectReset=route=>route.request().method()==='POST'&&resetFail?(resetFail=false,route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'Controlled reset failure; saved records remain unchanged.'})})):route.continue();await page.route(t.base+profilePath+'/reset**',rejectReset);await reset.click();await dialog.waitFor();await dialog.getByRole('button',{name:'Reset',exact:true}).click();await dialog.getByRole('alert').waitFor();assert((await dialog.getByRole('alert').innerText()).includes('Controlled reset failure'));await capture('memory-reset-error');await dialog.getByRole('button',{name:'Close',exact:true}).click();await dialog.waitFor({state:'hidden'});assert.equal((await api('GET',profilePath)).content,profileBefore);await page.unroute(t.base+profilePath+'/reset**',rejectReset);
  let resetRequests=0;const countReset=r=>{if(new URL(r.url()).pathname===profilePath+'/reset'&&r.method()==='POST')resetRequests++;};page.on('request',countReset);await reset.evaluate(button=>{button.click();button.click();});await dialog.waitFor();const response=page.waitForResponse(r=>new URL(r.url()).pathname===profilePath+'/reset'&&r.request().method()==='POST');await dialog.getByRole('button',{name:'Reset',exact:true}).click();const resetResult=await response;assert.equal(resetResult.status(),200);const resetSaved=await resetResult.json();assert.equal(resetSaved.removed_doc,true);await waitForNativeState(page,async endpoint=>(await(await fetch(endpoint)).json()).content==='',profilePath);assert.equal((await api('GET',docPath)).content,otherMemoryBeforeReset);assert.equal(resetRequests,1);page.off('request',countReset);checks.push('Reset failure preserves data; double activation requires only one confirmation/request and the confirmed original reset removes only its selected document and seen-id state, retaining the separate L2 memory');
  const inspectModes=async name=>{
    const sizes=await panel.locator('.grid-cols-3 > button > .truncate').evaluateAll(items=>items.map(el=>({
      label:el.textContent,visible:el.clientWidth>0&&el.clientHeight>0,
      fits:el.scrollWidth<=el.clientWidth+1&&el.scrollHeight<=el.clientHeight+1,
    })));
    assert.equal(sizes.length,3);
    assert.ok(sizes.every(x=>x.visible&&x.fits),JSON.stringify(sizes));
    await capture(name);
  };
  for(const [theme,label]of [['snow','Daylight'],['cream','Cream'],['graphite','Graphite']]){await palette(theme,label);await panel.getByRole('button',{name:'Run',exact:true}).scrollIntoViewIfNeeded();await inspectModes('memory-job-'+theme);await reset.click();await dialog.waitFor();await capture('memory-reset-'+theme);await page.setViewportSize({width:320,height:640});await capture('memory-reset-'+theme+'-320');await page.keyboard.press('Escape');await dialog.waitFor({state:'hidden'});await page.setViewportSize({width:1440,height:900});for(const size of [{width:320,height:640},{width:640,height:360}]){await page.setViewportSize(size);await panel.getByRole('button',{name:'Run',exact:true}).scrollIntoViewIfNeeded();await inspectModes('memory-job-'+theme+'-'+size.width);}await page.setViewportSize({width:1440,height:900});}
  checks.push('Native job controls and traces are captured in all three Camus palettes on desktop, phone and short windows');
  // Runs are in-memory by design. Only interrupt the disposable app's own API.
  // Never identify a restart target by a public port, image tag or service name alone.
  const project=path.basename(t.fixture),id=process.env.CAMUS_MEMORY_FIXTURE_API;
  assert.match(project,/^camus-native-setup-check-[a-f0-9]{10}$/);
  assert.match(id,/^[a-f0-9]{64}$/);
  function docker(...args){
    const r=spawnSync('docker',args,{encoding:'utf8',timeout:45000});
    assert.equal(r.status,0,r.stderr);
    return r.stdout.trim();
  }
  const labels=ref=>JSON.parse(docker('inspect','--format','{{json .Config.Labels}}',ref));
  const service=labels(id),fixture=labels(container);
  assert.equal(service['com.docker.compose.project'],project);
  assert.equal(service['com.docker.compose.service'],'tutor-core-api');
  assert.equal(fixture['app.camus.station.fixture'],project);
  assert.ok(fixture['app.camus.station.installation']);
  assert.equal(service['app.camus.station.installation'],fixture['app.camus.station.installation']);
  await goto('/memory/l2/chat');
  const saved=(await api('GET',docPath)).content;
  assert.equal(saved,otherMemoryBeforeReset);
  assert.equal((saved.match(/CAMUS_MEMORY_DUPLICATE/g)||[]).length,2);
  control('slow');
  const initialCalls=control().calls;
  const interrupted=await start('Dedup');
  await panel.getByRole('button',{name:'Cancel',exact:true}).waitFor();
  await terminal(interrupted.id,'running');
  for(let i=0;i<20&&control().calls===initialCalls;i++)await page.waitForTimeout(150);
  assert.ok(control().calls>initialCalls);
  assert.equal((await api('GET',runs+'/'+interrupted.id)).status,'running');
  docker('restart','--time','2',id);
  await waitForNativeState(page,async endpoint=>{
    try {
      const r=await fetch(endpoint,{cache:'no-store'});
      return r.ok && Array.isArray((await r.json()).runs);
    } catch {return false;}
  },runs,{timeout:90000,interval:500});
  assert.equal(await page.evaluate(async url=>(await fetch(url)).status,runs+'/'+interrupted.id),404);
  assert.equal((await api('GET',docPath)).content,saved);
  assert.equal((await api('GET',profilePath)).content,'');
  await panel.getByRole('button',{name:'Run',exact:true}).waitFor();
  await panel.getByText(/no longer available/i).first().waitFor();
  await page.mouse.move(10,10);
  await capture('memory-job-interrupted');
  const recovery=page.locator('.workspace-recovery');
  const retry=recovery.getByRole('button',{name:'Try again',exact:true});
  const manualRecovery=await retry.isVisible();
  if(manualRecovery){
    await retry.focus();
    await page.keyboard.press('Enter');
    await recovery.getByText(/^Connected\./).waitFor();
    await recovery.waitFor({state:'hidden',timeout:12000});
  }
  assert.equal(await recovery.getByRole('button').count(),0);
  assert.equal(await page.evaluate(()=>location.pathname),'/memory/l2/chat');
  assert.equal((await api('GET',runs+'?layer=L2&key=chat')).runs.length,0);
  control('empty');
  const before=control().calls;
  const resumed=await start('Audit memory');
  assert.notEqual(resumed.id,interrupted.id);
  await terminal(resumed.id,'done');
  assert.ok(control().calls>before);
  assert.equal((await api('GET',docPath)).content,saved);
  await panel.getByRole('button',{name:'Run',exact:true}).waitFor();
  await capture('memory-after-api-restart');
  await page.reload({waitUntil:'domcontentloaded'});
  await panel.getByRole('button',{name:'Run',exact:true}).waitFor();
  assert.equal((await api('GET',docPath)).content,saved);
  assert.equal((await api('GET',profilePath)).content,'');
  checks.push('API restart during active work clears the busy state, reports the lost run, retains saved L2 content and L3 reset, and allows a fresh audit without reload');
  t.report({syntheticProtocolProvider:true,actualNativeConsolidator:true,serverRestartRecovery:true,manualRecovery,inFlightJobResumed:false});
 }catch(error){await page.screenshot({path:path.join(t.out,'failure.png')}).catch(()=>{});fs.writeFileSync(path.join(t.out,'failure.private.txt'),String(error));throw error;
 }finally{await t.browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
