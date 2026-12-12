// Writes synthetic records only on the network-isolated production test stack.
const assert=require("node:assert/strict"), fs=require("node:fs"), path=require("node:path");
module.exports.exercise=async({page,out,dock,shell})=>{
  assert.equal(process.env.CAMUS_UI_CONTAINED,"1");
  assert.match(process.env.OWNER_SMOKE_USERNAME,/^synthetic-combined-/);
  const home=page.locator('.home-dashboard[data-chats-loaded="true"]');
  const ready=async()=>{
    await home.waitFor({timeout:22000});
    await page.evaluate(()=>document.fonts.ready);
  };
  const save=async(name)=>{
    await page.mouse.move(2,2);
    await page.waitForTimeout(330);
    await page.screenshot({path:path.join(out,'study-'+name+'.png'),animations:'disabled',fullPage:true});
    const issues=await home.evaluate(root=>[root,...root.querySelectorAll('a,button,input,h2,.study-lead,.study-places')].filter(el=>{
      const r=el.getBoundingClientRect();
      return r.width>0 && (r.left < -1 || r.right>innerWidth+1);
    }).map(el=>el.className));
    assert.deepEqual(issues,[],name);
  };
  const create=(route,body)=>page.evaluate(async({route,body})=>{
    const response=await fetch(route,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    if(!response.ok)throw Error('Synthetic record '+route+' '+response.status);
    return response.json();
  },{route,body});
  await ready();
  await page.setViewportSize({width:1440,height:900});
  const book='bk_'+'1'.repeat(32), chapter='pg_'+'2'.repeat(32);
  const route='/learning/books/'+book+'/pages/'+chapter;
  const back=async()=>{await dock('Home').click();await ready();};
  await save('initial');
  assert.equal(await home.locator('.study-notice').count(),0);
  await home.getByRole('textbox',{name:'Add a task'}).fill('Compare the two readings');
  await home.getByRole('button',{name:'Save task'}).click();
  await home.getByRole('button',{name:'Complete Compare the two readings'}).click();
  await home.getByRole('button',{name:'Reopen Compare the two readings'}).waitFor();
  console.log('HOME saved personal plan');
  const lesson=await create('/api/stages',{name:'Light and perspective'});
  for(const name of ['Seminar notes','Questions for the next discussion','Field journal'])
    await create('/native/tutor/api/notebooks?dt_workspace=',{name,description:'Synthetic notebook'});
  await page.goto(shell+route+'?dt_workspace=',{waitUntil:'domcontentloaded'});
  await page.getByTestId('chapter-scroll-container').waitFor();
  await require('./native-state-wait.cjs').waitForNativeState(page,async({book,chapter})=>{
    const r=await fetch('/native/tutor/api/books?dt_workspace=');
    return r.ok && (await r.json()).books.some(b=>b.id===book && b.reading.current_page_id===chapter);
  },{book,chapter},{timeout:20000,interval:350});
  await back();
  console.log('HOME returned from saved chapter');
  await home.getByRole('button',{name:'Reopen Compare the two readings'}).waitFor();
  const lead=home.locator('[data-home-resume="books"]');
  assert.equal(await lead.getAttribute('href'),route+'?dt_workspace=');
  const entry=home.getByRole('link',{name:/Light and perspective/});
  assert.equal(await entry.getAttribute('href'),'/classroom/'+encodeURIComponent(lesson.stage.id));
  const find=home.getByRole('searchbox',{name:'Find a material'});
  await find.fill('Field journal');assert.equal(await home.locator('.study-library .study-row').count(),1);
  await find.fill('');await home.getByRole('button',{name:'Lessons',exact:true}).click();
  await entry.waitFor();await home.getByRole('group',{name:'Filter sessions'}).getByRole('button',{name:'All',exact:true}).click();
  for(const [width,height] of [[1440,900],[1024,768],[768,1024],[390,844],[320,760]]){
    await page.setViewportSize({width,height});await save('library-'+width);
    if(width===1440)await require('./check-home.cjs').sampleTextBackground(page,out,'study-library');
  }
  await page.setViewportSize({width:1440,height:900});
  await lead.click();
  await page.waitForURL(u=>u.pathname===route);
  await page.getByTestId('chapter-scroll-container').waitFor();
  await back();
  await entry.click();await page.waitForURL(u=>u.pathname==='/classroom/'+lesson.stage.id);
  await page.locator('html[data-merge-native="classroom"]').waitFor();await back();
  console.log('HOME opened original chapter and Classroom from same frame');
  await page.route('**/api/stages',r=>r.fulfill({status:503,json:{}}),{times:1});
  await page.reload({waitUntil:'domcontentloaded'});await ready();
  await home.getByText('Couldn’t load Classroom.').waitFor({timeout:5000});
  assert.equal(await lead.getAttribute('href'),route+'?dt_workspace=');
  await home.getByRole('button',{name:'Try again'}).click();await ready();await entry.waitFor();
  const empty=async route=>{
    const field={books:'books',workspaces:'workspaces',notebooks:'notebooks',sessions:'sessions',stages:'stages','skill-chats':'chats'}[new URL(route.request().url()).pathname.split('/').pop()];
    await route.fulfill({json:field?{[field]:[]}:[]});
  };
  const pattern=/\/(?:native\/tutor\/api\/(?:books|reading\/workspaces|notebooks|knowledge-bases|sessions)|api\/stages|gateway\/skill-chats)(?:\?.*)?$/;
  await page.route(pattern,empty);
  await page.reload({waitUntil:'domcontentloaded'});await ready();
  assert.equal(await home.locator('.study-row').count(),0);
  await home.getByText('Start with a document').waitFor();
  await save('empty');
  await page.unroute(pattern,empty);
  // Sparse workspace regression. Empty Library, a long session list and a
  // single plan item used to put the entire lower half of Home in one column.
  const sparse=async route=>{
    const key=new URL(route.request().url()).pathname.split('/').pop();
    const titles=['Light and perspective in a landscape','Why Mars appears to move backwards',
      'The first paragraph of The Myth of Sisyphus','Questions for the next discussion',
      'Reasoning about a long mathematical proof with several different approaches'];
    if(key==='sessions') return route.fulfill({json:{sessions:titles.map((title,i)=>({
      id:'test-'+i,title,message_count:2+i,updated_at:Date.now()-i*86400000
    }))}});
    if(key==='skill-chats')return route.fulfill({json:{chats:[{chatId:'1',nativeSessionId:'test-2'}]}});
    return empty(route);
  };
  await page.route(pattern,sparse);
  await page.reload({waitUntil:'domcontentloaded'});await ready();
  await home.getByRole('button',{name:'Reopen Compare the two readings'}).click();
  await home.getByRole('button',{name:'Complete Compare the two readings'}).waitFor();
  assert.equal(await home.locator('.study-sessions .study-row').count(),4);
  assert.equal(await home.locator('.study-library .study-lead').count(),0);
  assert.equal(await home.locator('.activity-chart').isVisible(),true);
  await home.locator('.study-week summary').click();
  assert.equal(await home.locator('.activity-chart').isVisible(),false);
  await home.locator('.study-week summary').click();
  assert.equal(await home.locator('.study-destinations a').count(),4);
  await home.getByRole('button',{name:'Show more sessions'}).click();
  assert.equal(await home.locator('.study-sessions .study-row').count(),5);
  await home.getByRole('button',{name:'Show less',exact:true}).click();
  for(const [width,height] of [[1440,900],[2040,1004],[2548,1254],[1280,720],[1024,768],[768,1024],[390,844],[320,760]]){
    await page.setViewportSize({width,height});
    await page.evaluate(()=>window.scrollTo({top:0,behavior:'instant'}));
    await save('sparse-'+width);
    const geometry=await home.evaluate(root=>{
      const bounds=selector=>document.querySelector(selector).getBoundingClientRect().toJSON();
      return {heading:bounds('.home-heading'),header:bounds('.desktop-header'),library:bounds('.study-library'),
        plan:bounds('.plan-panel'),sessions:bounds('.study-sessions'),button:bounds('.home-heading .primary-action'),
        overflow:document.documentElement.scrollWidth>innerWidth};
    });
    const {heading,header,library,plan,sessions,button,overflow}=geometry;
    assert.ok(!overflow && heading.top>=header.bottom-1 && button.top>=header.bottom-1,'Header clearance at '+width);
    if(width>=1024){
      assert.ok(Math.abs(plan.top-sessions.top)<2 && Math.abs(plan.bottom-sessions.bottom)<2,'Aligned panels at '+width);
      assert.ok(library.height<150 && library.width>=plan.width+sessions.width,'Compact empty library at '+width);
    }
    if(width>=1440)assert.ok(plan.bottom<=height && sessions.bottom<=height,'First viewport at '+width);
    if(width===2040){
      const bright=await page.addStyleTag({content:'.desktop-backdrop{background-image:radial-gradient(ellipse at 34% 82%, #fffefa 12%,#f8cb8f 29%,#875336 51%,#462820 69%,#211925 90%)!important}'});
      await save('bright-2040');
      await require('./check-home.cjs').sampleTextBackground(page,out,'study-bright');
      await bright.evaluate(e=>e.remove());
    }
  }
  await page.setViewportSize({width:1440,height:900});
  await home.getByRole('button',{name:'Complete Compare the two readings'}).click();
  await home.getByRole('button',{name:'Reopen Compare the two readings'}).waitFor();
  await page.unroute(pattern,sparse);
  await page.reload({waitUntil:'domcontentloaded'});await ready();
  console.log('HOME sparse layout, plan alignment, expansion, header clearance and bright wallpaper');
  // A real native conversation with the isolated model must appear once on
  // Home and open the same saved conversation, without changing its workspace.
  await require('./configure-synthetic-provider.cjs').configureSyntheticProvider({page,at:async path=>page.waitForURL(u=>u.pathname===path)});
  await back();
  console.log('HOME configured the isolated provider through Settings');
  await home.getByRole('link',{name:'Start a chat',exact:true}).click();
  await page.waitForURL(u=>u.pathname==='/chat');
  const native=page.locator('#merge-native-content');
  await native.locator('textarea:visible').first().fill('How does light change perspective?');
  await native.getByRole('button',{name:'Send',exact:true}).click();
  const reply=native.locator('[data-chat-message-role="assistant"]:visible').filter({hasText:'Synthetic transport verification completed.'});
  await reply.first().waitFor({timeout:30000});
  const chat=new URL(page.url()).pathname;
  assert.match(chat,/^\/chat\/[^/]+$/);
  await back();
  const chatLink=home.locator('a[href="'+chat+'?dt_workspace="]');
  assert.equal(await chatLink.count(),1);
  await chatLink.click();await page.waitForURL(u=>u.pathname===chat);
  await reply.first().waitFor({timeout:20000});await back();
  console.log('HOME saved and reopened the same native chat');
  await save('populated');
  await page.screenshot({path:path.join(out,'study-review-1440x900.png'),animations:'disabled'});
  const {normalizeAppearance}=await import('../lib/desktop.mjs');
  const themes=require('../lib/themes.json');
  const original=normalizeAppearance(await page.evaluate(async()=>(await(await fetch('/gateway/desktop')).json()).appearance));
  async function theme(id){
    await dock('Settings').click();
    await page.waitForURL(u=>u.pathname==='/settings/general');
    await require('./settings-nav.cjs').chooseSetting(page,'tutor-appearance');
    await page.waitForURL(u=>u.pathname==='/settings/appearance');
    const theme=themes.find(t=>t.id===id);
    await page.locator('[data-appearance-panel]').getByRole('button',{name:theme.name+' '+theme.detail,exact:true}).click();
    await require('./native-state-wait.cjs').waitForNativeState(page,async id=>((await(await fetch('/gateway/desktop')).json()).appearance?.theme||'graphite')===id,id);
    await back();
    console.log('HOME switched appearance through Settings: '+id);
  }
  for(const name of ['snow','cream']){
    await theme(name);
    await save('theme-'+name);
    await require('./check-home.cjs').sampleTextBackground(page,out,'study-'+name);
  }
  await theme(original.theme);
  // A second tab uses the real plan form; the first must receive the change
  // before making its own edit. Both records must still exist after reload.
  const second=await page.context().newPage();
  try{
    await second.goto(shell+'/',{waitUntil:'domcontentloaded'});
    await second.locator('.home-dashboard[data-chats-loaded="true"]').waitFor();
    await second.getByRole('textbox',{name:'Add a task'}).fill('Revisit the opening question');
    await second.getByRole('button',{name:'Save task'}).click();
    await home.getByRole('button',{name:'Complete Revisit the opening question'}).waitFor({timeout:8000});
    await home.getByRole('button',{name:'Complete Revisit the opening question'}).click();
    await second.getByRole('button',{name:'Reopen Revisit the opening question'}).waitFor({timeout:8000});
  }finally{await second.close();}
  await page.reload({waitUntil:'domcontentloaded'});await ready();
  assert.equal(await home.locator('.plan-item').count(),2);
  await home.locator('.study-week summary').click();
  assert.equal(await home.locator('.activity-chart').isVisible(),true);
  assert.match(await home.locator('.activity-chart').getAttribute('aria-label'),/day 2/);
  console.log('HOME two-tab plan sync, reload and weekly activity verified');

  const records=await page.evaluate(async pdf=>{
    async function post(url,body){
      const res=await fetch('/native/tutor/api/'+url+'?dt_workspace=',{method:'POST',body});
      if(!res.ok)throw Error('Failed to prepare '+url);
      return res.json();
    }
    const form=new FormData();
    form.append('file',new Blob([Uint8Array.from(atob(pdf),c=>c.charCodeAt(0))],{type:'application/pdf'}),'light.pdf');
    form.append('filename','light.pdf');form.append('mime_type','application/pdf');
    const material=await post('reading/materials',form);
    const knowledge=new FormData();
    knowledge.append('name','optics');knowledge.append('rag_provider','llamaindex');
    const kb=await post('knowledge-bases',knowledge);
    if(!kb.id)throw Error('Missing knowledge base ID');
    const list=await (await fetch('/native/tutor/api/knowledge-bases?dt_workspace=')).json();
    const saved=list.find(row=>row.name==='optics'&&!row.assigned);
    if(!saved)throw Error('Missing saved knowledge base');
    return {material:material.material_id,kb:saved.id===kb.id?kb.id:saved.name};
  },require('./check-native-documents.cjs').syntheticPdf().toString('base64'));
  const collection=await create('/native/tutor/api/reading/workspaces?dt_workspace=',{title:'Collected essays',material_ids:[records.material]});
  await page.reload({waitUntil:'domcontentloaded'});await ready();
  for(const [term,base] of [['Field journal','/notebooks/'],['Collected essays','/learning/reading/'+collection.workspace.workspace_id],['optics','/knowledge-bases/'+encodeURIComponent(records.kb)]]){
    await find.fill(term);
    const result=home.locator('.study-library .study-row');
    await result.filter({hasText:term}).first().waitFor({state:'visible'});
    assert.equal(await result.count(),1,term);
    const href=await result.getAttribute('href');
    if (term==='Field journal') assert.ok(href.startsWith(base)&&href.endsWith('?dt_workspace='));
    else assert.equal(href,base+'?dt_workspace=');
    await result.click();await page.waitForURL(u=>u.pathname+u.search===href);
    await page.locator('html[data-merge-native="tutor"]').waitFor();
    const visibleContent=base.startsWith('/learning/reading/')?'Learning begins with a question.':term;
    await page.locator('#merge-native-content').getByText(visibleContent,{exact:false}).filter({visible:true}).first().waitFor({timeout:20000});
    console.log('HOME opened original '+base.split('/')[1]+' entry');
    await back();
  }
  fs.writeFileSync(path.join(out,'study-home-acceptance.json'),JSON.stringify({
    savedChapter:true,lesson:true,chatReopen:true,themes:["default","snow","cream"],planRetained:true,twoTabs:true,notebook:true,readingCollection:true,knowledge:true,search:true,retry:true,simulatedEmpty:true,sparseWidths:[1440,2040,2548,1280,1024,768,390,320],brightWallpaper:true,widths:[1440,1024,768,390,320]
  }));
  console.log('PASS production Home saved chapter, lessons, search, plan, partial failure, retry and empty state');
};
