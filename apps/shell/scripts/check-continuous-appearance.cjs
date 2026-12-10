const {waitForNativeState} = require('./native-state-wait.cjs');
// Real canonical Appearance controls in the joined, disposable native deployment.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
module.exports.exerciseContinuousAppearance=async({page,shell,out,dock,at})=>{
 const choose=id=>require('./settings-nav.cjs').chooseSetting(page,id);
 const panel=()=>page.locator('[data-merge-slot="appearance"] [data-appearance-panel]');
 const themes=require('../lib/themes.json'),editors=require('../lib/editor-themes.json');
 const {normalizeAppearance}=await import('../lib/desktop.mjs');
 const original=normalizeAppearance(await page.evaluate(async()=>(await(await fetch('/gateway/desktop')).json()).appearance));
 const persisted=async values=>waitForNativeState(page,async values=>{const r=await fetch('/gateway/desktop',{cache:'no-store'});if(!r.ok)return false;const a=(await r.json()).appearance;return Object.entries(values).every(([k,v])=>a?.[k]===v);},values,{timeout:15000});
 const appearance=async()=>{if(await dock('Settings').isVisible()){await dock('Settings').click();await at('/settings/general','tutor');}else{await page.getByRole('link',{name:'AI settings',exact:true}).click();await at('/settings/connections','shell');await choose('tutor-general');await at('/settings/general','tutor');}await page.locator('[data-merge-slot="settings-navigation"][data-settings-engine="tutor"][data-settings-active="general"][data-camus-mounted="true"] [data-settings-id="tutor-general"][aria-current="page"]').waitFor({state:'attached'});await page.getByRole('combobox',{name:'Model output language',exact:true}).waitFor();await choose('tutor-appearance');await at('/settings/appearance','tutor');await panel().waitFor();};
 const pick=async id=>{const t=themes.find(t=>t.id===id);assert.ok(t);await panel().getByRole('button',{name:t.name+' '+t.detail,exact:true}).click();await persisted({theme:id});await page.waitForFunction(id=>document.documentElement.dataset.desktopTheme===id,id);};
 const save=async name=>fs.writeFileSync(path.join(out,name+'.png'),await page.screenshot({animations:'disabled'}),{flag:'wx'});
 const sample=async name=>require('./check-home.cjs').sampleTextBackground(page,out,name);
 const waitLibrary=async()=>{
  const rows=await page.evaluate(async()=>{const r=await fetch('/api/stages');if(!r.ok)throw Error('Native course list failed: '+r.status);return (await r.json()).stages;});assert(Array.isArray(rows));
  if(rows.length)await page.locator('#merge-native-content').getByText(rows[0].name,{exact:true}).filter({visible:true}).first().waitFor();else await page.getByText('No courses yet — create one above, or import a course.',{exact:true}).waitFor();
 };
 const layout=[];
 const checkLayout=async name=>{
  await page.evaluate(async()=>{await document.fonts.ready;window.scrollTo(0,0);});await page.waitForTimeout(300);
  const metrics=await page.evaluate(()=>({document:document.documentElement.scrollWidth,width:innerWidth,header:[...document.querySelector('.desktop-header').children].filter(e=>e.getClientRects().length&&getComputedStyle(e).display!=='none').map(e=>{const r=e.getBoundingClientRect();return {left:r.left,right:r.right};})}));
  layout.push({name,...metrics});assert.ok(metrics.document<=metrics.width+1,name+' document overflow at '+metrics.width);assert.ok(metrics.header.every(r=>r.left>=0&&r.right<=metrics.width+1),name+' header fits '+metrics.width);
  await save('continuous-'+name+'-'+metrics.width);
 };
 await page.emulateMedia({reducedMotion:'reduce'});await page.setViewportSize({width:1440,height:900});await appearance();
 assert.equal(await panel().getByRole('combobox',{name:'Editor syntax theme',exact:true}).locator('option').count(),editors.length+1);
 for(const [label,value,css] of [['Panel blur',1,'--glass-blur'],['Navigation blur',2,'--chrome-blur'],['Dialog blur',4,'--dialog-blur']]){
  const slider=panel().getByRole('slider',{name:label,exact:true});await slider.fill(String(value));await persisted({[{'Panel blur':'blur','Navigation blur':'chromeBlur','Dialog blur':'dialogBlur'}[label]]:value});assert.equal(await page.evaluate(css=>getComputedStyle(document.documentElement).getPropertyValue(css).trim(),css),value+'px');
 }
 for(const id of ['snow','cream']){
  await pick(id);assert.equal(await page.locator('html').getAttribute('data-theme-mode'),'light');assert.ok((await page.evaluate(()=>getComputedStyle(document.documentElement).colorScheme)).includes('only'));
  await save('continuous-appearance-'+id+'-1440x900');await sample('continuous-appearance-'+id);
  await choose('tutor-general');await at('/settings/general','tutor');await save('continuous-general-'+id+'-1440x900');await sample('continuous-general-'+id);
  await dock('Chat').click();await page.locator('#merge-native-content textarea:visible').first().waitFor();assert.equal(await page.locator('html').getAttribute('data-theme-mode'),'light');await save('continuous-chat-'+id+'-1440x900');await sample('continuous-chat-'+id);
  await dock('Classroom').click();await at('/classroom','classroom');await waitLibrary();assert.equal(await page.locator('html').getAttribute('data-theme-mode'),'light');await save('continuous-classroom-'+id+'-1440x900');await sample('continuous-classroom-'+id);
  await page.getByRole('link',{name:'AI settings',exact:true}).click();await at('/settings/connections','shell');await page.locator('[data-connections-ready="true"]').waitFor();await save('continuous-connections-'+id+'-1440x900');await sample('continuous-connections-'+id);
  await appearance();
 }
 // A real in-flight save must settle before the original native navigation.
 let release,started;const held=new Promise(r=>release=r),begun=new Promise(r=>started=r);
 const delay=async route=>{if(route.request().method()!=='POST')return route.continue();started();await held;await route.continue();};
 await page.route('**/gateway/desktop/appearance',delay);const graphite=themes.find(t=>t.id==='graphite');await panel().getByRole('button',{name:graphite.name+' '+graphite.detail,exact:true}).click();await begun;await choose('classroom-general');assert.equal(new URL(page.url()).pathname,'/settings/appearance');release();await page.waitForURL(u=>u.pathname==='/classroom'&&u.hash==='#settings/general');await persisted({theme:'graphite'});await page.unroute('**/gateway/desktop/appearance',delay);
 await page.locator('[data-camus-settings="true"]').getByRole('button',{name:'Close',exact:true}).last().click();await page.locator('[data-camus-settings="true"]').waitFor({state:'hidden'});await page.waitForFunction(()=>!document.getElementById('merge-native-content').inert);
 for(const [width,height] of [[1440,900],[1024,768],[768,1024],[390,844],[320,640]]){
  await page.setViewportSize({width,height});
  for(const name of ['Home','Chat','Classroom']){await dock(name).click();await page.locator('html[data-merge-native="'+(name==='Home'?'shell':name==='Chat'?'tutor':'classroom')+'"]').waitFor();if(name!=='Home')await page.locator('#merge-native-content textarea:visible').first().waitFor();await checkLayout(name.toLowerCase());}
  await appearance();await checkLayout('appearance');await choose('tutor-general');await at('/settings/general','tutor');await checkLayout('general');await choose('connections');await at('/settings/connections','shell');await page.locator('[data-connections-ready="true"]').waitFor();await checkLayout('connections');
 }
 await page.setViewportSize({width:1440,height:900});await appearance();
 const syntax=panel().getByRole('combobox',{name:'Editor syntax theme',exact:true});await syntax.selectOption('ghcolors');await persisted({editorTheme:'ghcolors'});await dock('Chat').click();await page.waitForFunction(()=>document.documentElement.dataset.editorTheme==='ghcolors');
 await page.getByRole('button',{name:'Appearance',exact:true}).click();await page.locator('dialog[open]').waitFor();await page.keyboard.press('Escape');await page.locator('dialog[open]').waitFor({state:'hidden'});assert.equal(await page.getByRole('button',{name:'Appearance',exact:true}).evaluate(e=>e===document.activeElement),true);
 // Restore only the synthetic owner's appearance through the actual controls.
 await appearance();for(const [field,label] of [['blur','Panel blur'],['chromeBlur','Navigation blur'],['dialogBlur','Dialog blur']])await panel().getByRole('slider',{name:label,exact:true}).fill(String(original[field]));await syntax.selectOption(original.editorTheme);await pick(original.theme==='system'?'graphite':original.theme);
 if(original.theme==='system'){await panel().getByRole('button',{name:'System Follow your device',exact:true}).click();await persisted({theme:'system'});}
 await persisted(original);
 fs.writeFileSync(path.join(out,'continuous-appearance-acceptance.json'),JSON.stringify({lightThemesAcrossEngines:true,liveBlurControls:true,inFlightPersistenceGuard:true,editorOptions:editors.length+1,editorAcrossEngines:true,keyboardDialogFocus:true,reducedMotion:true,layout,restored:true,limit:'Sampled layouts/contrast are bounded evidence; full feature responsiveness and owner visual approval remain.'},null,2),{flag:'wx'});
 console.log('PASS continuous appearance: light themes, real persistence, independent blur, save guard, syntax theme, keyboard focus and 30 layouts');
 if(process.env.CONTINUOUS_LIGHT_CHECKS==='1'){
  const context=await page.context().browser().newContext({storageState:await page.context().storageState(),viewport:{width:1440,height:900},colorScheme:'dark',reducedMotion:'reduce',serviceWorkers:'block'});
  try{await context.route('**/*',route=>new URL(route.request().url()).origin===shell?route.continue():route.abort());const target=await context.newPage();await require('./check-light.cjs').exerciseLight(target,{shell,tutor:shell,classroom:shell+'/classroom'},out);}finally{await context.close();}
 }

};
