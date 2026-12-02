// Real original PDF/Reading storage and Knowledge catalogue in a disposable profile.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
function syntheticPdf(){
 const text='BT /F1 14 Tf 50 750 Td (Learning begins with a question.) Tj 0 -25 Td (Evidence connects ideas to understanding.) Tj ET';
 const objects=['<< /Type /Catalog /Pages 2 0 R >>','<< /Type /Pages /Kids [3 0 R] /Count 1 >>','<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>','<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>','<< /Length '+Buffer.byteLength(text)+' >>\nstream\n'+text+'\nendstream'];
 let pdf='%PDF-1.4\n',offsets=[0];for(let i=0;i<objects.length;i++){offsets.push(Buffer.byteLength(pdf));pdf+=(i+1)+' 0 obj\n'+objects[i]+'\nendobj\n';}
 const start=Buffer.byteLength(pdf);pdf+='xref\n0 6\n0000000000 65535 f \n'+offsets.slice(1).map(n=>String(n).padStart(10,'0')+' 00000 n \n').join('')+'trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n'+start+'\n%%EOF\n';return Buffer.from(pdf);
}
module.exports.syntheticPdf=syntheticPdf;
module.exports.exerciseNativeDocuments=async({page,out,dock,at})=>{
 const api=(route,method='GET',body,scope='')=>page.evaluate(async({route,method,body,scope})=>{
  const url=new URL('/native/tutor/api'+route,location.origin);url.searchParams.set('dt_workspace',scope);
  let payload;if(body?.form){payload=new FormData();for(const [k,v] of Object.entries(body.form))payload.append(k,v);}else if(body?.pdf){payload=new FormData();payload.append('file',new Blob([Uint8Array.from(atob(body.pdf),c=>c.charCodeAt(0))],{type:'application/pdf'}),'synthetic-study.pdf');}else if(body)payload=JSON.stringify(body);
  const r=await fetch(url,{method,headers:body&&!body.form&&!body.pdf?{'Content-Type':'application/json'}:{},body:payload});const type=r.headers.get('content-type')||'';
  return {status:r.status,type,disposition:r.headers.get('content-disposition'),value:type.includes('application/json')?await r.json():type.includes('application/pdf')?btoa(String.fromCharCode(...new Uint8Array(await r.arrayBuffer()))):await r.text()};
 },{route,method,body,scope});
 const checked=async(...args)=>{const r=await api(...args);if(r.status>=400)fs.writeFileSync(path.join(out,'native-document-response.private.json'),JSON.stringify({route:args[0],...r}));return r;};
 assert.equal((await checked('/books/health')).status,200);assert.equal((await checked('/books/block-types')).status,200);assert.equal((await checked('/books')).status,200);
 const providers=await checked('/knowledge-bases/rag-providers');assert.equal(providers.status,200);
 const name='synthetic_native_documents';const kb=await checked('/knowledge-bases','POST',{form:{name,rag_provider:'llamaindex'}});assert.equal(kb.status,200);assert.ok(kb.value.id);
 const catalogue=await checked('/knowledge-bases');assert.equal(catalogue.status,200);assert.ok(catalogue.value.some(v=>v.name===name));
 const pdf=syntheticPdf(),upload=await checked('/reading/materials','POST',{pdf:pdf.toString('base64')});assert.equal(upload.status,200);assert.equal(upload.value.unit_count,1);const id=upload.value.material_id;assert.ok(id);
 const unit=await checked('/reading/materials/'+id+'/units/1');assert.equal(unit.status,200);assert.ok(unit.value.text.includes('Learning begins with a question.'));
 const raw=await checked('/reading/materials/'+id+'/raw');assert.equal(raw.status,200);assert.deepEqual(Buffer.from(raw.value,'base64'),pdf);
 const position=await checked('/reading/materials/'+id+'/position','PUT',{locator:1,percentage:0.5});assert.equal(position.status,200);assert.equal(position.value.percentage,0.5);
 const annotation=await checked('/reading/materials/'+id+'/annotations','PUT',{locator:1,kind:'note',quote:'Learning begins with a question.',note:'Synthetic native annotation',rects:[[0.08,0.04,0.7,0.08]],selectors:[{type:'TextQuoteSelector',exact:'Learning begins with a question.'}]});assert.equal(annotation.status,200);const annotationId=annotation.value.annotation_id;assert.ok(annotationId);
 const bookmark=await checked('/reading/materials/'+id+'/bookmarks','POST',{locator:1,label:'Synthetic reading bookmark'});assert.equal(bookmark.status,200);assert.ok(bookmark.value.bookmark_id);
 const exported=await checked('/reading/materials/'+id+'/export?fmt=pdf');assert.equal(exported.status,200);assert.ok(exported.disposition.startsWith('attachment;'));assert.ok(Buffer.from(exported.value,'base64').toString('ascii',0,8).startsWith('%PDF-'));
 const collection=await checked('/reading/workspaces','POST',{title:'Synthetic study collection',material_ids:[id]});assert.equal(collection.status,201);const readingWorkspace=collection.value.workspace.workspace_id;assert.ok(readingWorkspace);
 const session=await checked('/reading/workspaces/'+readingWorkspace+'/sessions','POST',{title:'Synthetic grounded reading',active_material_id:id});assert.equal(session.status,201);const readingSession=session.value.session.session_id;assert.ok(readingSession);
 const currentPath=new URL(page.url()).pathname;await dock('Classroom').click();await at('/classroom','classroom');await dock('Chat').click();await at(currentPath,'tutor');assert.equal((await checked('/reading/materials/'+id+'/position')).value.percentage,0.5);
 return {afterRestart:async()=>{
  assert.equal((await checked('/reading/materials/'+id+'/position')).value.percentage,0.5);
  assert.ok((await checked('/reading/materials/'+id+'/annotations')).value.some(v=>v.annotation_id===annotationId&&v.note==='Synthetic native annotation'));
  const persisted=await checked('/reading/workspaces/'+readingWorkspace);assert.equal(persisted.status,200);assert.ok(persisted.value.sessions.some(v=>v.session_id===readingSession));
  assert.ok((await checked('/knowledge-bases')).value.some(v=>v.name===name));
  assert.equal((await checked('/reading/workspaces/'+readingWorkspace+'/sessions/'+readingSession,'DELETE')).status,200);assert.equal((await checked('/reading/workspaces/'+readingWorkspace,'DELETE')).status,200);
  assert.equal((await checked('/reading/materials/'+id,'DELETE')).status,200);assert.equal((await api('/reading/materials/'+id)).status,404);assert.equal((await checked('/knowledge-bases/'+encodeURIComponent(name),'DELETE')).status,200);
  fs.writeFileSync(path.join(out,'native-document-acceptance.json'),JSON.stringify({nativeBooksHealthBlockCatalogueAndList:true,nativeKnowledgeCreateListDelete:true,actualPdfUploadExtractionAndByteExactDownload:true,nativeReadingPositionAnnotationBookmarkAndPdfExport:true,nativeReadingCollectionAndGroundedSession:true,crossEngineReadback:true,nativeAndGatewayRestartReadback:true,fixtureCleanup:true,modelTurnsSent:0,limit:'Original storage/parsing/reading operations only. Knowledge indexing/retrieval, Book generation, learning model/tool execution, grants and full engine/journey parity remain separately required.'},null,2),{flag:'wx'});
  console.log('PASS original native documents: Knowledge CRUD, actual PDF parsing/download, Reading annotations/position/bookmark/export, collection/session and restart persistence');
 }};
};
