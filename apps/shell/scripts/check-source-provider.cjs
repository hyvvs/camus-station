// Production browser, native services, fresh synthetic account, internal networks only.
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const {randomBytes,createHash}=require('node:crypto');
const {setTimeout:delay}=require('node:timers/promises');

function evidencePdf(events){
  const kids=events.map((_,i)=>(4+2*i)+' 0 R').join(' ');
  const objects=['<< /Type /Catalog /Pages 2 0 R >>','<< /Type /Pages /Kids ['+kids+'] /Count '+events.length+' >>','<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>'];
  events.forEach((value,i)=>{
    const text='BT /F1 14 Tf 55 720 Td (Observatory notes - observation '+(i+1)+') Tj 0 -35 Td ('+value+') Tj ET';
    objects.push('<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents '+(5+2*i)+' 0 R >>',
      '<< /Length '+Buffer.byteLength(text)+' >>\nstream\n'+text+'\nendstream');
  });
  const parts=['%PDF-1.4\n'], offsets=[];
  let bytes=Buffer.byteLength(parts[0]);
  objects.forEach((value,i)=>{
    const object=(i+1)+' 0 obj\n'+value+'\nendobj\n';
    offsets.push(bytes);
    bytes+=Buffer.byteLength(object);
    parts.push(object);
  });
  const count=objects.length+1;
  parts.push('xref\n0 '+count+'\n0000000000 65535 f \n',
    offsets.map(n=>String(n).padStart(10,'0')+' 00000 n \n').join(''),
    'trailer\n<< /Size '+count+' /Root 1 0 R >>\nstartxref\n'+bytes+'\n%%EOF\n');
  return Buffer.from(parts.join(''));
}

module.exports.exercise=async({page,out,dock})=>{
  assert.equal(process.env.CAMUS_UI_CONTAINED,'1');
  assert.match(process.env.OWNER_SMOKE_USERNAME,/^synthetic-combined-/);
  const trace=(s)=>{console.log('SOURCE '+s);fs.appendFileSync(path.join(out,'source-steps.log'),s+'\n');};
  const api=async(route,method='GET',data=null)=>{
    const r=await page.evaluate(async({route,method,data})=>{
      const url=new URL('/native/tutor/api'+route,location.origin);
      url.searchParams.set('dt_workspace','');
      let body,headers={};
      if(data?.form){
        body=new FormData();
        for(const [k,v] of Object.entries(data.form))body.append(k,v);
        if(data.pdf)body.append('files',new Blob([Uint8Array.from(atob(data.pdf),c=>c.charCodeAt(0))],{type:'application/pdf'}),'observations.pdf');
      }else if(data){
        body=JSON.stringify(data);headers={'Content-Type':'application/json'};
      }
      const res=await fetch(url,{method,headers,body});
      return {status:res.status,value:await res.json()};
    },{route,method,data});
    if(r.status>=400){trace(route+' '+r.status+' '+JSON.stringify(r.value.detail||'').slice(0,320));throw Error('Failed '+route);}
    return r.value;
  };
  await require('./configure-synthetic-provider.cjs').configureSyntheticProvider({page,at:async path=>page.waitForURL(u=>u.pathname===path)});
  const get=async()=>(await api('/settings/catalog')).catalog;
  const catalog=await get();
  const profile={id:'notes-provider',name:'Offline embedding',binding:'openai',api_key:'synthetic-fixture-key',
    base_url:'http://model-fixture:9001/v1/embeddings',models:[{id:'notes-vector',name:'Notes vector',model:'notes-embedding',dimension:32}]};
  const service=catalog.services.embedding;
  service.profiles.push(profile);
  service.active_profile_id=profile.id;
  service.active_model_id=profile.models[0].id;
  await api('/settings/catalog','PUT',{catalog});
  assert.equal((await get()).services.embedding.active_model_id,'notes-vector');
  trace('Configured isolated Chat and embeddings');
  const code='LX'+randomBytes(4).toString('hex').toUpperCase();
  const pdf=evidencePdf(['The Indigo beacon has reference LX00000000.','The Saffron beacon code is '+code+'.']);
  const kb=await api('/knowledge-bases','POST',{form:{name:'optics',rag_provider:'llamaindex'},pdf:pdf.toString('base64')});
  assert.ok(kb.id);
  trace('Submitted PDF to '+kb.id);
  const base='/knowledge-bases/optics';
  async function waitForIndex(route,expected,timeout=95000){
    const deadline=Date.now()+timeout;
    let status='';
    while(Date.now()<deadline){
      const progress=await api(route+'/progress');
      if(status!==progress.stage){
        status=progress.stage;
        trace(route+' index '+status);
      }
      if(status===expected)return;
      if(expected==='error' && status==='completed')throw Error('Rejected credentials produced a healthy index');
      await delay(500);
    }
    throw Error('Expected '+expected+' but index stayed '+status);
  }
  await waitForIndex(base,'completed');
  const files=await api(base+'/files');
  assert.ok(JSON.stringify(files).includes('observations.pdf'));
  trace('Index completed and file stored');
  await dock('Home').click();
  await page.locator('.home-dashboard[data-chats-loaded="true"]').waitFor();
  await page.getByRole('link',{name:'Start a chat',exact:true}).click();
  await page.waitForURL(u=>u.pathname==='/chat');
  const native=page.locator('#merge-native-content');
  await native.locator('textarea:visible').first().fill('CAMUS_SOURCE_CHECK What is the Saffron beacon code in observations.pdf?');
  await native.getByRole('button',{name:'Send',exact:true}).click();
  const answer=native.locator('[data-chat-message-role="assistant"]:visible').filter({hasText:code});
  await native.locator('[data-chat-message-role="assistant"]:visible').filter({hasText:/Saffron beacon code is LX|No matching passage/}).first().waitFor({timeout:30000});
  await native.getByRole('button',{name:'Copy',exact:true}).last().waitFor();
  await page.waitForURL(u=>/^\/chat\/[^/]+$/.test(u.pathname));
  const id=new URL(page.url()).pathname.split('/').pop();
  await require('./native-state-wait.cjs').waitForNativeState(page,async ({code,id})=>{
    const r=await fetch('/native/tutor/api/sessions/'+encodeURIComponent(id)+'?dt_workspace=');
    if (!r.ok) return false;
    const message=(await r.json()).messages.at(-1);
    return message?.role==='assistant' && message.content.includes(code) && !!message.trace?.turn_id;
  },{code,id});
  const saved=await api('/sessions/'+encodeURIComponent(id));
  const message=saved.messages.at(-1);
  const eventLog=await api('/sessions/'+encodeURIComponent(id)+'/messages/'+message.id+'/events');
  fs.writeFileSync(path.join(out,'source-native.private.json'),JSON.stringify({saved,eventLog}));
  trace('Chat reply with stored native session');
  assert.ok(await answer.count());
  await page.screenshot({path:path.join(out,'source-answer.png')});
  const digest=createHash('sha256').update(pdf).digest('hex');
  const sourceCheck=await page.evaluate(async({digest,base})=>{
    async function check(hash){
      const params=new URLSearchParams({dt_workspace:'',page:'2',source_path:'observations.pdf',source_hash:hash});
      const r=await fetch('/native/tutor/api'+base+'/source-page?'+params);
      return {status:r.status,digest:r.headers.get('X-Source-Document-ID'),type:r.headers.get('Content-Type'),bytes:(await r.arrayBuffer()).byteLength};
    }
    return {current:await check(digest),stale:await check('0'.repeat(64))};
  },{digest,base});
  trace(JSON.stringify(sourceCheck));
  assert.equal(sourceCheck.current.status,200);
  assert.equal(sourceCheck.current.digest,digest);
  assert.ok(sourceCheck.current.bytes>500);
  assert.equal(sourceCheck.stale.status,422);
  assert.equal(eventLog.complete,true);
  const hits=eventLog.events.filter(e=>e.type==='sources').flatMap(e=>e.metadata.sources);
  assert.deepEqual(hits.map(h=>h.page_index),[1,0]);
  assert.ok(hits.every(h=>h.kb_name==='optics' && h.source_digest===digest && h.document_key==='observations.pdf' && h.chunk_id));
  assert.ok(hits[0].evidence_text.includes(code) && hits[1].evidence_text.includes('LX00000000'));
  const sources=answer.getByRole('group',{name:'Retrieved pages'});
  const chip=n=>sources.getByRole('button',{name:'observations.pdf · p. '+n,exact:true});
  async function open(n){
    await chip(n).click();
    const image=sources.getByRole('img',{name:'observations.pdf · page '+n});
    await image.waitFor({timeout:8000});
    assert.ok(await image.evaluate(async el=>{await el.decode();return el.naturalWidth>200;}));
    assert.ok((await sources.innerText()).includes(n===2?code:'LX00000000'));
    assert.ok(!(await sources.innerText()).includes('/app/data/'));
  }
  async function reveal(){
    const restore=answer.getByRole('button',{name:'View sources',exact:true});
    await restore.or(chip(2)).first().waitFor({timeout:10000});
    if(await restore.isVisible())await restore.click();
    await chip(2).waitFor({timeout:10000});
  }
  await reveal();
  await open(2);
  trace('Original page visible on the answer');
  await page.screenshot({path:path.join(out,'source-preview.png')});
  await open(1);
  await chip(1).click();
  await page.reload();
  await reveal();
  await open(2);
  trace('Same answer and original page after reload');
  for(const width of [1440,768,390,320]){
    await page.setViewportSize({width,height:900});
    await chip(2).click();
    await open(2);
    await require('./native-state-wait.cjs').waitForNativeState(page,()=>{
      const img=document.querySelector('[aria-label="Original page"] img');
      if(!img)return false;
      const r=img.getBoundingClientRect();
      return document.elementFromPoint(r.left+r.width/2,r.top+Math.min(r.height*0.12,125))===img;
    },null,{timeout:4000});

    assert.ok(await sources.evaluate(el=>el.scrollWidth<=el.clientWidth+1 && el.getBoundingClientRect().right<=innerWidth+1));
    await page.screenshot({path:path.join(out,'source-reopen-'+width+'.png')});
  }
  await page.setViewportSize({width:1440,height:900});
  await chip(2).click();
  await page.route('**/source-page?*',route=>route.fulfill({status:422,body:'{}'}),{times:1});
  await chip(2).click();
  await sources.getByText('The saved page no longer matches',{exact:false}).waitFor();
  assert.equal(await sources.locator('img').count(),0);
  await chip(2).click();
  await open(2);
  trace('Stale destination refused and preview recovered');
  // A second KB fails during indexing. Fix the profile in the isolated
  // catalog and retry from disk without uploading the user's document again.
  const second='/knowledge-bases/recovery';
  async function setCredential(value){
    const fresh=await get();
    fresh.services.embedding.profiles.find(p=>p.id===profile.id).api_key=value;
    await api('/settings/catalog','PUT',{catalog:fresh});
  }
  await setCredential('synthetic-rejected');
  await api('/knowledge-bases','POST',{form:{name:'recovery',rag_provider:'llamaindex'},pdf:pdf.toString('base64')});
  await waitForIndex(second,'error');
  assert.equal((await api(second+'/indexing-readiness')).source_count,1);
  await setCredential(profile.api_key);
  await api(second+'/retry','POST');
  await waitForIndex(second,'completed');
  assert.equal((await api(second+'/indexing-readiness')).source_count,1);
  const resumed=await page.evaluate(async digest=>{
    const params=new URLSearchParams({dt_workspace:'',page:'2',source_path:'observations.pdf',source_hash:digest});
    const res=await fetch('/native/tutor/api/knowledge-bases/recovery/source-page?'+params);
    return res.ok && res.headers.get('X-Source-Document-ID')===digest;
  },digest);
  assert.equal(resumed,true);
  trace('Embedding rejection then native retry from the same raw file');
  // Page-count stress check, independent of the two-page citation example.
  // Similar text throws up distractors throughout this synthetic edition.
  const keys=[[3,'Cobalt'],[750,'Jasper'],[1498,'Ochre']].map(([number,term])=>
    ({number,term,value:randomBytes(6).toString('hex')}));
  const pages=Array.from({length:1500},(_,i)=>'Station '+(i+1)+': beacon reference unavailable. Check the register.');
  for(const {number,term,value} of keys)pages[number-1]=term+' beacon reference '+value+'.';
  const register=evidencePdf(pages);
  const edition=createHash('sha256').update(register).digest('hex');
  const started=Date.now();
  await api('/knowledge-bases','POST',{form:{name:'register',rag_provider:'llamaindex'},pdf:register.toString('base64')});
  await waitForIndex('/knowledge-bases/register','completed',300000);
  const indexMs=Date.now()-started;
  trace('Indexed 1500 synthetic pages in '+indexMs+' ms');
  for(const {number} of keys){
    const verified=await page.evaluate(async({edition,number})=>{
      const params=new URLSearchParams({dt_workspace:'',page:String(number),source_path:'observations.pdf',source_hash:edition});
      const response=await fetch('/native/tutor/api/knowledge-bases/register/source-page?'+params);
      return response.ok && response.headers.get('X-Source-Document-ID')===edition && (await response.blob()).size>500;
    },{edition,number});
    assert.equal(verified,true,'Page '+number);
  }
  fs.writeFileSync(path.join(out,'source-provider-acceptance.json'),JSON.stringify({
    digest, edition, keys, indexMs, page:2, ranked:[2,1], recovered:true, embedded:true, answered:true, restored:true, staleRefused:true
  }));
  await require('./check-classroom-services.cjs').checkClassroomServices({page,trace});
  console.log('PASS isolated PDF to native index, ranked retrieval, Chat, scoped page previews, reopen and stale-source refusal');

};
