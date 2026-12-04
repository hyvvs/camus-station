// Read-only, local-download preservation. No cookies, network requests or writes.
export const FORMAT='camus-browser-preservation-1';
const viewNames=['Int8Array','Uint8Array','Uint8ClampedArray','Int16Array','Uint16Array','Int32Array','Uint32Array','Float32Array','Float64Array','BigInt64Array','BigUint64Array','DataView'];
const base64=bytes=>{let text='';for(let i=0;i<bytes.length;i+=32768)text+=String.fromCharCode(...bytes.subarray(i,i+32768));return btoa(text);};
const unbase64=value=>Uint8Array.from(atob(value),c=>c.charCodeAt(0));

// A graph preserves cycles, aliases, structured-clone binary values and exact
// IndexedDB key types. Unsupported browser objects fail instead of disappearing.
export async function encodeGraph(value){
 const nodes=[],seen=new Map();
 async function visit(v){
  if(v===undefined)return {scalar:'undefined'};
  if(typeof v==='bigint')return {scalar:'bigint',value:String(v)};
  if(typeof v==='number'&&(!Number.isFinite(v)||Object.is(v,-0)))return {scalar:'number',value:Object.is(v,-0)?'-0':String(v)};
  if(v===null||typeof v==='string'||typeof v==='number'||typeof v==='boolean')return v;
  if(typeof v!=='object')throw new Error('Unsupported browser value: '+typeof v);
  if(seen.has(v))return {ref:seen.get(v)};
  const id=nodes.length,node={};nodes.push(node);seen.set(v,id);
  if(v instanceof Blob){
   Object.assign(node,{kind:typeof File!=='undefined'&&v instanceof File?'file':'blob',type:v.type,data:base64(new Uint8Array(await v.arrayBuffer()))});
   if(node.kind==='file')Object.assign(node,{name:v.name,lastModified:v.lastModified,relativePath:v.webkitRelativePath||''});
  }else if(v instanceof ArrayBuffer)Object.assign(node,{kind:'buffer',data:base64(new Uint8Array(v))});
  else if(ArrayBuffer.isView(v)){
   if(!viewNames.includes(v.constructor.name))throw new Error('Unsupported binary view');
   Object.assign(node,{kind:'view',name:v.constructor.name,buffer:await visit(v.buffer),offset:v.byteOffset,length:v instanceof DataView?v.byteLength:v.length});
  }else if(v instanceof Date)Object.assign(node,{kind:'date',value:Number.isNaN(v.getTime())?null:v.toISOString()});
  else if(v instanceof RegExp)Object.assign(node,{kind:'regexp',source:v.source,flags:v.flags,lastIndex:v.lastIndex});
  else if(v instanceof Map){node.kind='map';node.entries=[];for(const [k,item]of v)node.entries.push([await visit(k),await visit(item)]);}
  else if(v instanceof Set){node.kind='set';node.entries=[];for(const item of v)node.entries.push(await visit(item));}
  else if(Array.isArray(v)||Object.getPrototypeOf(v)===Object.prototype||Object.getPrototypeOf(v)===null){
   if(Object.getOwnPropertySymbols(v).length)throw new Error('Unsupported symbol-keyed browser value');
   Object.assign(node,{kind:Array.isArray(v)?'array':'object',nullPrototype:Object.getPrototypeOf(v)===null,entries:[]});
   if(Array.isArray(v))node.length=v.length;
   for(const key of Object.keys(v))node.entries.push([key,await visit(v[key])]);
  }else throw new Error('Unsupported browser object: '+Object.prototype.toString.call(v));
  return {ref:id};
 }
 return {root:await visit(value),nodes};
}

// Used for offline verification/tests. This never opens or changes a database.
export function decodeGraph(graph){
 const values=new Array(graph.nodes.length);
 const read=v=>v&&typeof v==='object'?(Object.hasOwn(v,'ref')?values[v.ref]:v.scalar==='undefined'?undefined:v.scalar==='bigint'?BigInt(v.value):v.scalar==='number'?v.value==='-0'?-0:Number(v.value):(()=>{throw new Error('Invalid graph scalar');})()):v;
 for(const [i,n]of graph.nodes.entries()){
  if(n.kind==='blob'||n.kind==='file'){
   const bytes=unbase64(n.data);values[i]=n.kind==='file'?new File([bytes],n.name,{type:n.type,lastModified:n.lastModified}):new Blob([bytes],{type:n.type});
   if(n.kind==='file'&&n.relativePath)Object.defineProperty(values[i],'webkitRelativePath',{value:n.relativePath});
  }else if(n.kind==='buffer')values[i]=unbase64(n.data).buffer;
  else if(n.kind==='array')values[i]=new Array(n.length);
  else if(n.kind==='object')values[i]=n.nullPrototype?Object.create(null):{};
  else if(n.kind==='map')values[i]=new Map();
  else if(n.kind==='set')values[i]=new Set();
  else if(n.kind==='date')values[i]=new Date(n.value===null?NaN:n.value);
  else if(n.kind==='regexp'){values[i]=new RegExp(n.source,n.flags);values[i].lastIndex=n.lastIndex;}
  else if(n.kind!=='view')throw new Error('Unknown graph object');
 }
 for(const [i,n]of graph.nodes.entries())if(n.kind==='view'){
  if(!viewNames.includes(n.name))throw new Error('Unknown binary view');
  values[i]=new globalThis[n.name](read(n.buffer),n.offset,n.length);
 }
 for(const [i,n]of graph.nodes.entries()){
  if(n.kind==='object'||n.kind==='array')for(const [key,value]of n.entries)Object.defineProperty(values[i],key,{value:read(value),enumerable:true,writable:true,configurable:true});
  if(n.kind==='map')for(const [key,value]of n.entries)values[i].set(read(key),read(value));
  if(n.kind==='set')for(const item of n.entries)values[i].add(read(item));
 }
 return read(graph.root);
}

const requestResult=request=>new Promise((resolve,reject)=>{request.onsuccess=()=>resolve(request.result);request.onerror=()=>reject(request.error||new Error('Browser storage read failed'));});
const storageRows=storage=>Array.from({length:storage.length},(_,i)=>storage.key(i)).sort().map(key=>[key,storage.getItem(key)]);
export async function readDatabase(factory,name){
 const request=factory.open(name);let upgrade=false;
 request.onupgradeneeded=()=>{upgrade=true;request.transaction.abort();};
 const db=await requestResult(request).catch(error=>{throw new Error(upgrade?'Database changed during backup; retry.':String(error));});
 try{
  const names=[...db.objectStoreNames];
  if(!names.length)return {name:db.name,version:db.version,stores:[]};
  const transaction=db.transaction(names,'readonly');
  const completed=new Promise((resolve,reject)=>{transaction.oncomplete=resolve;transaction.onabort=()=>reject(transaction.error||new Error('Browser read transaction aborted'));transaction.onerror=()=>{};});
  const pending=names.map(async name=>{
   const store=transaction.objectStore(name);
   const indexes=[...store.indexNames].map(name=>{const index=store.index(name);return {name,keyPath:index.keyPath,unique:index.unique,multiEntry:index.multiEntry};});
   const [keys,values]=await Promise.all([requestResult(store.getAllKeys()),requestResult(store.getAll())]);
   if(keys.length!==values.length)throw new Error('Browser rows changed during backup');
   return {name,keyPath:store.keyPath,autoIncrement:store.autoIncrement,indexes,entries:keys.map((key,i)=>({key,value:values[i]}))};
  });
  const [stores]=await Promise.all([Promise.all(pending),completed]);
  return {name:db.name,version:db.version,stores};
 }finally{db.close();}
}

export async function captureBrowser({factory=indexedDB,local=localStorage,session=sessionStorage,origin=location.origin}={}){
 if(typeof factory.databases!=='function')throw new Error('This browser cannot safely list existing databases. No backup was created.');
 const beforeLocal=storageRows(local),beforeSession=storageRows(session);
 const known=(await factory.databases()).filter(db=>typeof db.name==='string').sort((a,b)=>a.name.localeCompare(b.name));
 const databases=[];for(const db of known)databases.push(await readDatabase(factory,db.name));
 if(JSON.stringify(beforeLocal)!==JSON.stringify(storageRows(local))||JSON.stringify(beforeSession)!==JSON.stringify(storageRows(session)))throw new Error('Browser preferences changed during backup. Retry when editing has stopped.');
 const inventory={localEntries:beforeLocal.length,sessionEntries:beforeSession.length,databases:databases.length,stores:databases.reduce((n,db)=>n+db.stores.length,0),records:databases.reduce((n,db)=>n+db.stores.reduce((m,s)=>m+s.entries.length,0),0)};
 const payload={format:FORMAT,origin,capturedAt:new Date().toISOString(),readOnly:true,inventory,data:await encodeGraph({local:beforeLocal,session:beforeSession,databases}),limits:['Each database is one read-only transaction; different databases are not one atomic transaction.','IndexedDB does not expose the next auto-increment counter without a write.','HTTP-only cookies and in-memory UI drafts are not read or exported.']};
 const text=JSON.stringify(payload);const bytes=new TextEncoder().encode(text);const digest=[...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(n=>n.toString(16).padStart(2,'0')).join('');
 return {payload,text,bytes:bytes.length,sha256:digest};
}


// Native values and schemas are copied unchanged. Home plans are NOT mapped
// into native task cards. Existing differing target data always blocks copying.
const identical=async(a,b)=>JSON.stringify(await encodeGraph(a))===JSON.stringify(await encodeGraph(b));
function validateRows(rows){
 if(!Array.isArray(rows)||rows.some(r=>!Array.isArray(r)||r.length!==2||typeof r[0]!=='string'||typeof r[1]!=='string')||new Set(rows.map(r=>r[0])).size!==rows.length)throw new Error('Invalid raw browser preferences.');
}
function validateDatabase(db){
 if(!db||typeof db.name!=='string'||!Number.isSafeInteger(db.version)||db.version<1||!Array.isArray(db.stores)||new Set(db.stores.map(s=>s.name)).size!==db.stores.length)throw new Error('Invalid native database schema.');
 for(const store of db.stores){
  if(typeof store.name!=='string'||typeof store.autoIncrement!=='boolean'||!(store.keyPath===null||typeof store.keyPath==='string'||Array.isArray(store.keyPath)&&store.keyPath.every(k=>typeof k==='string'))||!Array.isArray(store.indexes)||!Array.isArray(store.entries))throw new Error('Invalid native store schema.');
  if(new Set(store.indexes.map(i=>i.name)).size!==store.indexes.length)throw new Error('Duplicate native index.');
  for(const index of store.indexes)if(typeof index.name!=='string'||typeof index.unique!=='boolean'||typeof index.multiEntry!=='boolean'||!(typeof index.keyPath==='string'||Array.isArray(index.keyPath)&&index.keyPath.every(k=>typeof k==='string')))throw new Error('Invalid native index schema.');
  for(const row of store.entries)if(!row||!Object.hasOwn(row,'key')||!Object.hasOwn(row,'value'))throw new Error('Invalid native database row.');
 }
}
export async function planBrowserImport(backups,{factory=indexedDB,local=localStorage,session=sessionStorage,origin=location.origin}={}){
 const target=new URL(origin);if(target.hostname!=='shell.localhost'||target.protocol!=='http:')throw new Error('Copy only into the local shared workspace.');
 if(typeof factory.databases!=='function')throw new Error('This browser cannot safely list existing databases.');
 if(!Array.isArray(backups)||!backups.length)throw new Error('Choose the original browser backup files.');
 const merged={local:new Map(),session:new Map(),databases:new Map()},origins=new Set();
 for(const backup of backups){
  if(backup.format!==FORMAT||backup.readOnly!==true)throw new Error('Unsupported browser backup.');
  const source=new URL(backup.origin);
  if(!['shell.localhost','tutor.localhost','classroom.localhost'].includes(source.hostname)||source.protocol!==target.protocol||source.port!==target.port||source.origin!==backup.origin||origins.has(source.origin))throw new Error('Backup origin does not match this local workspace.');
  origins.add(source.origin);const data=decodeGraph(backup.data);validateRows(data.local);validateRows(data.session);
  if(!Array.isArray(data.databases)||new Set(data.databases.map(d=>d.name)).size!==data.databases.length)throw new Error('Invalid browser database list.');
  for(const group of ['local','session'])for(const [key,value]of data[group]){
   if(merged[group].has(key)&&merged[group].get(key)!==value)throw new Error('Backups contain conflicting '+group+' preferences. No data copied.');
   merged[group].set(key,value);
  }
  for(const db of data.databases){validateDatabase(db);if(merged.databases.has(db.name)&&!await identical(merged.databases.get(db.name),db))throw new Error('Backups contain conflicting native databases. No data copied.');merged.databases.set(db.name,db);}
 }
 const preferences={local:[],session:[]};let matchingPreferences=0;
 for(const [group,storage]of [['local',local],['session',session]])for(const [key,value]of merged[group]){
  const current=storage.getItem(key);if(current!==null&&current!==value)throw new Error('The shared workspace has conflicting '+group+' preferences. No data copied.');
  if(current===null)preferences[group].push([key,value]);else matchingPreferences++;
 }
 const existing=new Set((await factory.databases()).map(d=>d.name));const databases=[];let matchingDatabases=0;
 for(const db of merged.databases.values()){
  if(existing.has(db.name)){if(!await identical(await readDatabase(factory,db.name),db))throw new Error('The shared workspace has a conflicting native database. No data copied.');matchingDatabases++;}
  else databases.push(db);
 }
 return {backups,preferences,databases,summary:{sourceOrigins:origins.size,newLocalPreferences:preferences.local.length,newTabPreferences:preferences.session.length,newDatabases:databases.length,newDatabaseRecords:databases.reduce((n,db)=>n+db.stores.reduce((m,s)=>m+s.entries.length,0),0),matchingPreferences,matchingDatabases},fingerprint:JSON.stringify(await encodeGraph({preferences,databases}))};
}
async function createDatabase(factory,source){
 const request=factory.open(source.name,source.version);let created=false;
 request.onupgradeneeded=event=>{
  if(event.oldVersion!==0){request.transaction.abort();return;}
  const db=request.result;
  for(const store of source.stores){const target=db.createObjectStore(store.name,{keyPath:store.keyPath,autoIncrement:store.autoIncrement});for(const index of store.indexes)target.createIndex(index.name,index.keyPath,{unique:index.unique,multiEntry:index.multiEntry});}
  created=true;
 };
 const db=await requestResult(request);
 try{
  if(!created)throw new Error('A native database appeared during copying. Stop and review; no existing rows were changed.');
  if(!source.stores.length)return;
  const transaction=db.transaction(source.stores.map(s=>s.name),'readwrite');
  const complete=new Promise((resolve,reject)=>{transaction.oncomplete=resolve;transaction.onabort=()=>reject(transaction.error||new Error('Native database copy aborted.'));transaction.onerror=()=>{};});
  try{for(const store of source.stores){const target=transaction.objectStore(store.name);for(const row of store.entries)store.keyPath===null?target.put(row.value,row.key):target.put(row.value);}}catch(error){transaction.abort();await complete.catch(()=>{});throw error;}
  await complete;
 }finally{db.close();}
}
export async function applyBrowserImport(plan,environment={}){
 const factory=environment.factory||indexedDB,local=environment.local||localStorage,session=environment.session||sessionStorage;
 const fresh=await planBrowserImport(plan.backups,environment);
 if(fresh.fingerprint!==plan.fingerprint)throw new Error('Browser data changed after the preview. Review again before copying.');
 for(const db of fresh.databases)await createDatabase(factory,db);
 for(const [group,storage]of [['local',local],['session',session]])for(const [key,value]of fresh.preferences[group]){
  const now=storage.getItem(key);if(now!==null&&now!==value)throw new Error('Browser preferences changed while copying. Stop and review.');storage.setItem(key,value);
 }
 const verified=await planBrowserImport(plan.backups,environment);
 if(verified.databases.length||verified.preferences.local.length||verified.preferences.session.length)throw new Error('Native browser copy did not pass readback.');
 return {...fresh.summary,exactReadback:true,originalOriginsUnchanged:true,limits:['No native formats or Home plans are converted.','The original next auto-increment counter is not exposed by IndexedDB.','In-memory drafts and other tabs are not moved.','A partial failure leaves the original backups and origins intact; review before retrying.']};
}
