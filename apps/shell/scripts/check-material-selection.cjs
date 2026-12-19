// Real native references saved into the existing encrypted context CAS record.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
module.exports.exerciseSelection=async({page,api,call,context,refs,out})=>{
 await page.waitForFunction(id=>fetch('/gateway/study-context').then(r=>r.json()).then(v=>v.selection?.reference.id===id),context.reference.id);
 const current=await api('/gateway/study-context');assert.equal(current.status,200);
 const selected=await call('/study-context/materials/select',{revision:current.value.revision,context,selection:{mode:'selected',references:refs}});assert.equal(selected.status,200);
 let saved=await api('/gateway/study-context/materials');assert.equal(saved.status,200);assert.deepEqual(saved.value,selected.value);assert.equal(saved.value.materials.status,'verified');assert.equal(saved.value.materials.appliesToCurrentContext,true);
 assert.deepEqual(saved.value.materials.selection.references,refs);
 const stale=await call('/study-context/materials/select',{revision:current.value.revision,context,selection:{mode:'none',references:[]}});assert.equal(stale.status,409);assert.deepEqual((await api('/gateway/study-context/materials')).value,saved.value);
 const refresh=async()=>{const read=page.waitForResponse(r=>new URL(r.url()).pathname==='/gateway/study-context'&&r.request().method()==='GET');await page.evaluate(()=>window.dispatchEvent(new Event('focus')));assert.equal((await read).status(),200);};
 await refresh();
 return {afterDelete:async()=>{
  const unavailable=await api('/gateway/study-context/materials');assert.equal(unavailable.status,200);assert.equal(unavailable.value.materials.status,'unavailable');assert.equal(unavailable.value.materials.appliesToCurrentContext,false);assert.deepEqual(unavailable.value.materials.selection.references,refs);
  for(const mode of ['none','inherit']){const result=await call('/study-context/materials/select',{revision:saved.value.revision,context,selection:{mode,references:[]}});assert.equal(result.status,200);saved=result;assert.equal(result.value.materials.resolution.policy,mode==='none'?'none':'native');assert.deepEqual(result.value.materials.resolution.references,[]);}
  await refresh();
  fs.writeFileSync(path.join(out,'material-selection-acceptance.json'),JSON.stringify({singleContextRevision:true,originalMixedSourceSelectionSavedAndReadBack:true,staleWriterDenied:stale.status,deletedSourcesRetainIntentAsUnavailable:true,explicitNoneAndInherit:true,mainContextRefreshedWithoutDocumentReload:true,modelTurnsForTheseOperations:0,limit:'Stored working selection only; material picker/index UI, captured native input/derivative/citation reuse, Classroom project/context selection and full journeys remain.'},null,2),{flag:'wx'});
  console.log('PASS actual durable material selection: mixed original references, shared context revision/readback, stale conflict, deleted-source retention and explicit none/inherit');
 }};
};
