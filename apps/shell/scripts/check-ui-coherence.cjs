// Isolated production-state audit. Baseline records defects; acceptance fails them.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
module.exports.exerciseUiCoherence=async({page,out,dock,at,conversationPath})=>{
 const findings=[],states=[];
 const report=(id,size,detail)=>findings.push({id,size,detail});
 const native=page.locator('#merge-native-content'),activity=native.getByRole('button',{name:'Activity',exact:true});
 await activity.click();const panel=native.locator('.dt-viewer-panel[data-open="true"]');await panel.waitFor();
 for(const [width,height] of [[1440,900],[2560,1440],[1024,768],[768,1024],[390,844],[1440,640]]){
  await page.setViewportSize({width,height});await page.waitForTimeout(360);
  const geometry=await page.evaluate(()=>{
   const box=selector=>{const el=document.querySelector(selector);if(!el)return null;const r=el.getBoundingClientRect();return {x:r.x,y:r.y,right:r.right,bottom:r.bottom,width:r.width,height:r.height};};
   return {header:box('.desktop-header'),native:box('#merge-native-content'),panel:box('.dt-viewer-panel[data-open="true"]'),skills:box('[data-camus-chat-skills]'),composer:box('#merge-native-content .dt-composer-surface')};
  });
  const size=width+'x'+height;states.push({size,geometry});
  assert.ok(geometry.panel,'Native viewer remains open on resize');
  if(geometry.panel.y<geometry.header.bottom-1)report('drawer-over-header',size,'Native dialog crosses shared header');
  if(geometry.panel.y<geometry.native.y-1||geometry.panel.right>geometry.native.right+1||geometry.panel.bottom>geometry.native.bottom+1)report('drawer-outside-workspace',size,'Native dialog exceeds its app workspace');
  if(geometry.skills&&geometry.panel.y<geometry.skills.bottom&&geometry.panel.right>geometry.skills.x&&geometry.panel.x<geometry.skills.right)report('drawer-over-skills',size,'Native dialog crosses first-party skill controls');
  if(width>=1200&&geometry.composer&&geometry.composer.right>geometry.panel.x+1)report('chat-under-drawer',size,'Wide chat composer does not reserve viewer width');
  if([1440,390].includes(width))await page.screenshot({path:path.join(out,'coherence-activity-'+size+'.png'),animations:'disabled'});
 }
 fs.writeFileSync(path.join(out,'ui-coherence-geometry.partial.json'),JSON.stringify({findings,states},null,2),{flag:'wx'});
 await page.setViewportSize({width:1440,height:900});await page.waitForTimeout(360);
 try{await panel.getByRole('button',{name:'Back to conversation',exact:true}).click({timeout:1500});}catch(error){if(process.env.UI_COHERENCE_CHECKS==='acceptance')throw error;report('activity-close-obstructed','1440x900','Back to conversation is covered by another control');await page.keyboard.press('Escape');}
 await page.waitForFunction(()=>!document.querySelector('.dt-viewer-panel[data-open="true"]'));await page.waitForTimeout(360);
 await activity.click();await panel.waitFor();await page.keyboard.press('Escape');await page.waitForFunction(()=>!document.querySelector('.dt-viewer-panel[data-open="true"]'));await page.waitForTimeout(360);
 const response=native.locator('[data-chat-message-role="assistant"]').last().locator('p').first();await response.waitFor();
 await response.evaluate(el=>{const range=document.createRange();range.selectNodeContents(el);const selection=getSelection();selection.removeAllRanges();selection.addRange(range);el.dispatchEvent(new MouseEvent('mouseup',{bubbles:true}));});
 const toolbar=page.getByRole('toolbar',{name:'Selected text',exact:true});await toolbar.waitFor();
 const styles=await toolbar.locator('button').evaluateAll(nodes=>nodes.map(el=>({name:el.getAttribute('aria-label')||el.textContent.trim(),color:getComputedStyle(el).color,visible:el.getBoundingClientRect().width>0})));
 assert.ok(styles.length,'Original selection actions remain present');
 for(const style of styles)if(style.color==='transparent'||/rgba\([^)]*,\s*0\)/.test(style.color))report('transparent-selection-actions','1440x900','A native selection action has transparent foreground');
 await page.screenshot({path:path.join(out,'coherence-selection-1440x900.png'),animations:'disabled'});
 await page.keyboard.press('Escape');await page.evaluate(()=>getSelection()?.removeAllRanges());
 await dock('Settings').click();await at('/settings/general','tutor');
 const brands=await page.evaluate(()=>{const result=[];const walk=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);while(walk.nextNode()){const node=walk.currentNode,el=node.parentElement;if(!el||el.closest('script,style,pre,code,textarea,[contenteditable],[data-chat-message-role]')||!el.checkVisibility?.())continue;const text=node.nodeValue.trim();if(/DeepTutor|OpenMAIC/i.test(text))result.push(text.slice(0,180));}return [...new Set(result)];});
 if(brands.length)report('visible-upstream-brand','settings/general',{labels:brands});
 if(await page.evaluate(()=>document.documentElement.hasAttribute('data-camus-chatbar')))report('stale-chat-spacing','settings/general','Chat toolbar reservation remains on same-engine Settings');
 await dock('Chat').click();await at(conversationPath,'tutor');
 fs.writeFileSync(path.join(out,'ui-coherence-audit.json'),JSON.stringify({mode:process.env.UI_COHERENCE_CHECKS,findings,states,selectionActions:styles,originalActivityCloseAndEscape:{backButton:!findings.some(row=>row.id==='activity-close-obstructed'),escape:true},limit:'Initial drawer/selection/Settings-branding baseline only; other controls, all themes/keyboard/zoom/portal states and full feature audit remain.'},null,2),{flag:'wx'});
 if(process.env.UI_COHERENCE_CHECKS==='acceptance')assert.deepEqual(findings,[],'Camus coherence defects remain');
 else {assert.ok(findings.length,'Expected baseline defects must reproduce');console.log('REPRODUCED '+findings.length+' failing Camus UI checks across '+states.length+' viewport states; this is a failing baseline, not UI acceptance');}
};
