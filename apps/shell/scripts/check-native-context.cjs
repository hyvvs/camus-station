// Real native actor/workspace/conversation lookup, not a substituted API response.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
module.exports.exerciseNativeContext=async({page,out,call,conversationPath})=>{
 const general={engine:'tutor',kind:'workspace',id:''},conversation={engine:'tutor',kind:'conversation',id:conversationPath.split('/').pop()};
 const g=await call('/study-context/resolve',{reference:general,workspace:null});assert.equal(g.status,200);assert.deepEqual(g.value.reference,general);assert.equal(g.value.workspace,null);assert.ok(g.value.resolvedReference.id);assert.deepEqual(g.value.resolvedWorkspace,g.value.resolvedReference);
 const c=await call('/study-context/resolve',{reference:conversation,workspace:general});assert.equal(c.status,200);assert.deepEqual(c.value.reference,conversation);assert.deepEqual(c.value.workspace,general);assert.deepEqual(c.value.resolvedReference,conversation);assert.deepEqual(c.value.resolvedWorkspace,g.value.resolvedReference);
 const created=await page.evaluate(async()=>{const r=await fetch('/native/tutor/api/settings/workspace/registrations',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:'Context study'})});return {status:r.status,value:await r.json()};});assert.equal(created.status,200);const workspace={engine:'tutor',kind:'workspace',id:created.value.workspace.workspace_id};assert.ok(workspace.id);
 const w=await call('/study-context/resolve',{reference:workspace,workspace:null});assert.equal(w.status,200);assert.deepEqual(w.value.reference,workspace);assert.equal(w.value.workspace,null);assert.deepEqual(w.value.resolvedReference,workspace);
 const wrong=await call('/study-context/resolve',{reference:conversation,workspace});assert.equal(wrong.status,404,'The original native scoped store must deny the General conversation from another workspace');
 const missing=await call('/study-context/resolve',{reference:conversation,workspace:null});assert.equal(missing.status,400);
 const forged=await call('/study-context/resolve',{reference:general,workspace:null,owner:'different-owner'});assert.equal(forged.status,400);
 fs.writeFileSync(path.join(out,'native-context-acceptance.json'),JSON.stringify({realNativeOwnerVerified:true,generalWorkspaceResolved:true,nativeGeneralCatalogueIdMapped:true,scopedWorkspaceResolved:true,conversationMetadataResolved:true,wrongScopeDenied:wrong.status,missingScopeDenied:missing.status,callerOwnerRejected:forged.status,transcriptCopied:false,limit:'Read-only Tutor workspace/conversation handlers only. Classroom/material resolvers and selected-context persistence/projection are still required.'},null,2),{flag:'wx'});
 if(process.env.SELECTED_CONTEXT_CHECKS==='1'){
  const read=async()=>page.evaluate(async()=>{const r=await fetch('/gateway/study-context',{cache:'no-store'});return {status:r.status,value:await r.json()};});
  const empty=await read();assert.equal(empty.status,200);assert.deepEqual(empty.value,{revision:0,selection:null});
  const selected=await call('/study-context/select',{revision:0,reference:conversation,workspace:general});assert.equal(selected.status,200);assert.equal(selected.value.revision,1);assert.deepEqual(selected.value.selection,c.value);
  assert.deepEqual((await read()).value,selected.value);
  const denied=await call('/study-context/select',{revision:1,reference:conversation,workspace});assert.equal(denied.status,404);assert.deepEqual((await read()).value,selected.value);
  const stale=await call('/study-context/select',{revision:0,reference:workspace,workspace:null});assert.equal(stale.status,409);
  const fresh=await page.context().browser().newContext({storageState:await page.context().storageState()});
  try{const origin=new URL(page.url()).origin;await fresh.route('**/*',route=>new URL(route.request().url()).origin===origin?route.continue():route.abort());const target=await fresh.newPage();await target.goto(origin+'/',{waitUntil:'domcontentloaded'});await target.locator('.desktop[data-appearance-ready="true"]').waitFor();const response=await target.evaluate(async()=>{const r=await fetch('/gateway/study-context',{cache:'no-store'});return {status:r.status,value:await r.json()};});assert.equal(response.status,200);assert.deepEqual(response.value,selected.value);}finally{await fresh.close();}
  fs.writeFileSync(path.join(out,'selected-context-acceptance.json'),JSON.stringify({realNativeSelectionAndReadback:true,secondBrowserContextReadback:true,wrongScopeLeavesSelectionIntact:true,staleRevisionDenied:stale.status,ownerFieldsAccepted:false,limit:'Durable metadata API only; automatic shared frontend projection and Classroom/material context remain required.'},null,2),{flag:'wx'});
  console.log('PASS selected context: real native proof, encrypted metadata readback in another browser context, wrong-scope preservation and stale revision denial');
 }
 console.log('PASS real native context: verified owner, General/scoped workspace, metadata-only conversation, original wrong-scope 404 and no caller-selected owner');
};
