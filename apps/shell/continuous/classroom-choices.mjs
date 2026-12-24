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
    const keys=new Set();
    for(const area of areas()){
      try{
        for(const k of Object.keys(area))if(k.startsWith(prefix+"camus.send."))keys.add(k.slice(prefix.length));
      }catch{}
    }
    const rows=[...keys].map(get).filter(Boolean);
    return rows.sort((a,b)=>b.time-a.time)[0];
  }
  function save(key,attempt,serialized){
    const value=attempt+"/"+Date.now();
    // If shared storage is unavailable, use the existing tab-only fallback.
    try{
      const shared=read(localStorage,key);
      if(!shared || shared.attempt===attempt)localStorage.setItem(prefix+key,value);
    }catch{return false;}
    try{
      sessionStorage.setItem(prefix+key,value);
      if(serialized.length<=65536)sessionStorage.setItem(prefix+attempt,serialized);
    }catch{}
    return true;
  }
  function done(key,attempt){
    for(const area of areas()){
      try{
        if(read(area,key)?.attempt===attempt)area.removeItem(prefix+key);
        area.removeItem(prefix+attempt);
      }catch{}
    }
    notifyDelivery();
  }
  async function draft({key,attempt}){
    if(get(key)?.attempt!==attempt)return null;
    let text;
    try{text=sessionStorage.getItem(prefix+attempt);}catch{return null;}
    if(!text || await requestKey(scope,workspace,url,text)!==key)return null;
    const body=JSON.parse(text);
    // Never reconstruct native course bindings or slide selections as plain text.
    if(body.existingCourse || body.courseRefs?.length || body.elementRefs?.length || body.stageId || body.skill)return null;
    return body;
  }
  return {get,newest,save,done,draft,prefix};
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
  return async function send(url,init,workspace=""){
    const body=JSON.parse(init.body);
    if(!skillMessage(body.text ?? body.prompt ?? "",body))return transport(url,init);
    let scope;
    try{scope=(await context()).draftContext;}catch{
      throw Error("Couldn’t check skill access. Reconnect and try again.");
    }
    // Shared account installations have no private tab context. Keep their
    // attempts in memory only, without persisting an unscoped tab key.
    const key=await requestKey(scope,workspace,url,init.body);
    const queue=scope && !body.existingCourse ? await deliveryQueue(scope,workspace,url) : null;
    if(active.has(key))throw Error("This message is already sending.");
    active.add(key);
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
      const attempt=queue && globalThis.navigator?.locks ?
        await navigator.locks.request(key,reserve) : reserve();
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
      throw Error("Delivery unconfirmed. Retry the same message to check it.");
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
