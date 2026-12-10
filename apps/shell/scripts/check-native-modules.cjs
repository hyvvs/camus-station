const {waitForNativeState} = require('./native-state-wait.cjs');
// Original optional native APIs on the isolated expanded image only.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),{spawnSync}=require('node:child_process');
module.exports.exerciseNativeModules=async({page,out,dock,at})=>{
 const api=async(route,method='GET',body,scope='')=>{const result=await page.evaluate(async({route,method,body,scope})=>{
  const url='/native/tutor/api'+route+'?dt_workspace='+encodeURIComponent(scope);const r=await fetch(url,{method,headers:body?{'Content-Type':'application/json'}:{},body:body?JSON.stringify(body):undefined});const type=r.headers.get('content-type')||'';return {status:r.status,value:type.includes('application/json')?await r.json():await r.text()};
 },{route,method,body,scope});if(result.status>=500||result.status===401)fs.writeFileSync(path.join(out,'native-module-response.private.json'),JSON.stringify(result));return result;};
 const recoveryStatuses={};let recoveryPhase='before-restart';
 const observeRecovery=response=>{const pathname=new URL(response.url()).pathname;const category=pathname==='/gateway/workspace/open'?'workspace-open':pathname==='/gateway/auth/csrf'?'csrf':pathname==='/native/tutor/api/auth/status'?'native-proof':pathname.startsWith('/native/tutor/api/settings')?'native-settings':null;if(category){const key=recoveryPhase+':'+category+':'+response.status();recoveryStatuses[key]=(recoveryStatuses[key]||0)+1;fs.writeFileSync(path.join(out,'native-restart-recovery-statuses.json'),JSON.stringify(recoveryStatuses,null,2));}};
 page.on('response',observeRecovery);
 const expected=['core','memory','notebook','server','solve','visualize'];if(process.env.CALENDAR_MODULE_CHECKS==='1')expected.push('calendar');if(process.env.KNOWLEDGE_MODULE_CHECKS==='1')expected.push('parsing','knowledge','questions','mastery','books','reading');if(process.env.SERVICE_MODULE_CHECKS==='1')expected.push('audio-overview','co-writer','partners','providers','research','video-lesson');if(process.env.LITEPARSE_MODULE_CHECKS==='1')expected.push('parser-liteparse');if(process.env.NATIVE_WEB_MODULE_CHECKS==='1')expected.push('web');if(process.env.NATIVE_FINAL_ENGINES_CHECKS==='1')expected.push('parser-docling','parser-markitdown','parser-pymupdf4llm','renderer-manim');expected.sort();
 const states=await api('/modules');assert.equal(states.status,200);assert.equal(states.value.modules.length,25);assert.deepEqual(states.value.modules.filter(v=>v.installed).map(v=>v.id).sort(),expected);assert.ok(states.value.modules.filter(v=>v.installed).every(v=>v.ready&&!v.source));
 if(process.env.SERVICE_MODULE_CHECKS==='1'){const schema=await api('/partners/channels/schema');assert.equal(schema.status,200);assert.deepEqual(schema.value.channels.telegram.secret_fields,['token']);assert.ok(schema.value.channels.slack.json_schema.properties);}
 const overview=await api('/memory/overview');assert.equal(overview.status,200);assert.equal(overview.value.docs.length,11);
 const memory=await api('/memory/doc/L2/chat');assert.equal(memory.status,200);
 const saved=await api('/memory/doc/L2/chat','PUT',{content:memory.value.content+'\nSynthetic native memory persistence check.\n'});assert.equal(saved.status,200);assert.equal(saved.value.saved,true);
 assert.ok((await api('/memory/doc/L2/chat')).value.content.includes('Synthetic native memory persistence check.'));
 const created=await api('/notebooks','POST',{name:'Native integration notebook',description:'Synthetic fixture only'});assert.equal(created.status,200);const id=created.value.notebook.id;assert.ok(id);
 const record=await api('/notebooks/actions/add-record','POST',{notebook_ids:[id],record_type:'chat',title:'Saved native learning output',summary:'Synthetic note',user_query:'A learning question',output:'A native saved answer',metadata:{integrationFixture:true,preserveUnknown:'native-owned'}});assert.equal(record.status,200);
 const detail=await api('/notebooks/'+encodeURIComponent(id));assert.equal(detail.status,200);assert.equal(detail.value.records.length,1);assert.equal(detail.value.records[0].output,'A native saved answer');assert.equal(detail.value.records[0].metadata.preserveUnknown,'native-owned');
 const renamed=await api('/notebooks/'+encodeURIComponent(id),'PUT',{name:'Renamed native notebook'});assert.equal(renamed.status,200);
 const exported=await api('/notebooks/'+encodeURIComponent(id)+'/export');assert.equal(exported.status,200);assert.ok(exported.value.includes('Saved native learning output'));assert.ok(exported.value.includes('A native saved answer'));
 const workspace=await api('/settings/workspace/registrations','POST',{name:'Native module isolation'});assert.equal(workspace.status,200);const scope=workspace.value.workspace.workspace_id;assert.ok(scope);
 assert.equal((await api('/notebooks/'+encodeURIComponent(id),'GET',undefined,scope)).status,404,'Native workspace scope must deny the General notebook');
 const visualizers=await api('/visualizers/list');assert.equal(visualizers.status,200);assert.equal(visualizers.value.schema_version,'deeptutor.visualizer-catalog/v1');assert.ok(Array.isArray(visualizers.value.visualizers));
 // Restart only services bearing this exact random fixture's two labels.
 // Original native files and gateway encrypted metadata must remain readable.
 const project=path.basename(out);assert.match(project,/^merge-kit-combined-[a-f0-9]{10}$/);
 const docker=(...args)=>{const r=spawnSync('docker',args,{encoding:'utf8',timeout:45000,windowsHide:true});assert.equal(r.status,0,'Disposable native restart command failed');return r.stdout.trim();};
 recoveryPhase='restarting';
 for(const service of ['tutor','gateway']){
  const container=docker('ps','-q','--filter','label=com.docker.compose.project='+project,'--filter','label=com.docker.compose.service='+service);assert.match(container,/^[a-f0-9]{12,64}$/);const labels=JSON.parse(docker('inspect','--format','{{json .Config.Labels}}',container));assert.equal(labels['com.docker.compose.project'],project);assert.equal(labels['com.docker.compose.service'],service);docker('restart','--time','5',container);
 }
 await waitForNativeState(page,async id=>{try{
  const a=await fetch('/native/tutor/api/notebooks/'+encodeURIComponent(id)+'?dt_workspace='),b=await fetch('/gateway/study-context');
  window.__nativeRestartStatuses??={};const key=a.status+'/'+b.status;window.__nativeRestartStatuses[key]=(window.__nativeRestartStatuses[key]||0)+1;
  if(!a.ok||!b.ok)return false;const notebook=await a.json();return notebook.records?.[0]?.output==='A native saved answer';
 }catch{return false;}},id,{timeout:45000});
 // Raw test fetches do not install the native read-recovery callback. Exercise
 // an ordinary native navigation so session renewal is tested through the
 // same original API client the user operates, rather than provisioning here.
 recoveryPhase='settings-after-restart';
 const settingsRead=page.waitForResponse(r=>new URL(r.url()).pathname.startsWith('/native/tutor/api/settings')&&r.request().method()==='GET'&&r.status()===200);
 await dock('Settings').click();await at('/settings/general','tutor');await page.getByRole('combobox',{name:'Model output language',exact:true}).waitFor();await settingsRead;await dock('Chat').click();await page.waitForURL(u=>/^\/chat(?:\/|$)/.test(u.pathname));
 const persisted=await api('/notebooks/'+encodeURIComponent(id));assert.equal(persisted.status,200,'Original notebook must survive restart');assert.equal(persisted.value.records[0].output,'A native saved answer');assert.ok((await api('/memory/doc/L2/chat')).value.content.includes('Synthetic native memory persistence check.'));
 await dock('Classroom').click();await at('/classroom','classroom');await dock('Chat').click();
 assert.equal((await api('/notebooks/'+encodeURIComponent(id))).value.name,'Renamed native notebook');assert.ok((await api('/memory/doc/L2/chat')).value.content.includes('Synthetic native memory persistence check.'));
 assert.equal((await api('/memory/doc/L2/chat','PUT',{content:memory.value.content})).status,200);assert.equal((await api('/notebooks/'+encodeURIComponent(id),'DELETE')).status,200);assert.equal((await api('/notebooks/'+encodeURIComponent(id))).status,404);
 if(process.env.SERVICE_MODULE_CHECKS==='1'){const schema=await api('/partners/channels/schema');assert.equal(schema.status,200);assert.ok(schema.value.channels.telegram&&schema.value.channels.slack);fs.writeFileSync(path.join(out,'native-service-acceptance.json'),JSON.stringify({originalChannelSchemasBeforeAfterRestart:true,telegramOriginalSecretField:true,slackOriginalSchema:true,originalNativeModulesReady:expected.length,configuredExternalServiceCalls:0,limit:'SDK/native catalogue and schema only; real provider/channel delivery, media generation and full capabilities remain required.'},null,2),{flag:'wx'});}
 if(process.env.LITEPARSE_MODULE_CHECKS==='1'){
  const container=docker('ps','-q','--filter','label=com.docker.compose.project='+project,'--filter','label=com.docker.compose.service=tutor');
  const actual=docker('exec',container,'python','-B','/tests/check_native_liteparse.py');
  const receipt=JSON.parse(actual);assert.equal(receipt.actualRasterAndScannedPdfOcr,true);assert.equal(receipt.nativeLinkAndEmbeddedImage,true);
  fs.writeFileSync(path.join(out,'native-liteparse-after-restart.json'),JSON.stringify({...receipt,originalAdapterAfterNativeAndGatewayRestart:true,commonTransportCatalogInstalledAndReady:true,scope:'Original native adapter direct execution inside isolated running API; no fabricated parser HTTP endpoint, full original formats/CLI/configured workflows remain.'},null,2),{flag:'wx'});
 }
 if(process.env.NATIVE_FINAL_ENGINES_CHECKS==='1'){
  const container=docker('ps','-q','--filter','label=com.docker.compose.project='+project,'--filter','label=com.docker.compose.service=tutor');
  for(const mode of ['parsers','video']){
   const actual=spawnSync('docker',['exec',container,'python','-B','/tests/check_native_final_engines.py',mode],{encoding:'utf8',timeout:180000,windowsHide:true});
   assert.equal(actual.status,0,'Original remaining engine '+mode+' operation failed after restart: '+actual.stderr.slice(-1200));
   const receipt=JSON.parse(actual.stdout);fs.writeFileSync(path.join(out,'native-final-'+mode+'-after-restart.json'),JSON.stringify({...receipt,afterNativeAndGatewayRestart:true,commonTransportCatalogInstalledAndReady:true},null,2),{flag:'wx'});
  }
 }
 if(process.env.NATIVE_MANIM_WORKER_CHECKS==='1'){
  const container=docker('ps','-q','--filter','label=com.docker.compose.project='+project,'--filter','label=com.docker.compose.service=tutor');
  const actual=spawnSync('docker',['exec',container,'python','-B','/tests/check_manim_worker.py','--inside','http://manim-worker:8086','--adapter'],{encoding:'utf8',timeout:180000,windowsHide:true});
  assert.equal(actual.status,0,'Original contained Manim pipeline failed after restart: '+actual.stderr.slice(-1200));
  const receipt=JSON.parse(actual.stdout);fs.writeFileSync(path.join(out,'native-contained-manim-after-restart.json'),JSON.stringify({...receipt,afterNativeAndGatewayRestart:true},null,2),{flag:'wx'});
 }
 const restartStatuses=await page.evaluate(()=>window.__nativeRestartStatuses);fs.writeFileSync(path.join(out,'native-module-acceptance.json'),JSON.stringify({originalCatalogSize:25,installedAndReady:expected.length,originalMemoryReadWriteRestore:true,originalNotebookCreateRecordRenameExportDelete:true,nativeRecordMetadataPreserved:true,wrongScopeNotebookDenied:true,originalVisualizerCatalog:true,crossEnginePersistence:true,nativeAndGatewayRestartReadback:true,restartReadinessStatusCounts:restartStatuses,solverCatalogReady:true,limit:'Eventual native feature readback after restart; transient edge/read recovery, full solve/visualization generation, resource subsets, remaining optional modules, running-job/crash recovery and complete parity remain.'},null,2),{flag:'wx'});
 page.off('response',observeRecovery);
 console.log('PASS native module runtime: '+expected.length+'/25 original modules ready, Memory read/write/restore, Notebook record/rename/export/delete and wrong-scope denial, visualizer catalog and cross-engine persistence');
};
