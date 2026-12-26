import {catalogUrl,projectCatalog} from "./home-study.mjs";
import {draftMessages} from "./personal-skill-file.mjs";
import {outputIndex} from "./skill-artifacts.mjs";

export const historyGroups={skills:"Skill chats",chats:"Chat",sessions:"Classroom runs",lessons:"Lessons",notes:"Notebooks"};
export function groupsFor(scope){
  return scope ? {chats:historyGroups.chats,notes:historyGroups.notes} : historyGroups;
}
function requireGroup(group,scope){
  if(typeof scope!=="string" || !Object.hasOwn(groupsFor(scope),group))throw Error();
}
export function runPage(group,body,scope=""){
  requireGroup(group,scope);
  if(group==="notes"){
    if(!Array.isArray(body?.notebooks))throw Error();
    // Native notebook lists are already data-workspace scoped.
    body={notebooks:body.notebooks.filter(row=>row && (row.content_workspace_id===undefined ||
      row.content_workspace_id===scope))};
  }
  if(group==="sessions"){
    if(!Array.isArray(body))throw Error();
    const statuses={queued:"Queued",running:"Running",succeeded:"Completed",failed:"Failed",cancelled:"Cancelled"};
    return body.filter(r=>r && typeof r.id==="string" && /^[a-zA-Z0-9_-]{1,256}$/u.test(r.id)).map(r=>({
      key:group+"/"+r.id,id:r.id,group,kind:"Classroom run",title:typeof r.title==="string" && r.title.trim() || "Classroom session",
      href:"/workspace?session="+encodeURIComponent(r.id),
      stageId:typeof r.stageId==="string" && /^[a-zA-Z0-9_-]{1,256}$/u.test(r.stageId)?r.stageId:null,
      updated:Number.isSafeInteger(r.updatedAt) && r.updatedAt>0 && r.updatedAt<8640000000000000?r.updatedAt:0,
      detail:r.awaitingAnswer?"Waiting for you":Object.hasOwn(statuses,r.status)?statuses[r.status]:"Open session"
    }));
  }
  if(group==="chats"){
    if(!Array.isArray(body?.sessions))throw Error();
    body={sessions:body.sessions.filter(row=>row?.content_workspace_id===scope &&
      /^[A-Za-z0-9_-]{1,256}$/.test(row.id ?? row.session_id ?? ""))};
  }
  return projectCatalog(group,body,scope);
}

export function timeline(groups){
  const linked=new Map((groups.skills || []).filter(r=>r.session).map(r=>[r.session,r]));
  const lessons=new Map((groups.lessons || []).map(r=>[r.id,r]));
  const result=new Map();
  for(const rows of Object.values(groups)){
    for(const row of rows){
      if(row.group==="chats" && linked.has(row.id))continue;
      if(row.group==="sessions" && row.stageId && lessons.has(row.stageId)){
        result.set(row.key,{...row,lesson:lessons.get(row.stageId)});
      }else if(row.group==="skills" && row.session){
        result.set(row.key,{...row,chatId:row.session});
      }else result.set(row.key,row.group==="chats"?{...row,chatId:row.id}:row);
    }
  }
  return [...result.values()].sort((a,b)=>b.updated-a.updated || a.key.localeCompare(b.key));
}

async function current(url,signal){
  const response=await fetch(url,{signal,cache:"no-store",credentials:"same-origin",redirect:"error"});
  if(!response.ok)throw Object.assign(Error(),{status:response.status});
  return response.json();
}

// Only keep a subscription for a visible, open named workspace. Each new
// check supersedes any previous in-flight read, even if its fetch ignores abort.
export function watchWorkspace(read,deny,{initial=true,shared=false,skills=false}={}){
  let pending=null, timer, deadline, closed=false, disconnected=false;
  function stop(){
    clearTimeout(deadline);
    clearTimeout(timer);
    pending?.abort();
    pending=null;
  }
  function schedule(){
    // Refresh open shared views even when the second client never changes
    // focus. Wait for the previous read to finish before starting the timer.
    if(!closed && !disconnected && !document.hidden)timer=setTimeout(refresh,shared?15000:60000);
  }
  function refresh(){
    stop();
    if(closed || disconnected || document.hidden)return;
    const controller=new AbortController();
    pending=controller;
    deadline=setTimeout(()=>{
      if(pending!==controller)return;
      stop();
      deny();
      schedule();
    },20000);
    Promise.resolve().then(()=>!controller.signal.aborted && read(controller.signal)).catch(()=>{
      if(!controller.signal.aborted)deny();
    }).finally(()=>{
      if(pending===controller){
        clearTimeout(deadline);
        pending=null;
        schedule();
      }
    });
  }
  function suspend(){
    stop();
    deny();
  }
  function visible(){
    if(document.hidden)suspend();
    else refresh();
  }
  function offline(){disconnected=shared;suspend();}
  function online(){disconnected=false;refresh();}
  const events={focus:refresh,pageshow:refresh,online,offline,pagehide:suspend,
    "camus:skills-refresh":refresh};
  if(skills)events["camus:skills-changed"]=refresh;
  for(const [key,fn] of Object.entries(events))window.addEventListener(key,fn);
  document.addEventListener("visibilitychange",visible);
  if(initial)refresh();
  else schedule();
  return ()=>{
    closed=true;
    stop();
    document.removeEventListener("visibilitychange",visible);
    for(const [key,fn] of Object.entries(events))window.removeEventListener(key,fn);
  };
}

export async function originals(group,offset,signal,scope=""){
  requireGroup(group,scope);
  const url=group==="sessions"?"/api/agent/sessions":catalogUrl(group,scope)+(group==="chats"?"&offset="+offset:"");
  const body=await current(url,signal);
  return {rows:runPage(group,body,scope),more:group==="chats" && body.sessions.length===32};
}

// Read transcripts only on explicit request. One extra catalogue row tells
// us whether to offer an earlier page without fetching that conversation.
export const historyPageSize=8;
export async function conversationOutputs(offset,signal,scope="",onUpdate=null){
  if(!Number.isSafeInteger(offset) || offset<0)throw Error();
  signal.throwIfAborted();
  const [path,query]=catalogUrl("chats",scope).split("?");
  const params=new URLSearchParams(query);
  params.set("limit",historyPageSize+1);
  params.set("offset",offset);
  const body=await current(path+"?"+params,signal);
  signal.throwIfAborted();
  if(!Array.isArray(body?.sessions))throw Error();
  const page=runPage("chats",{sessions:body.sessions.slice(0,historyPageSize)},scope);
  const chats=[...new Map(page.map(row=>[row.id,row])).values()];
  // A slow sibling must not hold a removed conversation or an old branch
  // on screen. Send only completed decisions, never unverified new rows.
  onUpdate?.({listed:chats.map(row=>row.id)});
  const rows=new Array(chats.length);
  let next=0,expired=false;
  async function worker(){
    while(!expired && next<chats.length){
      signal.throwIfAborted();
      const position=next++,row=chats[position];
      try{
        const results=await outputMessages(row.id,signal,scope);
        signal.throwIfAborted();
        rows[position]={...row,results,index:outputIndex(results,scope)};
      }catch(error){
        signal.throwIfAborted();
        if(error.status===401){
          expired=true;
          throw error;
        }
        // A missing or moved original must not leave even its title behind.
        rows[position]=null;
      }
      if(!expired)onUpdate?.({id:row.id,row:rows[position]});
    }
  }
  await Promise.all(Array.from({length:Math.min(3,chats.length)},worker));
  signal.throwIfAborted();
  return {rows:rows.filter(Boolean),unavailable:rows.includes(null),more:body.sessions.length>historyPageSize};
}

export async function outputMessages(id,signal,scope=""){
  if(typeof scope!=="string")throw Error();
  if(!/^[a-zA-Z0-9_-]{1,256}$/u.test(id))throw Error();
  const body=await current("/native/tutor/api/sessions/"+id+"?dt_workspace="+encodeURIComponent(scope),signal);
  return draftMessages(body,id,scope).filter(row=>row.role==="assistant");
}
