// Actual native APIs/turns through one authenticated origin, isolated owner only.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
module.exports.exerciseContinuousNative=async(page,{shell,tutor,classroom},out)=>{
 assert.equal(shell,'http://shell.localhost:18105');
 const authorityCookies=(await page.context().cookies(shell)).filter(c=>c.name==='merge_sid_dev'||c.name==='merge_csrf_dev');
 assert.equal(authorityCookies.length,2);
 const context=await page.context().browser().newContext();
 const handoffs=[];context.on('request',r=>{if(/\/gateway\/auth\/sso\//.test(new URL(r.url()).pathname))handoffs.push('sso');});
 await context.route('**/*',route=>new URL(route.request().url()).origin===shell?route.continue():route.abort());
 await context.addCookies(authorityCookies);
 const app=await context.newPage();app.setDefaultTimeout(45000);
 try{
  await app.goto(shell+'/',{waitUntil:'domcontentloaded'});
  assert.equal((await context.cookies(tutor)).length,0);assert.equal((await context.cookies(classroom)).length,0);
  const checks=await app.evaluate(async()=>{
   const call=async(url,body)=>{const r=await fetch(url,body?{method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer forged'},body:JSON.stringify(body)}:{headers:{'Authorization':'Bearer forged'}});return {status:r.status,body:await r.json()};};
   const tutor=await call('/native/tutor/api/auth/status'),classroom=await call('/api/stages');
   const workspace=await call('/native/tutor/api/settings/workspace/registrations',{name:'Continuous study'});
   return {tutor:{status:tutor.status,authenticated:tutor.body.authenticated,admin:tutor.body.is_admin},classroom:{status:classroom.status,empty:Array.isArray(classroom.body.stages)&&classroom.body.stages.length===0},workspace:{status:workspace.status,id:workspace.body.workspace?.workspace_id}};
  });
  assert.deepEqual(checks.tutor,{status:200,authenticated:true,admin:true});assert.deepEqual(checks.classroom,{status:200,empty:true});assert.equal(checks.workspace.status,200);assert.ok(checks.workspace.id);
  let nativeAdministration=false;
  if(process.env.CONTINUOUS_OWNER_ADMIN_CHECKS==='1'){
   const capability=await app.evaluate(async()=>{
    const response=await fetch('/gateway/engines/classroom/availability');
    const guarded=await fetch('/api/sandbox/settings');
    return {status:response.status,body:await response.json(),missingNativeHeaderStatus:guarded.status};
   });
   assert.equal(capability.status,200);assert.deepEqual(capability.body,{agentRuntime:false,serverPersistence:true,sandboxWorkspace:false});assert.equal(capability.missingNativeHeaderStatus,403);nativeAdministration=true;
  }
  console.log('CONTINUOUS native authority-only context: native owner APIs and original workspace write pass without target sessions');
  const turn=async(scope)=>app.evaluate(scope=>new Promise((resolve,reject)=>{
   const socket=new WebSocket(location.origin.replace(/^http/,'ws')+'/native/tutor/ws?dt_workspace='+encodeURIComponent(scope));
   const result={session:null,done:null,errors:[],content:false,events:0};const timer=setTimeout(()=>{socket.close();reject(new Error('Native common-origin turn timeout'));},40000);
   socket.onopen=()=>socket.send(JSON.stringify({type:'start_turn',protocol_version:'2.0',capability:'chat',content:'Verify this learning connection.',client_submission_id:crypto.randomUUID()}));
   socket.onmessage=event=>{const message=JSON.parse(event.data);result.events++;if(message.type==='session')result.session=message.metadata?.session_id||message.session_id;if(['error','protocol_error'].includes(message.type))result.errors.push(message.metadata?.error_code||message.type);if(JSON.stringify(message).includes('Synthetic transport verification completed.'))result.content=true;if(message.type==='done'){result.done=message.metadata?.status||'completed';clearTimeout(timer);socket.close();resolve(result);}};
   socket.onerror=()=>{clearTimeout(timer);reject(new Error('Native common-origin WebSocket error'));};
  }),scope);
  const forged=await app.evaluate(()=>new Promise(resolve=>{const ws=new WebSocket(location.origin.replace(/^http/,'ws')+'/native/tutor/ws?token=forged');ws.onopen=()=>{ws.close();resolve(true);};ws.onerror=()=>resolve(false);ws.onclose=()=>resolve(false);}));assert.equal(forged,false);
  const general=await turn(''),scoped=await turn(checks.workspace.id);
  for(const result of [general,scoped]){assert.equal(result.done,'completed');assert.deepEqual(result.errors,[]);assert.ok(result.session&&result.content&&result.events>1);}
  assert.notEqual(general.session,scoped.session);
  const persisted=await app.evaluate(async({general,scoped,workspace})=>{
   const read=async(id,scope)=>{const r=await fetch('/native/tutor/api/sessions/'+encodeURIComponent(id)+'?dt_workspace='+encodeURIComponent(scope));const value=await r.json();return {status:r.status,answer:JSON.stringify(value.messages||[]).includes('Synthetic transport verification completed.')};};
   return {general:await read(general,''),scoped:await read(scoped,workspace),wrongScope:await read(scoped,'')};
  },{general:general.session,scoped:scoped.session,workspace:checks.workspace.id});
  assert.deepEqual(persisted.general,{status:200,answer:true});assert.deepEqual(persisted.scoped,{status:200,answer:true});assert.equal(persisted.wrongScope.status,404);
  await app.reload({waitUntil:'domcontentloaded'});
  const again=await app.evaluate(async()=>({tutor:(await fetch('/native/tutor/api/auth/status')).status,classroom:(await fetch('/api/stages')).status}));assert.deepEqual(again,{tutor:200,classroom:200});assert.deepEqual(handoffs,[]);
  assert.ok(!(await context.cookies(shell)).some(c=>c.name==='dt_token'));
  fs.writeFileSync(path.join(out,'continuous-native-acceptance.json'),JSON.stringify({singleOrigin:shell,targetSessionsRequired:false,nativeOwnerApis:true,nativeWorkspaceWrite:true,originalBrowserAuthorizationReplaced:true,nativeWsSyntheticTurns:2,nativeTranscriptReadback:true,independentWorkspaceScopes:true,wrongScopeStatus:404,reload:true,ssoHandoffs:0,nativeCredentialInBrowser:false,callerWsTokenDenied:true,nativeInstallationAdministration:nativeAdministration,limit:'Transport and native persistence acceptance; persistent shared UI, native styling/route guards, jobs and full feature parity remain unaccepted.'},null,2),{flag:'wx'});
  console.log('PASS common-origin real native transport: two completed synthetic WS turns, original durable transcripts and independent workspace scopes, 404 cross-scope, reload/zero SSO, no native browser credential');
 }finally{await context.close();}
};
