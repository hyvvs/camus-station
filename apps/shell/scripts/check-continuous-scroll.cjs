// Preserve the original native reader's actual position; no replacement scroller.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
module.exports.exerciseContinuousScroll=async({page,out,dock,composer,at,conversationPath})=>{
 await composer().fill('CONTINUOUS_SCROLL_ACCEPTANCE');await page.getByRole('button',{name:'Send',exact:true}).click();
 await page.locator('[data-chat-message-role="assistant"]:visible').filter({hasText:'Reading section 60.'}).waitFor({timeout:30000});await page.getByRole('button',{name:'Stop generating',exact:true}).waitFor({state:'hidden'});
 const reader=page.locator('[data-chat-scroll-root="true"]:visible');await reader.waitFor();await page.waitForFunction(()=>{const e=document.querySelector('[data-chat-scroll-root="true"]');return e&&e.scrollHeight>e.clientHeight+2500;});
 await reader.hover();await page.mouse.wheel(0,-700);await page.waitForFunction(()=>{const e=document.querySelector('[data-chat-scroll-root="true"]');return e&&e.scrollTop>50&&e.scrollHeight-e.clientHeight-e.scrollTop>300;});await page.waitForTimeout(200);
 const before=await reader.evaluate(e=>({top:e.scrollTop,height:e.scrollHeight,viewport:e.clientHeight}));await dock('Classroom').click();await at('/classroom','classroom');await dock('Chat').click();await at(conversationPath,'tutor');
 await page.waitForFunction(before=>{const e=document.querySelector('[data-chat-scroll-root="true"]');return e&&Math.abs(e.scrollTop-before)<2;},before.top,{timeout:4000});const after=await reader.evaluate(e=>({top:e.scrollTop,height:e.scrollHeight,viewport:e.clientHeight}));assert.ok(Math.abs(after.top-before.top)<2,'Native reading position must survive switching engines');
 fs.writeFileSync(path.join(out,'continuous-scroll-acceptance.json'),JSON.stringify({nativeReader:true,actualWheelGesture:true,before,after,positionRetainedAcrossEngines:true,limit:'Current native Chat reading position only; all other reading/media/resource contexts remain required.'},null,2),{flag:'wx'});
 console.log('PASS native reading position: actual long streamed reply and wheel gesture survive the cross-engine round trip');
};
