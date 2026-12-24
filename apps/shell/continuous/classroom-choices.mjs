import {gatewayGet} from "../lib/gateway.mjs";
import {packageHandles} from "./skill-choices.mjs";

export function skillMessage(text, choices){
  return Boolean(choices?.camusSkillChoices?.length || packageHandles(text).length);
}

// Keep only opaque attempt ids in this tab. The owner and the complete request,
// including ordered attachment ids and version pins, enter the digest only.
async function digest(...parts){
  const bytes=new TextEncoder().encode(JSON.stringify(parts));
  const result=await crypto.subtle.digest("SHA-256",bytes);
  return "camus.send."+Array.from(new Uint8Array(result),v=>v.toString(16).padStart(2,"0")).join("");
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
  return async function send(url,init){
    const body=JSON.parse(init.body);
    if(!skillMessage(body.text ?? body.prompt ?? "",body))return transport(url,init);
    let scope;
    try{scope=(await context()).draftContext;}catch{
      throw Error("Couldn’t check skill access. Reconnect and try again.");
    }
    // Shared account installations have no private tab context. Keep their
    // attempts in memory only, without persisting an unscoped tab key.
    const key=await digest(scope,url,init.body);
    if(active.has(key))throw Error("This message is already sending.");
    active.add(key);
    try{
      const attempt=(scope ? read(key) : pending.get(key)) || crypto.randomUUID();
      if(scope)remember(key,attempt);else pending.set(key,attempt);
      const response=await transport(url,{...init,body:JSON.stringify({...body,camusAttempt:attempt})});
      if(!response.ok){
        if(response.status===409 || response.status===403)changed();
        return response;
      }
      const result=await response.clone().json();
      if(response.status!==202 || !result?.id)throw Error();
      const session=await digest(scope,result.id);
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
    }finally{active.delete(key);}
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
