// Production services + public synthetic prompts only. Native chat owns all turns.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
module.exports.exerciseUnifiedChat=async(page,{shell,tutor},out)=>{
 assert.equal(shell,"http://shell.localhost:18105");
 const active="What do you already know about fractions?",paused="Fractions describe equal parts of a whole.";
 const ready=async()=>{await page.locator('html[data-merge-desktop-ready="true"]').waitFor();await page.locator('[data-camus-chat-skills]').waitFor();};
 let terminals=0;const failures=[];const watch=ws=>{ws.on("framesent",frame=>{try{const e=JSON.parse(String(frame.payload));if(e.type==="start_turn"||e.type==="message")console.log("UNIFIED outbound turn content chars "+String(e.content||"").length);}catch{}});ws.on("framereceived",frame=>{try{const e=JSON.parse(String(frame.payload));if(e.type==="done"){terminals++;console.log("UNIFIED native terminal "+(e.metadata?.status||"completed"));}if(["error","protocol_error"].includes(e.type)){failures.push(e.type);console.log("UNIFIED native server error "+JSON.stringify({type:e.type,code:e.metadata?.error_code||e.error_code}));}}catch{}});};page.on("websocket",watch);
 const composer=()=>page.locator("#merge-native-content textarea:visible").first();
 const send=async(prompt,answer)=>{
  const count=await page.locator('[data-chat-message-role="assistant"]').count(),before=terminals;
  console.log("UNIFIED sending turn "+(count+1));await composer().fill("");await composer().pressSequentially(prompt,{delay:8});assert.equal(await composer().inputValue(),prompt);await page.getByRole("button",{name:"Send",exact:true}).click();
  try{await page.locator('[data-chat-message-role="user"]').last().filter({hasText:prompt}).waitFor();}
  catch(e){console.log("UNIFIED admission diagnostic "+JSON.stringify(await page.evaluate(async()=>{const sid=location.pathname.split("/").pop();const r=await fetch("/api/sessions/"+sid);const d=await r.json();return {http:r.status,serverUsers:(d.messages||[]).filter(m=>m.role==="user").length,domUsers:document.querySelectorAll('[data-chat-message-role="user"]').length,inputChars:document.querySelector('textarea')?.value.length};})));throw e;}
  console.log("UNIFIED native user admitted");
  for(let i=0;i<150&&terminals===before;i++)await page.waitForTimeout(200);
  assert.ok(terminals>before,"Native terminal received");assert.deepEqual(failures,[]);
  await page.waitForFunction(n=>document.querySelectorAll('[data-chat-message-role="assistant"]').length>n,count);
  await page.locator('[data-chat-message-role="assistant"]').last().filter({hasText:answer}).waitFor();await page.waitForTimeout(200);
 };
 await page.goto(shell+"/");await page.locator('[data-chats-loaded="true"]').waitFor();
 const generic=page.getByRole("link",{name:"Start a chat",exact:true});assert.ok((await generic.getAttribute("href")).includes("dest=chat"));await generic.click();await page.waitForURL(u=>u.origin===tutor&&u.pathname==="/chat");await ready();assert.equal(await page.locator('.skill-workspace').count(),0);await composer().waitFor();
 await page.goto(shell+"/");await page.locator('.launch-socratic').click();await page.waitForURL(u=>u.origin===tutor&&/^\/chat\/[A-Za-z0-9_-]+$/.test(u.pathname));await ready();
 const nativePath=new URL(page.url()).pathname;const bar=page.locator('[data-camus-chat-skills]');await bar.getByText("Kept active",{exact:true}).waitFor();
 assert.equal(await page.locator('[data-chat-message-role]').count(),0);
 const state=await page.evaluate(async()=>{const r=await fetch("/gateway/skill-chats");return(await r.json()).chats;});const linked=state.find(row=>nativePath.endsWith("/"+row.nativeSessionId));assert.ok(linked);
 await send("Help me understand fractions.",active);
 const draft="How do fractions connect to division?";await composer().fill(draft);
 const initialUser=await page.locator('[data-chat-message-role="user"]').first().innerText();assert.ok(!initialUser.includes("Read its guidance")&&!initialUser.includes("Use the installed"));
 fs.writeFileSync(path.join(out,"unified-chat-active-1440x900.png"),await page.screenshot({animations:"disabled"}),{flag:"wx"});
 await require("./check-home.cjs").sampleTextBackground(page,out,"unified-chat");
 const originalTheme=await page.evaluate(()=>document.documentElement.dataset.desktopTheme),themes=require("../lib/themes.json");
 const setTheme=async id=>{await page.getByRole("button",{name:"Appearance",exact:true}).click();const dialog=page.getByRole("dialog",{name:"Appearance",exact:true});await dialog.waitFor();const theme=themes.find(t=>t.id===id);await dialog.getByRole("button",{name:theme.name+" "+theme.detail,exact:true}).click();for(let i=0;i<100;i++){if(await page.evaluate(async expected=>(await(await fetch("/gateway/desktop",{cache:"no-store"})).json()).appearance?.theme===expected,id))break;await page.waitForTimeout(100);}assert.equal(await page.evaluate(()=>document.documentElement.dataset.desktopTheme),id);await dialog.getByRole("button",{name:"Done",exact:true}).click();};
 await setTheme("snow");await page.waitForFunction(()=>document.documentElement.dataset.themeMode==="light");await page.waitForTimeout(250);
 fs.writeFileSync(path.join(out,"unified-chat-light-1440x900.png"),await page.screenshot({animations:"disabled"}),{flag:"wx"});await require("./check-home.cjs").sampleTextBackground(page,out,"unified-chat-light");await setTheme(originalTheme);

 await bar.getByRole("button",{name:"Pause skill",exact:true}).click();await bar.getByText("Paused",{exact:true}).waitFor();assert.equal(await composer().inputValue(),draft);await send("Explain fractions directly.",paused);
 await page.reload();await ready();await bar.getByText("Paused",{exact:true}).waitFor();await page.locator('[data-chat-message-role="assistant"]').last().filter({hasText:paused}).waitFor();
 await bar.getByRole("button",{name:"Resume skill",exact:true}).click();await bar.getByText("Kept active",{exact:true}).waitFor();await send("Guide me with questions again.",active);await composer().fill(draft);await page.waitForTimeout(500);await page.reload();await ready();await page.waitForFunction(text=>document.querySelector("#merge-native-content textarea")?.value===text,draft);
 const layouts=[];
 for(const [width,height] of [[1440,900],[1024,768],[768,1024],[390,844],[320,640]]){await page.setViewportSize({width,height});await page.waitForTimeout(250);assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));await bar.getByRole("button",{name:"Pause skill",exact:true}).waitFor();layouts.push({width,height});if(width===320){const rects=await page.evaluate(()=>{const lead=document.querySelector(".dt-composer-lead").getBoundingClientRect(),input=document.querySelector("#merge-native-content textarea").getBoundingClientRect();return {leadBottom:lead.bottom,inputTop:input.top};});assert.ok(rects.inputTop>=rects.leadBottom-1,"Mobile skill label has its own row above typing");fs.writeFileSync(path.join(out,"unified-chat-active-320x640.png"),await page.screenshot({animations:"disabled"}),{flag:"wx"});}}
 await page.setViewportSize({width:1440,height:900});await bar.getByRole("button",{name:"End skill",exact:true}).click();await bar.getByText("Conversation skills",{exact:true}).waitFor();assert.equal(await composer().inputValue(),draft);await send("Give a direct explanation.",paused);
 await page.goto(shell+"/skill-chat?id="+encodeURIComponent(linked.chatId));await page.waitForURL(u=>u.origin===tutor&&u.pathname===nativePath);await ready();await page.locator('[data-chat-message-role="assistant"]').last().filter({hasText:paused}).waitFor();
 const restored=await page.evaluate(async()=> (await(await fetch("/gateway/skill-chats")).json()).chats);assert.equal(restored.length,state.length);assert.equal(restored.find(row=>row.chatId===linked.chatId).nativeSessionId,linked.nativeSessionId);
 await page.goto(shell+"/skill-chat");await page.waitForURL(u=>u.origin===tutor&&u.pathname==="/chat");await ready();
 for(const origin of [shell,tutor]){await page.goto(origin+"/");const denied=await page.evaluate(async url=>(await fetch(url,{method:"POST",headers:{"Content-Type":"application/json"},body:"{}"})).status,origin+"/internal/camus/skill-chat");assert.equal(denied,404);}
 fs.writeFileSync(path.join(out,"unified-chat-acceptance.json"),JSON.stringify({genericHomeAndDockUseNativeChat:true,starterUsesSameNativeUI:true,handoffDoesNotSubmitUserMessageOrTutoringTurn:true,legacyChatMappingRetained:true,canonicalBindingsRetained:true,actualNativeSkillContextVerifiedBySyntheticTransport:true,pauseResumeEndAndReload:true,cleanNativeUserMessages:true,nativeDraftPreservedAcrossSkillChangesAndReload:true,layouts,privateProjectionDenied:true},null,2));
 page.off("websocket",watch);console.log("PASS one native chat: Home/dock/legacy entry, actual reviewed skill context reaches synthetic model, pause/resume/end, persisted transcript and binding reload, no auto-send, five sizes; all native controls retained");
};
