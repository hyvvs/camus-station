const {waitForNativeState} = require('./native-state-wait.cjs');
// Saved native course UI; original owner-scoped persistence and renderers.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
module.exports.exerciseClassroomUi=async({page,out,conversationPath,extend})=>{
 const api=(route,method='GET',body)=>page.evaluate(async({route,method,body})=>{const r=await fetch(route,{method,headers:body?{'Content-Type':'application/json'}:{},body:body?JSON.stringify(body):undefined});return {status:r.status,value:await r.json()};},{route,method,body});
 const made=await api('/api/stages','POST',{name:'Camus layout course'});assert.equal(made.status,201);const id=made.value.stage.id;
 const original=await api('/api/stages/'+id);assert.equal(original.status,200);
 const theme={backgroundColor:'#ffffff',themeColors:['#496fe3'],fontColor:'#1f2937',fontName:'Arial'};
 const base={stageId:id,actions:[],createdAt:Date.now(),updatedAt:Date.now()};
 const scenes=[
  {...base,id:id+'-slide',title:'A saved lesson',order:0,type:'slide',content:{type:'slide',canvas:{id:id+'-canvas',viewportSize:1000,viewportRatio:0.5625,theme,elements:[]}}},
  {...base,id:id+'-quiz',title:'Check understanding',order:1,type:'quiz',content:{type:'quiz',questions:[{id:'q-even',type:'single',question:'Which number is even?',options:[{label:'Two',value:'two'},{label:'Three',value:'three'}],answer:['two'],analysis:'Two is divisible by two.',hasAnswer:true}]}},
  {...base,id:id+'-interactive',title:'Interactive practice',order:2,type:'interactive',content:{type:'interactive',html:'<!doctype html><html><head><title>Local practice</title></head><body style="background:white;color:#243044;font:20px Arial"><h1>Practice board</h1><p>Saved learning content.</p><p>DeepTutor, OpenMAIC and Dito are literal names in these learner notes.</p><button>Check an idea</button></body></html>'}}
 ];
 const doc={...original.value,stage:{...original.value.stage,agentIds:[]},scenes};const saved=await api('/api/stages/'+id,'PUT',doc);assert.equal(saved.status,200);assert.deepEqual((await api('/api/stages/'+id)).value.scenes,scenes);
 let step='initial';const rows=[],findings=[],responses=[],errors=[];page.on('pageerror',e=>errors.push(e.name+': '+e.message));page.on('response',r=>{const u=new URL(r.url());if(u.pathname.includes('/api/stages/')||r.status()>=400)responses.push({path:u.pathname,status:r.status()});});
 const navigate=async href=>{await page.evaluate(href=>{const a=document.createElement('a');a.href=href;document.body.appendChild(a);a.click();a.remove();},href);await page.locator('.workspace-opening').waitFor({state:'hidden',timeout:30000});await page.waitForTimeout(1000);};
 const capture=async(state,{presenting=false}={})=>{step=state;
  await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
  const row=await page.evaluate(()=>{const visible=e=>e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})&&!e.closest('[inert],[hidden],[aria-hidden="true"]');return {viewport:{width:innerWidth,height:innerHeight},documentWidth:document.documentElement.scrollWidth,headerVisible:document.querySelector('.desktop-header')?.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}),title:document.title,frame:window.__continuousFrame===document.getElementById('merge-desktop-root'),main:document.getElementById('merge-native-content').getBoundingClientRect().toJSON(),canvas:[...document.querySelectorAll('[data-testid="classroom-canvas-region"]')].map(e=>e.getBoundingClientRect().toJSON()),buttons:[...document.querySelectorAll('button')].filter(visible).map(e=>({name:e.getAttribute('aria-label')||e.getAttribute('title')||e.textContent.trim(),disabled:e.disabled})),text:document.querySelector('#merge-native-content')?.innerText.slice(0,2000)};});
  row.state=state;rows.push(row);
  const composerAccents=await page.evaluate(()=>{const form=[...document.querySelectorAll('.mobile-roundtable-input')].find(e=>e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}));if(!form)return null;const voice=form.querySelector('.mobile-voice-control:not([data-recording="true"])'),send=form.querySelector('button[type="submit"]');return voice&&send?{voice:getComputedStyle(voice).color,send:getComputedStyle(send).color}:null;});if(composerAccents&&composerAccents.voice!==composerAccents.send)findings.push({state,kind:'mixed-composer-accent',...composerAccents});
 if(!row.frame)findings.push({state,kind:'frame-replaced'});if(row.documentWidth>row.viewport.width+1)findings.push({state,kind:'document-overflow'});if(!presenting&&!row.headerVisible)findings.push({state,kind:'header-hidden'});for(const rect of row.canvas)if(!presenting&&rect.width&&rect.height&&(rect.x<row.main.x-1||rect.y<row.main.y-1||rect.right>row.main.right+1||rect.bottom>row.main.bottom+1))findings.push({state,kind:'canvas-outside-workspace',rect});
  const unnamed=await page.getByRole('button',{name:'',exact:true}).evaluateAll(nodes=>nodes.filter(e=>e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})&&!e.closest('[inert],[hidden],[aria-hidden="true"]')).map(e=>({state:'control',kind:'unnamed-button',html:e.outerHTML.slice(0,350)})));findings.push(...unnamed);
  if(await page.locator('.interactive-iframe-viewport').filter({visible:true}).count()){const geometry=await page.locator('.interactive-iframe-viewport').filter({visible:true}).first().evaluate(e=>{const frame=e.getBoundingClientRect(),canvas=document.querySelector('[data-testid="classroom-canvas-region"]').getBoundingClientRect();return {frame:frame.toJSON(),canvas:canvas.toJSON()};});if(geometry.frame.left<geometry.canvas.left-1||geometry.frame.top<geometry.canvas.top-1||geometry.frame.right>geometry.canvas.right+1||geometry.frame.bottom>geometry.canvas.bottom+1)findings.push({state,kind:'interactive-frame-outside-canvas',...geometry});}
  const name='classroom-ui-'+String(rows.length).padStart(3,'0')+'-'+row.viewport.width;await page.screenshot({path:path.join(out,name+'.png'),animations:'disabled'});await require('./check-home.cjs').sampleTextBackground(page,out,name);
  fs.writeFileSync(path.join(out,'classroom-ui-progress.json'),JSON.stringify({id,rows,findings},null,2));console.log('CLASSROOM UI '+state+' '+row.viewport.width+': '+findings.length+' cumulative findings');
 };
 try{
  if(process.env.CLASSROOM_EXPORT_FORMATS_ONLY==='1'){await require('./check-classroom-export-formats.cjs').exerciseOtherExportFormats({page,out,id,capture});assert.deepEqual(errors,[]);assert.deepEqual(findings,[]);fs.writeFileSync(path.join(out,'classroom-ui-acceptance.json'),JSON.stringify({states:rows.length,findings,scope:'Seven actual native export downloads/menu states only. Saved-course playback and standalone HTML have separate acceptance evidence.'},null,2));return;}
  await page.setViewportSize({width:1440,height:900});await navigate('/classroom/'+id);await page.waitForTimeout(1200);await capture('initial-native-course');
  if(process.env.CLASSROOM_PANE_COHERENCE_CHECKS==='1')await require('./check-classroom-pane.cjs').exerciseClassroomPane({page,out,id,capture,navigate});
  for(const size of [{width:1440,height:900},{width:2560,height:1440},{width:1024,height:768},{width:768,height:1024},{width:390,height:844},{width:320,height:640},{width:1440,height:500},{width:390,height:400},{width:640,height:360}]){await page.setViewportSize(size);await page.waitForTimeout(250);await capture('saved-course-entry');
   if(size.width===390&&size.height===400){
    const stage=page.locator('[data-classroom-stage][data-mobile="true"]');
    const canvas=stage.getByTestId('classroom-canvas-region');
    assert.ok((await canvas.boundingBox()).height>=140,'Short portrait player must fit playback and navigation controls');
    const input=stage.locator('.mobile-roundtable-input textarea');
    await input.scrollIntoViewIfNeeded();
    assert.ok(await input.evaluate(e=>{const r=e.getBoundingClientRect();return e.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2));}),'Short portrait question field is reachable');
    await stage.evaluate(e=>{e.scrollTop=0;});
   }
  }
  await page.setViewportSize({width:1440,height:900});await page.waitForTimeout(300);
  const expand=page.getByRole('button',{name:'Expand rail',exact:true});if(await expand.isVisible())await expand.click();
  const items=page.getByTestId('scene-item');assert.equal(await items.count(),3);
  const select=async index=>{if(index===1){await items.nth(index).focus();await page.keyboard.press('Enter');}else await items.nth(index).click();await page.waitForTimeout(350);const confirm=page.getByRole('alertdialog');if(await confirm.isVisible())await confirm.getByRole('button',{name:'Confirm',exact:true}).click();await page.waitForTimeout(500);};
  for(const index of [1,2,0]){
   await select(index);await capture('scene-'+index);
   if(index===1){
    await page.getByRole('button',{name:'Start Quiz',exact:true}).click();
    await page.getByRole('button',{name:/two Two/i}).click();await capture('quiz-answer-draft');
    await page.getByRole('button',{name:'Submit Answers',exact:true}).click();
    await page.getByText('Two is divisible by two.',{exact:true}).waitFor();await capture('quiz-native-report');
   }
   if(index===2){
    const frame=page.locator('.interactive-iframe-viewport > iframe').filter({visible:true}).first();
    // Generated learning pages remain opaque; no allow-same-origin workaround.
    assert.ok(!(await frame.getAttribute('sandbox')).split(/\s+/).includes('allow-same-origin'));
    assert.equal(await frame.contentFrame().getByRole('heading',{name:'Practice board'}).count(),1);
   }
  }
  const inputToggle=page.getByRole('button',{name:'Text input',exact:true});const avatar=page.getByRole('button',{name:require('../../../upstream/openmaic/lib/i18n/locales/en-US.json').roundtable.you,exact:true});await avatar.focus();await page.keyboard.press('Space');assert.equal(await inputToggle.getAttribute('aria-pressed'),'true');
  const draft=page.locator('[data-testid="roundtable-region"]').getByRole('textbox');await draft.fill('A retained classroom question');await capture('native-question-draft');
  await page.setViewportSize({width:390,height:844});await page.waitForTimeout(400);
  const mobileDraft=page.locator('.mobile-roundtable-input textarea');assert.equal(await mobileDraft.inputValue(),'A retained classroom question');await capture('phone-question-draft');
  step='question-desktop-return';await page.setViewportSize({width:1440,height:900});await page.waitForTimeout(350);if(!await draft.isVisible())await inputToggle.click();assert.equal(await draft.inputValue(),'A retained classroom question');await draft.fill('');await inputToggle.click();
  // Chrome denies requestFullscreen on a background automation tab; activate only this isolated page.
  await page.bringToFront();step='request-presentation';console.log('CLASSROOM UI requesting original fullscreen');await page.getByRole('button',{name:'Fullscreen',exact:true}).click();
  await page.waitForFunction(()=>!!document.querySelector('[data-camus-presenting="true"]'));await capture('native-presentation',{presenting:true});step='leave-presentation';
  await page.keyboard.press('Escape');await page.waitForFunction(()=>!document.querySelector('[data-camus-presenting="true"]'));await capture('presentation-return');
  await navigate(conversationPath);await navigate('/classroom/'+id);if(await expand.isVisible())await expand.click();await select(1);
  await page.getByText('Two is divisible by two.',{exact:true}).waitFor();await capture('quiz-report-reopened');
  const themes=require('../lib/themes.json'),theme=(await api('/gateway/desktop')).value.appearance?.theme||'graphite';
  const pick=async key=>{step='palette-'+key;await page.setViewportSize({width:1440,height:900});await navigate('/settings/appearance');const option=themes.find(t=>t.id===key);await page.locator('[data-appearance-panel]').getByRole('button',{name:option.name+' '+option.detail,exact:true}).click();await waitForNativeState(page,async key=>((await(await fetch('/gateway/desktop')).json()).appearance?.theme||'graphite')===key,key);await navigate('/classroom/'+id);};
  for(const key of ['snow','cream']){await pick(key);if(await expand.isVisible())await expand.click();for(const index of [0,1]){await select(index);await capture('palette-'+key+'-scene-'+index);}if(process.env.CLASSROOM_PANE_COHERENCE_CHECKS==='1')await require('./check-classroom-pane.cjs').exerciseDockTooltip({page,out,label:key});await page.setViewportSize({width:390,height:844});await page.waitForTimeout(300);await capture('palette-'+key+'-phone');}
  await pick(theme);if(extend)await extend({id,navigate,capture,api,pick,theme});if(process.env.CLASSROOM_EXPORT_CHECKS==='1')await require('./check-classroom-export.cjs').exerciseClassroomExport({page,out,id,capture,pick,theme});assert.deepEqual(errors,[]);
  fs.writeFileSync(path.join(out,'classroom-ui-acceptance.json'),JSON.stringify({id,states:rows.length,findings,scope:'Saved original slide/quiz/interactive UI, native choice submission/report/reopen, responsive question drafts, presentation/return and light palettes. No generation, AI grading, editor or provider call is implied.'},null,2));assert.deepEqual(findings,[]);
 }catch(error){fs.writeFileSync(path.join(out,'classroom-ui-failure.private.json'),JSON.stringify({step,error:String(error.stack),fullscreen:await page.evaluate(()=>({element:document.fullscreenElement?.tagName,presenting:document.querySelector('[data-playback-stage]')?.getAttribute('data-camus-presenting')})),responses,text:await page.locator('body').innerText(),url:new URL(page.url()).pathname,location:String(error.stack).match(/check-classroom-ui.cjs:\\d+:\\d+/)?.[0]},null,2));await page.screenshot({path:path.join(out,'classroom-ui-failure.png'),animations:'disabled'});throw error;}finally{await navigate(conversationPath);assert.equal((await api('/api/stages/'+id,'DELETE')).status,200);}
};
