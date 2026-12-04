// Actual native inventories/CRUD on an isolated synthetic owner; no model call.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
module.exports.exerciseSkillLibrary=async({page,out})=>{
 try{
 const name='my-camus-library-synthetic',expectedWorkbench=process.env.SKILL_LIBRARY_WORKBENCH_CHECKS==='1';
 const read=async(route,method='GET',body)=>page.evaluate(async({route,method,body})=>{
  const headers=body?{'Content-Type':'application/json'}:{};
  if(route.startsWith('/gateway/')&&method!=='GET')headers['X-CSRF-Token']=(await(await fetch('/gateway/auth/csrf')).json()).csrfToken;
  const r=await fetch(route,{method,headers,body:body?JSON.stringify(body):undefined});
  return {status:r.status,value:r.headers.get('content-type')?.includes('application/json')?await r.json():null};
 },{route,method,body});
 const native=(route,method='GET',body,scope='',library=false)=>read('/native/tutor/api'+route+'?dt_workspace='+encodeURIComponent(scope)+(library?'&skill_workspace='+encodeURIComponent(scope):''),method,body);
 const catalog=async(scope='')=>{const r=await read('/gateway/skill-library?dt_workspace='+encodeURIComponent(scope));assert.equal(r.status,200);return r.value;};
 const original=await native('/skills/list');assert.equal(original.status,200);assert.ok(original.value.skills.length>0);
 let current=await catalog();assert.equal(current.engines.tutor.status,'ready');
 assert.deepEqual(current.skills.filter(r=>r.origin==='tutor').map(r=>r.native.id).sort(),original.value.skills.map(r=>r.name).sort());
 if(expectedWorkbench){assert.equal(current.engines.classroom.status,'ready');assert.equal(current.complete,true);}
 else {assert.equal(current.engines.classroom.httpStatus,404);assert.equal(current.complete,false);}
 const created=await native('/skills/create','POST',{name,description:'Synthetic account inventory check',content:'Original native account instructions.',tags:[]});assert.ok([200,201].includes(created.status));
 current=await catalog();const account=current.skills.find(r=>r.native?.engine==='tutor'&&r.native.id===name);assert.ok(account);assert.equal(account.native.layer,'account');
 const changed=await native('/skills/'+name,'PUT',{description:'Updated through the original native control'});assert.equal(changed.status,200);
 current=await catalog();assert.equal(current.skills.find(r=>r.id===account.id).description,'Updated through the original native control');
 const scope=await native('/settings/workspace/registrations','POST',{name:'Synthetic skill library scope'});assert.ok([200,201].includes(scope.status));const id=scope.value.workspace.workspace_id;assert.ok(id);
 const shadow=await native('/skills/create','POST',{name,description:'Synthetic workspace override',content:'Original native workspace instructions.',tags:[]},id,true);assert.ok([200,201].includes(shadow.status));
 const scoped=await catalog(id),override=scoped.skills.find(r=>r.native?.engine==='tutor'&&r.native.id===name);assert.equal(override.native.layer,'workspace');assert.equal(override.native.workspace,id);assert.notEqual(override.id,account.id);assert.equal(override.description,'Synthetic workspace override');
 assert.equal((await catalog()).skills.find(r=>r.id===account.id).description,'Updated through the original native control');
 const foreign=await catalog('foreign-synthetic-workspace');assert.equal(foreign.complete,false);assert.equal(foreign.engines.tutor.httpStatus,404);assert.ok(!foreign.skills.some(r=>r.origin==='tutor'));
 // The existing reviewed starter handoff installs no message and sends no
 // model turn. Its canonical package and native prompt must become one item.
 const starter=await read('/gateway/skill-chats/open-native','POST',{start:true});assert.equal(starter.status,200);
 current=await catalog();const linked=current.skills.find(r=>r.id==='installed:socratic-tutor');assert.ok(linked);assert.equal(linked.review,'verified-starter-prompt');assert.equal(linked.availability.tutor,'available');assert.equal(current.skills.filter(r=>r.native?.id===linked.native.id).length,1);
 let classroomCrud=false;
 if(expectedWorkbench){
  const upload=await page.evaluate(async name=>{const form=new FormData();form.append('file',new Blob(['---\nname: '+name+'\ntitle: Synthetic classroom inventory\ndescription: First-party synthetic fixture instructions.\n---\nPreserve the original classroom runtime.\n'],{type:'text/markdown'}),'SKILL.md');const r=await fetch('/api/agent/skills',{method:'POST',body:form});return {status:r.status,value:await r.json()};},name);
  assert.equal(upload.status,201);const nativeId=upload.value.id;assert.ok(nativeId);
  current=await catalog();const item=current.skills.find(r=>r.native?.engine==='classroom'&&r.native.id===nativeId);assert.ok(item);assert.notEqual(item.id,account.id);assert.notEqual(item.id,override.id);assert.equal(item.name,'Synthetic classroom inventory');
  const originalClassroom=await read('/api/agent/skills');assert.equal(originalClassroom.status,200);assert.deepEqual(current.skills.filter(r=>r.origin==='classroom').map(r=>r.native.id).sort(),originalClassroom.value.map(r=>r.id).sort());
  assert.equal((await read('/api/agent/skills/'+encodeURIComponent(nativeId),'DELETE')).status,204);assert.ok(!(await catalog()).skills.some(r=>r.id===item.id));classroomCrud=true;
 }
 assert.equal((await native('/skills/'+name,'DELETE',undefined,id,true)).status,200);assert.equal((await native('/skills/'+name,'DELETE')).status,200);assert.ok(!(await catalog()).skills.some(r=>r.id===account.id));
 fs.writeFileSync(path.join(out,'skill-library-acceptance.json'),JSON.stringify({originalTutorInventory:true,originalTutorCreateUpdateDeleteReadback:true,originalWorkspaceShadowing:true,accountScopeRetained:true,wrongScopeDenied:true,originalClassroomInventory:expectedWorkbench,originalClassroomUploadDeleteReadback:classroomCrud,disabledClassroomExplicit:!expectedWorkbench,reviewedStarterPromptLinkedOnce:true,originalInstructionsNotCopied:true,modelTurnsSent:0,limit:'Read-only combined inventory and known prompt projection only; common UI, canonical writes/enablement, native package pins/runner permissions, cross-engine use, full starters and corpus remain S5 work.'},null,2),{flag:'wx'});
 console.log('PASS combined skill inventory: native Tutor CRUD/scope shadowing, reviewed starter linkage, '+(expectedWorkbench?'original Classroom inventory/upload/delete':'explicit disabled Classroom runtime')+'; no model turn');
 }catch(error){console.error('Skill inventory assertion: '+(String(error.stack).match(/check-skill-library\.cjs:\d+:\d+/)||[])[0]);throw error;}
};
