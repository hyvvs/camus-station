// Own fresh Chromium contexts/synthetic data only; never attaches to user tabs.
const assert=require('node:assert/strict'),http=require('node:http'),fs=require('node:fs/promises'),path=require('node:path'),crypto=require('node:crypto');
const {createRequire}=require('node:module');
const root=path.resolve(__dirname,'../..');
const {chromium}=createRequire(path.join(root,'upstream/deeptutor/web/package.json'))('playwright');
const directory=path.join(root,'deploy/browser-backup');
const files=new Set(['browser-backup.html','browser-backup.mjs','backup-core.mjs','browser-backup.css']);
const csp="default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'";
async function main(){
 const requests=[],out=path.join(root,'.phase0-artifacts','browser-preservation-'+crypto.randomBytes(5).toString('hex'));await fs.mkdir(out);
 const server=http.createServer(async(req,res)=>{
  const name=path.posix.basename(new URL(req.url,'http://localhost').pathname);requests.push(req.url);
  if(!files.has(name)){res.writeHead(404);res.end();return;}
  res.writeHead(200,{'Content-Type':name.endsWith('.mjs')?'text/javascript':name.endsWith('.css')?'text/css':'text/html','Content-Security-Policy':csp,'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});res.end(await fs.readFile(path.join(directory,name)));
 });
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
 const origin='http://127.0.0.1:'+server.address().port;
 const browser=await chromium.launch({channel:'chrome',headless:true});
 try{
  const context=await browser.newContext({viewport:{width:1440,height:900},acceptDownloads:true});const page=await context.newPage();
  const errors=[];page.on('pageerror',error=>errors.push(error.name));
  await page.goto(origin+'/desktop/maintenance/browser-backup.html');
  const seeded=await page.evaluate(async()=>{
   localStorage.setItem('merge-kit.home-plan.v1:synthetic-owner',JSON.stringify(Array.from({length:150},(_,i)=>({id:i%2?'duplicate':String(i),text:'An exact learning task '+i,unknown:{future:true},createdAt:i,completedAt:null}))));
   localStorage.setItem('invalid-native-setting','{corrupt-but-preserve');localStorage.setItem('future-native-setting','{"version":999,"unknown":true}');sessionStorage.setItem('tab-draft','Retain this tab draft exactly.');
   const open=(name,version,upgrade)=>new Promise((resolve,reject)=>{const request=indexedDB.open(name,version);request.onupgradeneeded=()=>upgrade(request.result);request.onsuccess=()=>resolve(request.result);request.onerror=()=>reject(request.error);});
   const db=await open('maic-device-cache',1,db=>{const images=db.createObjectStore('imageFiles',{keyPath:'id'});images.createIndex('by-stage','stageId');db.createObjectStore('snapshots',{autoIncrement:true});});
   await new Promise((resolve,reject)=>{const tx=db.transaction(['imageFiles','snapshots'],'readwrite');tx.objectStore('imageFiles').put({id:'synthetic-image',stageId:'synthetic-stage',blob:new Blob([new Uint8Array([0,2,128,255])],{type:'image/png'}),file:new File(['file bytes'],'study.txt',{lastModified:12345}),date:new Date(11111),view:new Uint16Array([2,4,8]),unknown:{field:99}});const store=tx.objectStore('snapshots');store.put({value:'kept'},1);store.put({value:'deleted'},100);store.delete(100);tx.oncomplete=resolve;tx.onerror=()=>reject(tx.error);});db.close();
   const legacy=await open('MAIC-Database',40,db=>db.createObjectStore('stages',{keyPath:'id'}));
   await new Promise((resolve,reject)=>{const tx=legacy.transaction('stages','readwrite');tx.objectStore('stages').put({id:'synthetic-stage',course:{title:'Exact source'},futureValue:12n});tx.oncomplete=resolve;tx.onerror=()=>reject(tx.error);});legacy.close();
   return {local:[...Array(localStorage.length)].map((_,i)=>{const k=localStorage.key(i);return [k,localStorage.getItem(k)];}).sort(),session:sessionStorage.getItem('tab-draft'),databases:(await indexedDB.databases()).map(x=>({name:x.name,version:x.version})).sort((a,b)=>a.name.localeCompare(b.name))};
  });
  const download=page.waitForEvent('download');await page.getByRole('button',{name:'Download browser backup'}).click();const saved=await download;await saved.saveAs(path.join(out,'synthetic-browser-backup.json'));
  await page.getByRole('status').filter({hasText:'Backup download started'}).waitFor();
  const text=await fs.readFile(path.join(out,'synthetic-browser-backup.json'),'utf8'),payload=JSON.parse(text);
  assert.equal(payload.readOnly,true);assert.equal(payload.inventory.databases,2);assert.equal(payload.inventory.records,3);assert.equal(payload.inventory.localEntries,3);assert.equal(payload.inventory.sessionEntries,1);
  const checked=await page.evaluate(async({payload,seeded})=>{
   const {decodeGraph}=await import('/desktop/maintenance/backup-core.mjs');const data=decodeGraph(payload.data);
   const cache=data.databases.find(db=>db.name==='maic-device-cache');const image=cache.stores.find(s=>s.name==='imageFiles');const row=image.entries[0].value;
   if(JSON.stringify(data.local)!==JSON.stringify(seeded.local)||data.session[0][1]!==seeded.session)throw new Error('Raw preferences changed');
   if(row.file.name!=='study.txt'||row.file.lastModified!==12345||row.date.getTime()!==11111||row.view[2]!==8||row.unknown.field!==99)throw new Error('Structured values changed');
   if(String(new Uint8Array(await row.blob.arrayBuffer()))!=='0,2,128,255')throw new Error('Media bytes changed');
   if(cache.version!==1||image.indexes[0].name!=='by-stage'||image.keyPath!=='id')throw new Error('Original schema changed');
   if(data.databases.find(db=>db.name==='MAIC-Database').stores[0].entries[0].value.futureValue!==12n)throw new Error('Future native field changed');
   const current=(await indexedDB.databases()).map(x=>({name:x.name,version:x.version})).sort((a,b)=>a.name.localeCompare(b.name));
   if(JSON.stringify(current)!==JSON.stringify(seeded.databases))throw new Error('Original database was created/upgraded');
   if(JSON.stringify([...Array(localStorage.length)].map((_,i)=>{const k=localStorage.key(i);return [k,localStorage.getItem(k)];}).sort())!==JSON.stringify(seeded.local))throw new Error('Storage was written');
   // Only this disposable fixture is written to prove the backup did not
   // advance or reset the original auto-increment sequence.
   const next=await new Promise((resolve,reject)=>{const request=indexedDB.open('maic-device-cache');request.onsuccess=()=>{const db=request.result,tx=db.transaction('snapshots','readwrite');const added=tx.objectStore('snapshots').add({test:'after-read'});added.onsuccess=()=>resolve(added.result);tx.oncomplete=()=>db.close();tx.onerror=()=>reject(tx.error);};});
   return {nextAutoKey:next,originalSchemasPreserved:true,rawPreferencesPreserved:true,binaryAndStructuredValuesPreserved:true};
  },{payload,seeded});assert.equal(checked.nextAutoKey,101);
  const digest=crypto.createHash('sha256').update(text).digest('hex');assert.ok((await page.locator('#checksum').innerText()).includes(digest));
  await page.evaluate(async()=>{try{await fetch('/must-not-send');throw new Error('Network allowed');}catch(error){if(error.message==='Network allowed')throw error;}});assert.ok(!requests.includes('/must-not-send'));
  assert.deepEqual(errors,[]);await page.screenshot({path:path.join(out,'maintenance-1440x900.png')});
  await page.setViewportSize({width:390,height:844});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
  // Copy through the actual maintenance UI into a separate fresh shared origin.
  const target=await context.newPage();await target.goto('http://shell.localhost:'+server.address().port+'/desktop/maintenance/browser-backup.html');
  const sourceBackup={...payload,origin:'http://tutor.localhost:'+server.address().port};const copyFile=path.join(out,'synthetic-copy-source.json');await fs.writeFile(copyFile,JSON.stringify(sourceBackup));
  await target.getByLabel('Original browser backup files').setInputFiles(copyFile);
  await target.getByRole('button',{name:'Copy reviewed browser data'}).click();await target.locator('#copy-panel[data-verified="true"]').waitFor();
  const copied=await target.evaluate(async source=>{
   const {captureBrowser,decodeGraph,encodeGraph,planBrowserImport,applyBrowserImport}=await import('/desktop/maintenance/backup-core.mjs');
   const actual=decodeGraph((await captureBrowser()).payload.data),original=decodeGraph(source.data);
   if(JSON.stringify(await encodeGraph(actual))!==JSON.stringify(await encodeGraph(original)))throw new Error('Unchanged native browser data did not match');
   const repeated=await planBrowserImport([source]);if(repeated.databases.length||repeated.preferences.local.length||repeated.preferences.session.length)throw new Error('Copy is not idempotent');
   await applyBrowserImport(repeated);
   const empty=await encodeGraph({local:[['concurrent-preference','source']],session:[],databases:[]});const next=await planBrowserImport([{...source,data:empty}]);
   localStorage.setItem('concurrent-preference','later edit');let refused=false;try{await applyBrowserImport(next);}catch{refused=true;}if(!refused||localStorage.getItem('concurrent-preference')!=='later edit')throw new Error('Concurrent target edit was overwritten');
   return {nativeCopyExactReadback:true,copyIdempotent:true,concurrentTargetEditRefused:true};
  },sourceBackup);
  await target.setViewportSize({width:390,height:844});assert.equal(await target.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
  await target.close();
  const receipt={...checked,...copied,actualDownload:true,downloadSha256:digest,backupBytes:Buffer.byteLength(text),databaseRecords:3,all150RawPlanRowsPreserved:true,sourceDatabasesNotUpgradedOrCreated:true,noOriginalDataWritten:true,networkDenied:true,wideAndNarrowLayout:true,scope:'Fresh synthetic Chromium context only; no owner browser or native-store import'};
  await fs.writeFile(path.join(out,'receipt.json'),JSON.stringify(receipt,null,2));console.log(JSON.stringify({out,receipt}));await context.close();
 }finally{await browser.close();await new Promise(resolve=>server.close(resolve));}
}
main().catch(error=>{console.error(error.stack);process.exitCode=1;});
