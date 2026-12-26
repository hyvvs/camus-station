import {gatewayGet} from "../lib/gateway.mjs";
import {packageHandles} from "./skill-choices.mjs";

export function skillMessage(text, choices){
  return Boolean(choices?.camusSkillChoices?.length || packageHandles(text).length);
}

// The owner and the complete request,
// including ordered attachment ids and version pins, enter the digest only.
async function digest(...parts){
  const bytes=new TextEncoder().encode(JSON.stringify(parts));
  const result=await crypto.subtle.digest("SHA-256",bytes);
  return "camus.send."+Array.from(new Uint8Array(result),v=>v.toString(16).padStart(2,"0")).join("");
}

// Share only opaque delivery references between tabs. The short-lived
// editable copy is private to the original tab and never contains file bytes.
const uuid=/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/;
const notifyDelivery=()=>globalThis.window?.dispatchEvent(new Event("camus:delivery"));
const delayLimit=7*24*60*60*1000;
const requestKey=(scope,workspace,url,text)=>workspace ?
  digest(scope,workspace,url,text) : digest(scope,url,text); // Keep earlier General attempts.
export async function deliveryQueue(scope,workspace,url){
  if(!scope)return null;
  const prefix="camus.delivery."+await digest(scope,workspace,url)+".";
  const areas=()=>{
    const result=[];
    // The submitting tab keeps its own reference even if another tab opens
    // the delivered session and clears the shared reminder.
    try{result.push(sessionStorage);}catch{}
    try{result.push(localStorage);}catch{}
    return result;
  };
  function read(area,key){
    try{
      const value=area.getItem(prefix+key);
      if(!value)return null;
      const [attempt,time]=value.split("/");
      const age=Date.now()-Number(time);
      if(!uuid.test(attempt) || !Number.isFinite(age))return null;
      if(age<delayLimit)return {key,attempt,time:Number(time)};
      if(area.getItem(prefix+key)===value)area.removeItem(prefix+key);
      area.removeItem(prefix+attempt);
      area.removeItem(prefix+attempt+".revision");
    }catch{}
    return null;
  }
  function get(key){
    for(const area of areas()){
      const row=read(area,key);
      if(row)return row;
    }
    return null;
  }
  function newest(){
    // A newer delivery in another tab must not hide this tab's editable copy.
    for(const area of areas()){
      let latest;
      try{
        for(const k of Object.keys(area)){
          if(!k.startsWith(prefix+"camus.send."))continue;
          const row=read(area,k.slice(prefix.length));
          if(row && (!latest || latest.time<row.time))latest=row;
        }
      }catch{}
      if(latest)return latest;
    }
  }
  function save(key,attempt,serialized){
    const value=attempt+"/"+Date.now();
    // Each area has an independent quota. A full shared area must not
    // prevent recovery from a tab that can still hold its own draft.
    let stored=false;
    try{
      const shared=read(localStorage,key);
      if(!shared || shared.attempt===attempt){
        localStorage.setItem(prefix+key,value);
        stored=true;
      }
    }catch{}
    try{
      sessionStorage.setItem(prefix+key,value);
      stored=true;
      if(serialized.length<=160000)sessionStorage.setItem(prefix+attempt,serialized);
    }catch{}
    return stored;
  }
  // The native text limit is 100,000 characters, before JSON escaping and
  // references. Under quota pressure try a smaller tab-local copy. Never evict
  // another draft or spill question text into shared storage.
  async function protect(key,attempt,serialized){
    try{
      if(get(key)?.attempt!==attempt || serialized.length>700000)return false;
      if(sessionStorage.getItem(prefix+attempt)===serialized)return true;
      const stream=new Blob([serialized]).stream().pipeThrough(new CompressionStream("gzip"));
      const bytes=new Uint8Array(await new Response(stream).arrayBuffer());
      let data="";
      for(let i=0;i<bytes.length;i+=8192)data+=String.fromCharCode(...bytes.subarray(i,i+8192));
      if(get(key)?.attempt!==attempt)return false;
      sessionStorage.setItem(prefix+attempt,"gzip:"+btoa(data));
      return true;
    }catch{return false;}
  }
  function done(key,attempt){
    for(const area of areas()){
      try{
        if(read(area,key)?.attempt===attempt)area.removeItem(prefix+key);
        area.removeItem(prefix+attempt);
        area.removeItem(prefix+attempt+".revision");
      }catch{}
    }
    notifyDelivery();
  }
  async function draft({key,attempt}){
    if(get(key)?.attempt!==attempt)return null;
    let text;
    try{text=sessionStorage.getItem(prefix+attempt);}catch{return null;}
    if(text?.startsWith("gzip:")){
      try{
        const data=Uint8Array.from(atob(text.slice(5)),x=>x.charCodeAt(0));
        const reader=new Blob([data]).stream().pipeThrough(new DecompressionStream("gzip")).getReader();
        const decoder=new TextDecoder("utf-8",{fatal:true});
        text="";
        while(true){
          const {value,done}=await reader.read();
          if(done)break;
          text+=decoder.decode(value,{stream:true});
          if(text.length>700000){await reader.cancel();return null;}
        }
        text+=decoder.decode();
      }catch{return null;}
    }
    if(!text || await requestKey(scope,workspace,url,text)!==key || get(key)?.attempt!==attempt)return null;
    const body=JSON.parse(text);
    if(body.existingCourse || body.skill || (body.stageId && url!==courseDestination(body.stageId)))return null;
    return body;
  }
  function revision({attempt}){
    try{return sessionStorage.getItem(prefix+attempt+".revision");}catch{return null;}
  }
  async function pin(key,attempt,body,transport){
    // Supplemental metadata only. An unavailable manifest or exhausted
    // storage must never block normal submission or evict another draft.
    try{
      const ids=stageIds(body);
      if(!ids.length || revision({attempt}))return;
      const {stamp}=await revisions(ids,transport,AbortSignal.timeout(2500));
      if(get(key)?.attempt===attempt && !revision({attempt}))sessionStorage.setItem(prefix+attempt+".revision",stamp);
    }catch{}
  }
  return {get,newest,save,protect,done,draft,prefix,pin,revision};
}

export async function recoverMaterials(ids=[],transport=fetch,skipMissing=false){
  const files=[];
  for(const id of ids){
    if(typeof id!=="string" || !/^[a-zA-Z0-9_-]+$/.test(id))throw Error("Check this attachment in your library.");
    const response=await transport("/api/materials/"+id,{cache:"no-store"});
    if(response.status===404 || response.status===410){
      if(skipMissing)continue;
      throw Object.assign(Error("An attachment expired or was removed."),{code:"missing-file"});
    }
    if(!response.ok)throw Error("Couldn’t check your files. Try again.");
    const {material}=await response.json();
    if(material?.materialId!==id || !material.originalName)throw Error("Check this attachment in your library.");
    files.push({materialId:id,name:material.originalName,bytes:material.bytes,mimeType:material.mime});
  }
  return files;
}

// A course opens idle before the first POST. Keep the *message* attempt
// with its original course, including the interval before the session exists.
export const refreshDeliveries=notifyDelivery;
export const courseDestination=id=>"/api/agent/sessions?course="+encodeURIComponent(id);
const locked=(key,action)=>globalThis.navigator?.locks ? navigator.locks.request(key,action) : action();

export async function beginCourseMessage(input,workspace,context=()=>gatewayGet("/skill-library/draft-context"),transport=fetch){
  if(!input.stageId || !skillMessage(input.text,input))return;
  const scope=(await context()).draftContext;
  if(!scope)return;
  const url=courseDestination(input.stageId);
  const serialized=JSON.stringify({
    stageId:input.stageId,text:input.text,camusSkillChoices:input.camusSkillChoices,
    materialIds:(input.materials??[]).map(file=>file.materialId),
    courseRefs:input.courseRefs??[],elementRefs:input.elementRefs??[]
  });
  const queue=await deliveryQueue(scope,workspace,url);
  const key=await requestKey(scope,workspace,url,serialized);
  const recovery=await locked(key,async()=>{
    const attempt=queue.get(key)?.attempt ?? crypto.randomUUID();
    if(!queue.save(key,attempt,serialized))return;
    const saved=await queue.protect(key,attempt,serialized);
    return {key,queue,attempt,scope,workspace,saved};
  });
  if(recovery?.saved)await queue.pin(key,recovery.attempt,input,transport);
  return recovery;
}

const stale=()=>{throw Object.assign(Error("A reference changed. Review the course or select the slide again."),{code:"reference"});};
const pendingSave=()=>{throw Object.assign(Error("Course save incomplete. Try again."),{code:"pending"});};
const validRev=v=>Number.isSafeInteger(v) && v>=0;

function stageIds(draft){
  const courses=draft.courseRefs??[], elements=draft.elementRefs??[];
  if(!Array.isArray(courses) || !Array.isArray(elements) || courses.length>5 || elements.length>10)stale();
  const ids=new Set([...(draft.stageId?[draft.stageId]:[]),...[...courses,...elements].map(r=>r?.stageId)]);
  for(const id of ids)if(typeof id!=="string" || !/^[a-zA-Z0-9_-]+$/.test(id))stale();
  return [...ids].sort();
}

async function courseRead(path,transport,signal){
  const response=await transport("/api/stages/"+path,{cache:"no-store",redirect:"error",signal});
  if([403,404,410].includes(response.status))stale();
  if(!response.ok)throw Error();
  return response.json();
}

// A native revision changes even for a rename followed by an undo. Never
// compare timestamps from two devices, or persist the document in the queue.
async function revisions(ids,transport,signal){
  const rows=await Promise.all(ids.map(async id=>{
    const row=await courseRead(id+"/manifest",transport,signal);
    if(!validRev(row?.rev) || !Array.isArray(row.scenes))pendingSave();
    const seen=new Set();
    const scenes=row.scenes.map(s=>{
      if(!s?.id || typeof s.id!=="string" || seen.has(s.id) || !validRev(s.rev) || !Number.isFinite(s.order))pendingSave();
      seen.add(s.id);
      return [s.id,s.order,s.rev];
    });
    return [id,row.rev,scenes];
  }));
  return {rows,stamp:await digest(rows)};
}

export async function recoverReferences(draft,snapshot,transport=fetch,pin){
  const courses=draft.courseRefs??[], elements=draft.elementRefs??[];
  const documents=new Map(), mentions=[];
  const idsToRead=stageIds(draft);
  if(!idsToRead.length)return {courses,elements,mentions};
  const before=await revisions(idsToRead,transport);
  if(pin && pin!==before.stamp)stale();
  await Promise.all(before.rows.map(async ([id,,scenes])=>{
    const doc=await courseRead(id,transport);
    if(doc?.stage?.id!==id)stale();
    // An empty newly created course has an empty, unfinished outline.
    // Once generation has begun, don't bind a partially saved deck.
    if(!Array.isArray(doc.scenes) || doc.scenes.length!==scenes.length ||
        (doc.outline?.generationComplete===false && (doc.outline.outlines?.length || scenes.length)))pendingSave();
    const order=new Map(scenes.map(([key,index])=>[key,index]));
    for(const scene of doc.scenes){
      if(!scene?.id || !order.has(scene.id) || order.get(scene.id)!==scene.order || !scene.content)pendingSave();
      order.delete(scene.id);
    }
    documents.set(id,doc);
  }));
  if((await revisions(idsToRead,transport)).stamp!==before.stamp)pendingSave();
  for(const ref of courses){
    const doc=documents.get(ref.stageId);
    const label="@"+ref.title;
    if(ref.kind!=="course" || !ref.title || doc.stage.name!==ref.title ||
        (draft.text??draft.prompt).split(label).length!==2 ||
        mentions.some(m=>m.id===ref.stageId || m.label.includes(label) || label.includes(m.label)))stale();
    mentions.push({label,kind:"course",id:ref.stageId,name:ref.title});
  }
  if(draft.stageId && !courses.some(r=>r.stageId===draft.stageId))stale();
  const ids=new Set();
  for(const ref of elements){
    const scene=documents.get(ref.stageId).scenes?.find(s=>s.id===ref.sceneId);
    const matches=scene?.content?.canvas?.elements?.filter(e=>e.id===ref.elementId);
    // Interactive selectors cannot be authenticated from a saved slide.
    if(ref.kind!=="slide-element" || matches?.length!==1 || scene.content.type!=="slide" ||
        matches[0].type!==ref.elementType || snapshot(matches[0])!==(ref.snapshotText??""))stale();
    const key=JSON.stringify([ref.stageId,ref.sceneId,ref.elementId]);
    if(ids.has(key))stale();
    ids.add(key);
  }
  return {courses,elements,mentions};
}

export function classroomSender({
  transport=(...args)=>fetch(...args),
  context=()=>gatewayGet("/skill-library/draft-context"),
  changed=()=>window.dispatchEvent(new Event("camus:skills-changed")),
}={}){
  const active=new Set(), pending=new Map(), idle=new Map();
  function read(key){
    try{return sessionStorage.getItem(key) || pending.get(key);}catch{return pending.get(key);}
  }
  function remember(key,value){
    pending.set(key,value);
    try{sessionStorage.setItem(key,value);}catch{}
  }
  function forget(key){
    pending.delete(key);
    try{sessionStorage.removeItem(key);}catch{}
  }
  return async function send(url,init,workspace="",course){
    const body=JSON.parse(init.body);
    if(!skillMessage(body.text ?? body.prompt ?? "",body))return transport(url,init);
    let scope;
    try{scope=(await context()).draftContext;}catch{
      throw Error("Couldn’t check skill access. Reconnect and try again.");
    }
    // Shared account installations have no private tab context. Keep their
    // attempts in memory only, without persisting an unscoped tab key.
    if(course && (course.scope!==scope || course.workspace!==workspace ||
        course.queue.get(course.key)?.attempt!==course.attempt)){
      throw Error("This draft changed. Reopen its course before sending.");
    }
    const key=course?.key ?? await requestKey(scope,workspace,url,init.body);
    const queue=course?.queue ?? (scope && !body.existingCourse ? await deliveryQueue(scope,workspace,url) : null);
    if(active.has(key))throw Error("This message is already sending.");
    active.add(key);
    let saved=course?.saved??false;
    try{
      // Serialize just the choice of attempt, never the network operation.
      const reserve=()=>{
        const previous=scope ? read(key) : pending.get(key);
        const id=queue?.get(key)?.attempt || (uuid.test(previous) ? previous : crypto.randomUUID());
        if(queue?.save(key,id,init.body)){
          forget(key);
          pending.set(key,id);
        }
        else if(scope)remember(key,id);
        else pending.set(key,id);
        return id;
      };
      const attempt=course?.attempt ?? (queue ? await locked(key,reserve) : reserve());
      if(queue && !course){
        saved=await queue.protect(key,attempt,init.body);
        if(saved)await queue.pin(key,attempt,body,transport);
      }
      if(course && queue.get(key)?.attempt!==attempt)throw Error();
      const response=await transport(url,{...init,body:JSON.stringify({...body,camusAttempt:attempt})});
      if(!response.ok){
        if(response.status===409 || response.status===403)changed();
        if([400,403,404,409,410,422].includes(response.status)){
          const reason=await response.clone().json().catch(()=>({}));
          if(reason?.errorCode!=="CAMUS_UNCONFIRMED"){
            queue?.done(key,attempt);
            pending.delete(key);
          }
        }
        return response;
      }
      const result=await response.clone().json();
      if(response.status!==202 || !result?.id || (url==="/api/agent/sessions" && !result.stageId))throw Error();
      queue?.done(key,attempt);
      const session=workspace?await digest(scope,workspace,result.id):await digest(scope,result.id);
      if(body.existingCourse){
        // A course-bound first message is two requests. Reuse the idle
        // session until its message, including any materials, is confirmed.
        if(scope)remember(session,key);else idle.set(session,key);
      }else{
        forget(key);
        const creation=scope?read(session):idle.get(session);
        if(/^camus\.send\.[0-9a-f]{64}$/.test(creation)){
          forget(creation);
          forget(session);
          idle.delete(session);
        }
      }
      return response;
    }catch{
      throw Error(saved?"Delivery unconfirmed. Retry the same message to check it." :
        "Delivery unconfirmed. Keep this tab open. Copy your draft before leaving.");
    }finally{active.delete(key);if(queue)notifyDelivery();}
  };
}

export const sendClassroomSkill=classroomSender();

// Keep the native slash replacement, caret and surrounding draft intact.
export function insertCommandTopic(inserted,option) {
  if(!option.camusPackage || !option.camusTopic)return inserted;
  const before=inserted.draft.slice(0,inserted.caret);
  const after=inserted.draft.slice(inserted.caret);
  const prefix=before+(/\s$/.test(before)?"":" ")+option.camusTopic;
  return {draft:prefix+after,caret:prefix.length};
}

// One instance per native composer. The command carries only IDs and digests.
// The server matches them against its own tokenizer and owner catalog.
export function classroomChoices() {
  const picks = new Map();
  const names = text => new Set(text.split(/\s+/).filter(t => t.startsWith("/")).map(t => t.slice(1)));
  function prune(text) {
    const present = names(text);
    for (const handle of picks.keys()) if (!present.has(handle)) picks.delete(handle);
  }
  function remember(option) {
    if (option.camusVersion) {
      picks.set(option.name, {id:option.id, versionRef:option.camusVersion});
    } else picks.delete(option.name);
  }
  function forMessage(text) {
    const present = names(text);
    const chosen = Array.from(picks, ([name, pick]) => present.has(name) ? pick : null).filter(Boolean);
    return chosen.length ? {camusSkillChoices:chosen} : {};
  }
  return {prune, remember, forMessage};
}
