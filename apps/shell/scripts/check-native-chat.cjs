// Disposable owner + local synthetic model only; never real credentials/content.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
module.exports.exerciseNativeChat=async(page,{shell,tutor},out)=>{
 assert.equal(shell,"http://shell.localhost:18105");let frames=0,createdSession=null,terminal=null;const serverErrors=[];
 const responses=[];
 const note=r=>{const u=new URL(r.url());if(u.pathname.startsWith("/api/") && (r.request().method()!=="GET" || r.status()>=400 || /events|stream/.test(u.pathname)))responses.push({path:u.pathname.replace(/[a-f0-9-]{24,}/g,"<id>"),method:r.request().method(),status:r.status(),type:r.headers()["content-type"]});};
 page.on("response",note);

 const watch=ws=>{console.log("NATIVE CHAT socket "+new URL(ws.url()).pathname);ws.on("socketerror",error=>console.log("NATIVE CHAT socket error "+(String(error).match(/(?:\b[45]\d\d\b|ERR_[A-Z_]+)/g)||[]).join(",")));ws.on("framereceived",frame=>{frames++;try{const event=JSON.parse(String(frame.payload));if(event.type==="session"&&!createdSession)createdSession=event.metadata?.session_id||event.session_id;if(event.type==="done")terminal={status:event.metadata?.status||"completed"};if(["error","protocol_error"].includes(event.type)){serverErrors.push(event.type);const content=String(event.content||event.message||"");console.log("NATIVE CHAT server error "+JSON.stringify({type:event.type,codes:content.match(/\b[45]\d\d\b/g)||[],missingModule:(content.match(/No module named ['"]([a-zA-Z0-9_.-]+)['"]/)||[])[1]}));}}catch{}});};page.on("websocket",watch);
 await page.goto(shell+"/settings/connections",{waitUntil:"domcontentloaded"});await page.locator('[data-connections-ready="true"]').waitFor();
 await page.getByRole("link",{name:"Chat",exact:true}).click();await page.waitForURL(u=>u.origin===tutor&&u.pathname==="/chat");
 await page.locator('html[data-merge-desktop-ready="true"]').waitFor();await page.getByRole("button",{name:"New chat",exact:true}).click();
 const inventory=await page.evaluate(async()=>{const r=await fetch("/api/modules");const d=await r.json();return {status:r.status,knowledge:d.modules.find(m=>m.id==="knowledge").enabled};});
 assert.deepEqual(inventory,{status:200,knowledge:false});
 const scope=new URL(page.url()).search;await page.waitForTimeout(350);await page.getByPlaceholder("How can I help you today?",{exact:true}).fill("Verify this learning connection.");await page.getByRole("button",{name:"Send",exact:true}).click();
 await page.locator('[data-chat-message-role="user"]').filter({hasText:"Verify this learning connection."}).waitFor();
 console.log("NATIVE CHAT user turn admitted");
 const answer=page.locator('[data-chat-message-role="assistant"]:visible').last();
 try{await answer.filter({hasText:"Synthetic transport verification completed."}).waitFor({timeout:30000});}
 catch(error){console.log("NATIVE CHAT HTTP diagnostic "+JSON.stringify(responses));throw error;}

 await page.getByRole("button",{name:"Stop generating",exact:true}).waitFor({state:"hidden"});
 assert.deepEqual(terminal,{status:"completed"});assert.deepEqual(serverErrors,[]);console.log("NATIVE CHAT synthetic streamed reply rendered; terminal completed with no server error");assert.ok(createdSession,"The native server acknowledged a durable session");
 await page.goto(tutor+"/chat/"+encodeURIComponent(createdSession)+scope,{waitUntil:"domcontentloaded"});await answer.filter({hasText:"Synthetic transport verification completed."}).waitFor();
 await page.reload({waitUntil:"domcontentloaded"});await answer.filter({hasText:"Synthetic transport verification completed."}).waitFor();
 fs.writeFileSync(path.join(out,"native-chat-admission.json"),JSON.stringify({knowledgeModuleEnabled:false,sourceDiscoveryStillUnavailable:true,actualUserTurnAdmitted:true,syntheticTransportReply:true,transcriptReload:true,terminalStatus:terminal.status,serverErrors:serverErrors.length,receivedFrames:frames},null,2));
 page.off("websocket",watch);page.off("response",note);console.log("PASS actual native plain-chat turn, model bridge transport, streamed assistant reply and transcript reload with Knowledge explicitly disabled; no fabricated source catalogue");
};
