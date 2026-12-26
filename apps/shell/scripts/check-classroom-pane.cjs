// Existing native rail under the persistent Camus frame; no model request.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
module.exports.exerciseClassroomPane=async({page,out,id,capture,navigate})=>{
 const words=require('../../../upstream/openmaic/lib/i18n/locales/en-US.json');
 const expand=page.getByRole('button',{name:words.edit.nav.expand,exact:true});if(await expand.isVisible())await expand.click();
 await page.waitForFunction(()=>document.querySelector('[data-camus-page-rail]')?.getAttribute('data-collapsed')==='false');await page.waitForTimeout(350);
 const rail=page.locator('[data-camus-page-rail]').filter({visible:true});
 const oldHome=rail.locator('button[title='+JSON.stringify(words.generation.backToHome)+']');
 const baseline={redundantHomeControls:await oldHome.count(),sharedHome:await page.locator('.desktop-dock a[href="/"]').count()};
 fs.writeFileSync(path.join(out,'classroom-pane-coherence.private.json'),JSON.stringify(baseline,null,2));
 await capture('shared-pane-header');
 assert.equal(baseline.redundantHomeControls,0,'Native rail repeats the shared app brand/Home');assert.equal(baseline.sharedHome,1,'Shared Home action was lost');
 const collapse=page.getByTestId('page-rail-collapse');await collapse.click();await page.waitForFunction(()=>document.querySelector('[data-camus-page-rail]')?.getAttribute('data-collapsed')==='true');await capture('rail-collapsed');
 await expand.click();await page.waitForTimeout(350);
 const separator=page.getByRole('separator',{name:words.edit.nav.deckLabel,exact:true});await page.getByTestId('scene-item').first().focus();await page.keyboard.press('Shift+Tab');await page.keyboard.press('Shift+Tab');assert.ok(await separator.evaluate(e=>document.activeElement===e),'Resize handle is missing from native keyboard order');
 const initial=Number(await separator.getAttribute('aria-valuenow'));const delta=initial<350?10:-10;const sceneClasses=await page.getByTestId('scene-item').evaluateAll(nodes=>nodes.map(n=>n.className));const ring=await separator.evaluate(e=>{const s=getComputedStyle(e);return {style:s.outlineStyle,width:parseFloat(s.outlineWidth)};});assert.notEqual(ring.style,'none');assert.ok(ring.width>=2);
 await page.keyboard.press(delta>0?'ArrowRight':'ArrowLeft');
 await page.waitForFunction(expected=>Number(document.querySelector('[data-testid="page-rail-resize"]')?.getAttribute('aria-valuenow'))===expected,initial+delta);
 assert.equal(await page.getByTestId('scene-item').count(),3);assert.deepEqual(await page.getByTestId('scene-item').evaluateAll(nodes=>nodes.map(n=>n.className)),sceneClasses,'Resize keys changed the selected lesson');await capture('rail-keyboard-resized');
 await page.keyboard.press('Home');assert.equal(await separator.getAttribute('aria-valuenow'),'170');await page.keyboard.press('End');assert.equal(await separator.getAttribute('aria-valuenow'),'400');assert.deepEqual(await page.getByTestId('scene-item').evaluateAll(nodes=>nodes.map(n=>n.className)),sceneClasses,'Resize limits changed the selected lesson');
 // Return near the original persisted native width with the same keyboard control.
 const moves=Math.round((400-initial)/10);for(let i=0;i<moves;i++)await page.keyboard.press('ArrowLeft');
 await page.getByTestId('scene-item').first().focus();await page.keyboard.press('s');await page.waitForFunction(()=>document.querySelector('[data-camus-page-rail]')?.getAttribute('data-collapsed')==='true');await capture('rail-shortcut-collapsed');await page.keyboard.press('s');await page.waitForFunction(()=>document.querySelector('[data-camus-page-rail]')?.getAttribute('data-collapsed')==='false');
 const grip=page.getByTestId('page-rail-resize');await grip.waitFor({state:'visible'});await page.waitForTimeout(350);const rect=await grip.boundingBox();const beforeWidth=await rail.evaluate(e=>e.getBoundingClientRect().width);const pointerDelta=beforeWidth<330?35:-35;
 await page.mouse.move(rect.x+rect.width/2,rect.y+Math.min(rect.height/2,150));await page.mouse.down();await page.mouse.move(rect.x+rect.width/2+pointerDelta,rect.y+Math.min(rect.height/2,150),{steps:6});await page.mouse.up();await page.waitForTimeout(400);const resized=await rail.evaluate(e=>e.getBoundingClientRect().width);assert.ok(Math.abs(resized-beforeWidth)>=30,'Original native pointer resize did not work');await capture('rail-pointer-resized');
 // The native duplicate pointed to this same Home destination; retain it once.
 const home=page.locator('.desktop-dock a[href="/"]');await home.focus();await page.keyboard.press('Enter');await page.waitForURL(u=>u.pathname==='/');
 await page.goBack();await page.waitForURL(u=>u.pathname==='/classroom/'+id);await page.waitForTimeout(500);assert.ok(Math.abs((await rail.evaluate(e=>e.getBoundingClientRect().width))-resized)<2);assert.equal(await page.getByTestId('scene-item').count(),3);await module.exports.exerciseDockTooltip({page,out,label:'home-back'});await capture('home-back-retained-rail');
 fs.writeFileSync(path.join(out,'classroom-pane-coherence.private.json'),JSON.stringify({...baseline,keyboardResize:true,pointerResize:true,collapseAndShortcut:true,sharedHomeAndBack:true,retainedWidth:true},null,2));
};


module.exports.exerciseDockTooltip=async({page,out,label})=>{
 const home=page.locator('.desktop-dock a[href="/"]'),tip=home.locator('.dock-tooltip');
 await home.focus();await page.keyboard.press('Tab');await page.keyboard.press('Shift+Tab');
 const visible=()=>document.querySelector('.desktop-dock a[href="/"] .dock-tooltip')?.checkVisibility({checkOpacity:true,checkVisibilityCSS:true});
 await page.waitForFunction(visible);
 const ink=await tip.evaluate(e=>{const s=getComputedStyle(e);return {foreground:s.color,background:s.backgroundColor,opacity:s.opacity};});
 const rgb=value=>{const a=value.match(/[0-9.]+/g).map(Number);assert.ok(a.length===3||a[3]===1,'Tooltip color is not opaque');return a.slice(0,3);};
 const luminance=values=>values.map(v=>{v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4;}).reduce((a,v,i)=>a+v*[.2126,.7152,.0722][i],0);
 const a=luminance(rgb(ink.foreground)),b=luminance(rgb(ink.background)),contrast=(Math.max(a,b)+.05)/(Math.min(a,b)+.05);assert.ok(contrast>=4.5,'Unreadable shared dock tooltip');
 await tip.screenshot({path:path.join(out,'dock-tooltip-'+label+'.png'),animations:'disabled'});
 const hidden=()=>![...document.querySelectorAll('.dock-tooltip')].some(e=>e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}));
 await page.keyboard.press('Escape');await page.waitForFunction(hidden);assert.ok(await home.evaluate(e=>document.activeElement===e),'Dismissing a tooltip moved keyboard focus');
 await page.keyboard.press('Tab');await page.keyboard.press('Shift+Tab');await page.waitForFunction(visible);await page.keyboard.press('Escape');await page.waitForFunction(hidden);
 fs.writeFileSync(path.join(out,'dock-tooltip-'+label+'.private.json'),JSON.stringify({...ink,contrast,escapeDismissal:true,focusRetained:true,keyboardReopen:true},null,2));
};
