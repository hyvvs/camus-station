// Real original native uploads, scoped file stores, material metadata and course revisions.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
module.exports.exerciseMaterialResolution=async({page,out,call,conversationPath})=>{
 const pdf=require('./check-native-documents.cjs').syntheticPdf(),base64=pdf.toString('base64'),hash=crypto.createHash('sha256').update(pdf).digest('hex');
 const api=(route,method='GET',body)=>page.evaluate(async({route,method,body})=>{
  let payload,headers={};
  if(body?.form){payload=new FormData();for(const [key,value] of Object.entries(body.form))payload.append(key,value);}
  else if(body?.pdf){const bytes=Uint8Array.from(atob(body.pdf),c=>c.charCodeAt(0));if(body.classroom){payload=bytes;headers={'Content-Type':'application/pdf','X-Material-Filename':'synthetic-scope.pdf'};}else{payload=new FormData();payload.append('file',new Blob([bytes],{type:'application/pdf'}),'synthetic-scope.pdf');payload.append('filename','synthetic-scope.pdf');payload.append('mime_type','application/pdf');}}
  else if(body){payload=JSON.stringify(body);headers={'Content-Type':'application/json'};}
  const r=await fetch(route,{method,headers,body:payload});let value=null;if(r.ok&&r.headers.get('content-type')?.includes('application/pdf')){const bytes=await r.arrayBuffer();value={sha256:Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))).map(v=>v.toString(16).padStart(2,'0')).join('')};}else{try{value=await r.json();}catch{}}return {status:r.status,value,csp:r.headers.get('content-security-policy')};
 },{route,method,body});
 for(const route of ['/files/outputs/missing-synthetic.txt','/files/attachments/synthetic-session/synthetic-id/synthetic.pdf','/files/workspace-items/synthetic-workspace/synthetic-item']){const denied=await api('/native/tutor'+route+'?dt_workspace=');assert.equal(denied.status,404);assert.equal(typeof denied.value?.detail,'string');assert.ok(denied.csp?.includes('sandbox allow-scripts allow-popups allow-downloads'));}
 const workspace=(engine,id)=>({engine,kind:'workspace',id}),pointer=(engine,kind,id,scope)=>({reference:{engine,kind,id},workspace:scope});
 const general=workspace('tutor',''),context=pointer('tutor','conversation',conversationPath.split('/').pop(),general);
 const registration=await api('/native/tutor/api/settings/workspace/registrations','POST',{name:'Material source scope'});assert.equal(registration.status,200);const scoped=workspace('tutor',registration.value.workspace.workspace_id);
 const uploads=[];
 for(const source of [general,scoped]){
  const uploaded=await api('/native/tutor/files/library/?dt_workspace='+encodeURIComponent(source.id),'POST',{pdf:base64});assert.equal(uploaded.status,200);assert.equal(uploaded.value.sha256,hash);uploads.push(pointer('tutor','file',uploaded.value.id,source));
 }
 assert.notEqual(uploads[0].reference.id,uploads[1].reference.id);
 for(const source of uploads){const raw=await api('/native/tutor/files/library/'+encodeURIComponent(source.reference.id)+'/download?dt_workspace='+encodeURIComponent(source.workspace.id));assert.equal(raw.status,200);assert.equal(raw.value.sha256,hash);assert.ok(raw.csp?.includes('sandbox allow-scripts allow-popups allow-downloads'));}
 const classroom=await api('/api/materials?extract=false','POST',{pdf:base64,classroom:true});assert.equal(classroom.status,201);const classroomPointer=pointer('classroom','material',classroom.value.materialId,null);assert.ok(classroomPointer.reference.id);
 const resolve=(references,mode='selected',destination=context)=>call('/study-context/materials/resolve',{context:destination,selection:{mode,references}});
 const mixed=await resolve([uploads[1],classroomPointer,uploads[0]]);assert.equal(mixed.status,200);assert.deepEqual(mixed.value.references.map(v=>v.reference),[uploads[1].reference,classroomPointer.reference,uploads[0].reference]);
 assert.equal(mixed.value.references[0].version.value,hash);assert.equal(mixed.value.references[2].version.value,hash);assert.equal(mixed.value.references[1].version.kind,'native-metadata');
 assert.equal(mixed.value.references[0].resolvedWorkspace.id,scoped.id);assert.ok(mixed.value.references[2].resolvedWorkspace.id);
 assert.equal(JSON.stringify(mixed.value).includes('synthetic-scope.pdf'),false);assert.equal(JSON.stringify(mixed.value).includes('library_path'),false);
 const selected=process.env.MATERIAL_SELECTION_CHECKS==='1'?await require('./check-material-selection.cjs').exerciseSelection({page,api,call,context,refs:[uploads[1],classroomPointer,uploads[0]],out}):null;
 const wrong=await resolve([{...uploads[0],workspace:scoped}]);assert.equal(wrong.status,404);
 const unscoped=await resolve([{...uploads[0],workspace:null}]);assert.equal(unscoped.status,400);
 const empty=await resolve([],'none');assert.equal(empty.status,200);assert.equal(empty.value.policy,'none');assert.deepEqual(empty.value.references,[]);
 const inherited=await resolve([],'inherit');assert.equal(inherited.status,200);assert.equal(inherited.value.policy,'native');assert.deepEqual(inherited.value.references,[]);
 const created=await api('/api/stages','POST',{name:'Synthetic context course'});assert.equal(created.status,201);const stage=pointer('classroom','stage',created.value.stage.id,null);
 const initial=await resolve([],'inherit',stage);assert.equal(initial.status,200);assert.equal(initial.value.context.version.kind,'native-revision');const revision=initial.value.context.version.value;
 assert.equal((await api('/api/stages/'+stage.reference.id,'PATCH',{name:'Synthetic context course revised'})).status,200);
 const changed=await resolve([],'inherit',stage);assert.equal(changed.status,200);assert.ok(changed.value.context.version.value>revision);
 assert.equal((await api('/api/stages/'+stage.reference.id,'DELETE')).status,200);assert.equal((await resolve([],'inherit',stage)).status,404);
 for(const source of uploads){assert.equal((await api('/native/tutor/files/library/'+encodeURIComponent(source.reference.id)+'?dt_workspace='+encodeURIComponent(source.workspace.id),'DELETE')).status,200);assert.equal((await resolve([source])).status,404);}
 if(selected)await selected.afterDelete();
 fs.writeFileSync(path.join(out,'material-context-acceptance.json'),JSON.stringify({originalTutorGeneralAndExplicitWorkspaceUploads:true,originalSha256Matched:true,originalNativeDownloadBytesMatched:true,originalClassroomUploadAndMetadata:true,orderedMixedSourceResolution:true,wrongScopeDenied:wrong.status,missingScopeDenied:unscoped.status,explicitNoneAndNativeInheritancePreserved:true,originalClassroomCourseRevisionAndDeletedContext:true,softDeletedFilesDenied:true,payloadCopiedByGateway:false,modelTurnsForTheseOperations:0,limit:'Registered metadata only; shared index/UI/citation reuse, source-byte transfer, Reader/Book/Knowledge kinds, Classroom session-scoped actual grants and full composed learning journeys remain.'},null,2),{flag:'wx'});
 if(process.env.MATERIAL_CATALOG_CHECKS==='1')await require('./check-material-catalogs.cjs').exerciseCatalogs({api,resolve,workspace,general,out,base64});
 console.log('PASS actual original cross-engine material metadata: both native uploads, explicit source stores, ordered hashes/versions, wrong/missing/deleted scope denial, course revision and none/inherit intent');
};
