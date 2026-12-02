import {captureBrowser,planBrowserImport,applyBrowserImport} from './backup-core.mjs';
const status=document.getElementById('status'),button=document.getElementById('download');
const allowed=['shell.localhost','tutor.localhost','classroom.localhost','localhost','127.0.0.1'];
button.addEventListener('click',async()=>{
 button.disabled=true;document.getElementById('summary').textContent='';document.getElementById('checksum').textContent='';status.textContent='Reading existing browser dataâ€¦';
 try{
  if(!allowed.includes(location.hostname))throw new Error('Use the local Camus workspace.');
  const backup=await captureBrowser();
  const blob=new Blob([backup.text],{type:'application/json'}),url=URL.createObjectURL(blob),link=document.createElement('a');
  link.href=url;link.download='camus-browser-'+location.hostname+'-'+new Date().toISOString().replaceAll(':','-')+'.json';link.click();
  setTimeout(()=>URL.revokeObjectURL(url),60000);
  document.getElementById('summary').textContent=backup.payload.inventory.records+' database records; '+backup.payload.inventory.localEntries+' local preferences; '+backup.payload.inventory.sessionEntries+' tab records.';
  status.textContent='Backup download started. Keep the file private.';
  document.getElementById('checksum').textContent='SHA-256: '+backup.sha256;
 }catch(error){status.textContent=error.message||'Backup failed. Existing data was not changed.';}
 finally{button.disabled=false;}
});
document.getElementById('origin').textContent=location.origin;

if(window.self===window.top)button.disabled=false;else status.textContent='Open this backup page directly.';

if(location.hostname==='shell.localhost'&&window.self===window.top){
 const panel=document.getElementById('copy-panel'),files=document.getElementById('backup-files'),preview=document.getElementById('copy-preview'),copy=document.getElementById('copy-data');panel.hidden=false;let plan=null;
 files.addEventListener('change',async()=>{
  plan=null;copy.disabled=true;preview.textContent='Checking native browser data without writing…';
  try{
   const selected=[...files.files];if(selected.length>3||selected.some(f=>f.size>64*1024*1024))throw new Error('Choose at most three backups, each below 64 MiB.');
   const backups=await Promise.all(selected.map(async file=>JSON.parse(await file.text())));plan=await planBrowserImport(backups);
   const s=plan.summary;preview.textContent=s.sourceOrigins+' source origins; '+s.newLocalPreferences+' new local preferences; '+s.newTabPreferences+' new tab preferences; '+s.newDatabases+' new databases; '+s.newDatabaseRecords+' database records. Existing matching data will be retained.';copy.disabled=false;
  }catch(error){preview.textContent=error.message||'Preview failed. No data copied.';}
 });
 copy.addEventListener('click',async()=>{
  copy.disabled=true;files.disabled=true;
  try{const receipt=await applyBrowserImport(plan);preview.textContent='Copy complete. Unchanged native data passed readback. Original origins and private backups remain intact.';panel.dataset.verified=String(receipt.exactReadback);}
  catch(error){preview.textContent=(error.message||'Copy failed.')+' Original backups and origins remain intact. Stop and review before retrying.';}
  finally{files.disabled=false;}
 });
}
