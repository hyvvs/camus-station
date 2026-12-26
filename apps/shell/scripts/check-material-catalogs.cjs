// Actual original Reading/Book/Knowledge catalog metadata; no generation request.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
module.exports.exerciseCatalogs=async({api,resolve,workspace,general,out,base64})=>{
 const pointer=(kind,id,scope=general)=>({reference:{engine:'tutor',kind,id},workspace:scope});
 const bookId='bk_00000000000000000000000000000001';
 const initial=await api('/native/tutor/api/books?dt_workspace=');assert.equal(initial.status,200);const book=initial.value.books.find(v=>v.id===bookId);assert.ok(book);assert.equal(book.status,'draft');
 const read=await api('/native/tutor/api/reading/materials?dt_workspace=','POST',{pdf:base64});assert.equal(read.status,200);assert.ok(read.value.material_id);
 const name='synthetic_material_catalog';
 const kb=await api('/native/tutor/api/knowledge-bases?dt_workspace=','POST',{form:{name,rag_provider:'llamaindex'}});assert.equal(kb.status,200);
 const catalog=await api('/native/tutor/api/knowledge-bases?dt_workspace=');assert.equal(catalog.status,200);const registered=catalog.value.find(v=>v.name===name);assert.ok(registered?.id);
 const refs=[pointer('reading-material',read.value.material_id),pointer('book',bookId),pointer('knowledge-base',registered.id)];
 const resolved=await resolve(refs);assert.equal(resolved.status,200);assert.deepEqual(resolved.value.references.map(v=>v.reference),refs.map(v=>v.reference));
 assert.deepEqual(resolved.value.references.map(v=>v.version.kind),['native-revision','native-revision','native-metadata']);assert.equal(resolved.value.references[0].metadata.units,1);assert.equal(resolved.value.references[1].metadata.state,'draft');
 const after=await api('/native/tutor/api/books?dt_workspace=');assert.deepEqual(after.value,initial.value);
 const registration=await api('/native/tutor/api/settings/workspace/registrations','POST',{name:'Catalog scope'});assert.equal(registration.status,200);const other=workspace('tutor',registration.value.workspace.workspace_id);
 for(const source of refs)assert.equal((await resolve([{...source,workspace:other}])).status,404);
 assert.equal((await api('/native/tutor/api/reading/materials/'+encodeURIComponent(refs[0].reference.id)+'?dt_workspace=','DELETE')).status,200);
 assert.equal((await api('/native/tutor/api/books/'+bookId+'?dt_workspace=','DELETE')).status,200);
 assert.equal((await api('/native/tutor/api/knowledge-bases/'+encodeURIComponent(name)+'?dt_workspace=','DELETE')).status,200);
 for(const source of refs)assert.equal((await resolve([source])).status,404);
 fs.writeFileSync(path.join(out,'native-material-catalogs.json'),JSON.stringify({actualPdfParsed:true,originalBookStorageFixture:true,originalKnowledgeCreation:true,threeNativeCatalogsAndGrants:true,wrongScopeAndDeletionDenied:true,bookCatalogDidNotOpenResumeOrGenerate:true,modelTurnsForTheseOperations:0,limit:'Metadata/revision registration only; full Book creation/compilation, Knowledge retrieval, common selection/index/reuse and complete journeys remain.'},null,2),{flag:'wx'});
 console.log('PASS actual Reading/Book/Knowledge material metadata: parsed PDF, original grant-filtered catalogs, explicit scope, deletion and no Book generation');
};
