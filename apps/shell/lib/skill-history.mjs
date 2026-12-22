import {catalogUrl,projectCatalog} from "./home-study.mjs";
import {draftMessages} from "./personal-skill-file.mjs";

export const historyGroups={skills:"Skill chats",chats:"Chat",sessions:"Classroom runs",lessons:"Lessons",notes:"Notebooks"};
export function runPage(group,body){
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
    body={sessions:body.sessions.filter(row=>row?.content_workspace_id==="" &&
      /^[A-Za-z0-9_-]{1,256}$/.test(row.id ?? row.session_id ?? ""))};
  }
  return projectCatalog(group,body,"");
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
  if(!response.ok)throw Error();
  return response.json();
}

export async function originals(group,offset,signal){
  const url=group==="sessions"?"/api/agent/sessions":catalogUrl(group,"")+(group==="chats"?"&offset="+offset:"");
  const body=await current(url,signal);
  return {rows:runPage(group,body),more:group==="chats" && body.sessions.length===32};
}

export async function outputMessages(id,signal){
  if(!/^[a-zA-Z0-9_-]{1,256}$/u.test(id))throw Error();
  const body=await current("/native/tutor/api/sessions/"+id+"?dt_workspace=",signal);
  return draftMessages(body,id).filter(row=>row.role==="assistant");
}
