import {draftChoice} from "./skill-discovery.mjs";

// Drafts live only in their tab. The browser may keep a review bookmark.
// Never persist a launcher, grant, decision,
// import ticket, generated answer or the contents of a comparison.
const lifetime=24*60*60*1000;
const token=value=>typeof value==="string" && /^[a-f0-9]{64}$/u.test(value);
const string=(value,n)=>typeof value==="string" && value.length<=n;
function boundedMap(map,keys){
  if(!map || typeof map!=="object" || Array.isArray(map))return null;
  const entries=Object.entries(map);
  if(entries.length>20 || entries.some(([key,v])=>!string(key,128) || !string(v,320) ||
    (keys && !keys.includes(key))))return null;
  return Object.fromEntries(entries);
}

function form(data){
  if(!data || !string(data.record,64) || !data.record || !string(data.id,256) || !data.id ||
      !string(data.path,300) || !string(data.versionRef,160) || !data.versionRef ||
      !string(data.topic,1500) || !string(data.command,128))return null;
  const {engine,path,id,layer,versionRef,record,time,topic,command,expanded}=data;
  if(engine==="tutor" ? !/^\/chat(?:\/[a-zA-Z0-9_-]+)?$/u.test(path) :
      engine!=="classroom" || path!=="/workspace")return null;
  if(layer!=="package" && layer!==(engine==="tutor"?"account":"user"))return null;
  const fields=boundedMap(data.fields,["mode","with","count","level","format"]);
  const values=boundedMap(data.values);
  return fields && values ? {engine,path,id,layer,versionRef,record,time,topic,command,
    expanded:expanded===true,fields,values} : null;
}

function storage(scope,kind){
  if(kind==="creation" || kind==="import" || kind==="pack" || kind==="switch")return [window.sessionStorage,"camus.skills."+kind+".v1."+scope];
  return kind==="forms" ? [window.sessionStorage,"camus.skills.tab.v1."+scope] :
    [window.localStorage,"camus.skills.review.v1."+scope];
}

function read(scope,kind){
  if(!token(scope))return [];
  const [store,key]=storage(scope,kind);
  const raw=store.getItem(key);
  if(!raw)return [];
  const list=JSON.parse(raw);
  if(!Array.isArray(list) || list.length>20)throw Error();
  const now=Date.now();
  const live=list.filter(item=>Number.isSafeInteger(item?.time) && item.time<=now && now-item.time<lifetime);
  if(live.length!==list.length)write(scope,kind,live);
  return live;
}
function write(scope,kind,rows){
  if(!token(scope) || rows.length>20)throw Error();
  const [store,key]=storage(scope,kind);
  if(rows.length)store.setItem(key,JSON.stringify(rows));
  else store.removeItem(key);
}

// One editor per General tab. Store only the editable text and intended
// destinations. A confirmation, capability or original source never travels.
function creation(value){
  if(!value || !string(value.handle,61) || !string(value.description,2048) ||
    !string(value.instructions,65536) || !Array.isArray(value.destinations) ||
    !value.destinations.every(id=>id==="tutor" || id==="classroom"))return null;
  const {handle,description,instructions}=value;
  return {handle,description,instructions,
    destinations:["tutor","classroom"].filter(id=>value.destinations.includes(id))};
}
export function keepCreation(scope,values,installing=false){
  if(!values)return write(scope,"creation",[]);
  const fields=creation(values);
  if(!fields)throw Error();
  const filled=fields.handle || fields.description || fields.instructions || fields.destinations.length;
  write(scope,"creation",filled?[{...fields,installing,time:Date.now()}]:[]);
}
export function savedCreation(scope){
  const [item]=read(scope,"creation");
  const values=creation(item);
  return values ? {values,installing:item.installing===true} : null;
}

// A recoverable selection identifies a precise installation and its state.
// Keep names, instructions, package data and session reviews out of storage.
export function packageKey({installationId,origin,revision,scopeRevision}){
  return [installationId,origin.versionRef,revision,scopeRevision].join("/");
}
const packagePattern=/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}\/sha256:[a-f0-9]{64}\/\d{1,16}\/\d{1,16}$/u;
function validSelection(keys){
  return Array.isArray(keys) && keys.length<=8 && new Set(keys).size===keys.length &&
    keys.every(key=>typeof key==="string" && packagePattern.test(key));
}
export function keepPack(scope,keys){
  if(!validSelection(keys))throw Error();
  write(scope,"pack",keys.length?[{keys,time:Date.now()}]:[]);
}
export function savedPack(scope){
  const [entry]=read(scope,"pack");
  if(!entry)return [];
  if(!validSelection(entry.keys))throw Error();
  return entry.keys;
}

// A locator for an unexpired server preview. Never cache archive bytes,
// credentials, URLs, paths, license choices or the installation ticket.
export function keepImport(scope,bundle,selected){
  if(!bundle)return write(scope,"import",[]);
  if(!token(bundle.archiveRef) || !token(bundle.previewRef))throw Error();
  const choice=bundle.entries?.[bundle.paths.indexOf(selected)];
  write(scope,"import",[{archiveRef:bundle.archiveRef,previewRef:bundle.previewRef,
    choice:token(choice)?choice:null,time:Date.now()}]);
}
export function savedImport(scope){
  const [row]=read(scope,"import");
  if(!row || !token(row.archiveRef) || !token(row.previewRef))return null;
  return {archiveRef:row.archiveRef,previewRef:row.previewRef,choice:token(row.choice)?row.choice:null};
}
export function previousSelection(saved,ticket){
  if(!saved?.choice || saved.archiveRef!==ticket.archiveRef)return null;
  return ticket.paths[ticket.entries?.indexOf(saved.choice)] || null;
}

export function drafts(scope,path){
  return read(scope,"forms").map(form).filter(item=>item && item.path===path);
}
export function keepDraft(scope,path,offer,record,patch){
  const {engine,id,layer,versionRef}=offer;
  const item=form({engine,path,id,layer,versionRef,record,time:Date.now(),
    command:patch.command ?? offer.command ?? "",topic:patch.topic ?? "",
    fields:patch.fields ?? {},values:patch.values ?? {},expanded:patch.expanded});
  if(offer.reply || !item)throw Error();
  const rest=read(scope,"forms").filter(entry=>entry.record!==record);
  write(scope,"forms",[item,...rest]);
}
export function forgetDraft(scope,record){
  write(scope,"forms",read(scope,"forms").filter(item=>item.record!==record));
}

export function resolveDraft(saved,scope,catalog,actions){
  if(!token(scope) || scope!==catalog.draftContext || catalog.scope?.id!=="" ||
     catalog.scope?.engine!=="tutor" || catalog.scope?.kind!=="workspace")return null;
  const {engine,id,layer,versionRef,command}=saved;
  const matches=[];
  for(const row of catalog.skills){
    const target=draftChoice(row,engine,command,actions);
    if(target && target.id===id && target.layer===layer && target.versionRef===versionRef)
      matches.push({...target,name:row.name,handle:row.handle,command});
  }
  return matches.length===1 ? matches[0] : null;
}

// A lost response must never replay a switch. Store only opaque references
// in the submitting tab, then report what a fresh inventory actually shows.
const sending=new Set();
export function beginSwitch(scope,row,target){
  const key=row.package?.historyKey;
  if(!token(scope) || !token(key) || !row.package.versions.some(v=>v.versionRef===target))return;
  try{
    const id=crypto.randomUUID();
    const others=read(scope,"switch").filter(item=>item.key!==key);
    write(scope,"switch",[{id,key,target,time:Date.now()},...others]);
    sending.add(id);
    return {scope,id};
  }catch{return;}
}
export function finishSwitch(marker,confirmed){
  if(!marker)return;
  sending.delete(marker.id);
  if(!confirmed)return;
  try{
    const {scope,id}=marker;
    write(scope,"switch",read(scope,"switch").filter(item=>item.id!==id));
  }catch{}
}

export function switchResults(scope,rows){
  const results=[];
  try{
    const items=read(scope,"switch");
    const keep=items.filter(item=>{
      if(sending.has(item.id))return true;
      if(!token(item.key) || !string(item.target,80))return false;
      const row=rows.find(r=>r.package?.historyKey===item.key);
      if(!row)return true;
      results.push({name:row.name,version:row.versionRef,matched:row.versionRef===item.target});
      return false;
    });
    if(keep.length!==items.length)write(scope,"switch",keep);
  }catch{}
  return results;
}

// A review is a bookmark in the list of staged versions. A new activation,
// revision or installation invalidates it even if the package bytes match.
function same(item,row){
  return item.installationId===row.package.installationId;
}
export function savedReview(scope,row){
  try{
    const item=read(scope,"reviews").find(entry=>same(entry,row));
    if(!item || item.revision!==row.package.revision || item.scopeRevision!==row.package.scopeRevision ||
       item.versionRef!==row.versionRef)return null;
    const available=ref=>row.package.versions.some(v=>v.versionRef===ref);
    if(!available(item.target) || (item.against!=="" && (!available(item.against) || item.against===item.target)))return null;
    return {target:item.target,against:item.against};
  }catch{return null;}
}
export function keepReview(scope,row,target,against="",previous=null){
  if(!scope)return;
  const {installationId,revision,scopeRevision}=row.package;
  const entries=read(scope,"reviews");
  const existing=entries.find(item=>same(item,row));
  // Closing an earlier review must not forget a different comparison
  // opened since then in a second window.
  if(!target && existing && (!previous || previous.target!==existing.target ||
      previous.against!==existing.against || revision!==existing.revision ||
      scopeRevision!==existing.scopeRevision || row.versionRef!==existing.versionRef))return;
  const rest=entries.filter(item=>!same(item,row));
  if(target)rest.unshift({installationId,revision,scopeRevision,versionRef:row.versionRef,target,against,time:Date.now()});
  write(scope,"reviews",rest);
}
