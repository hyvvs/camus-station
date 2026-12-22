import {draftMessages} from "./personal-skill-file.mjs";

const maxBytes=8*1024*1024;
const prefix="/files/outputs/";
const options=signal=>({signal,cache:"no-store",credentials:"same-origin",redirect:"error"});

// Restrict discovery to native output shapes. The authenticated file handler
// still makes the access decision, even for an already saved bookmark.
function output(path){
  if(path.startsWith("/native/tutor/"))path=path.slice("/native/tutor".length);
  if(path.endsWith("?dt_workspace="))path=path.slice(0,-"?dt_workspace=".length);
  if(!path.startsWith(prefix) || path.length>1400)return null;
  const parts=path.slice(prefix.length).split("/");
  try{
    for(let i=0;i<parts.length;i++){
      const segment=decodeURIComponent(parts[i]);
      if(!/^[\p{L}\p{M}\p{N}_-][\p{L}\p{M}\p{N}_. -]{0,239}$/u.test(segment) || /[. ]$/u.test(segment))return null;
      parts[i]=segment;
    }
  }catch{return null;}
  const [root,group,task,,folder]=parts;
  const name=parts.at(-1),ext=name.split(".").at(-1).toLowerCase();
  if(root!=="workspace" || !/\.(?:md|txt|csv|docx|pptx|xlsx|pdf|png|jpe?g|webp|wav|mp[34]|webm|htm[l]?)$/iu.test(name))return null;
  const chat=group==="chat" && parts.length>=5 && (
    parts.slice(3,-1).some(p=>["code_runs","media"].includes(p)) ||
    (task==="chat" && ["exec","cli"].includes(folder) && parts.length>=6) ||
    (["deep_solve","math_animator"].includes(task) && parts.slice(4,-1).includes("artifacts")) ||
    (task==="video_lesson" && folder==="artifacts" && name==="lesson.html" && parts.length===6));
  if(!chat && !(group==="outputs" && task==="chat" && parts.length>=7 &&
     ["exec","media","cli"].includes(parts[5])))return null;
  return {name,ext,kind:["html","htm"].includes(ext)?"page":"file",
    path:"/native/tutor"+prefix+parts.map(encodeURIComponent).join("/")};
}

export async function artifacts(messages, signal){
  const found=new Map();
  async function add(record){
    if(signal?.aborted || found.size>=64)return;
    const bytes=new TextEncoder().encode(record.path || ("inline-page\n"+record.inline));
    const hash=await crypto.subtle.digest("SHA-256",bytes);
    const artifactId=Array.from(new Uint8Array(hash),n=>n.toString(16).padStart(2,"0")).join("");
    found.set(artifactId,{...record,artifactId});
  }
  for(const row of messages){
    if(row?.role!=="assistant" || typeof row.text!=="string")continue;
    for(const url of row.generated || []){
      if(signal?.aborted || found.size>=64)return [...found.values()];
      const record=output(url);
      if(record && ![...found.values()].some(entry=>entry.path===record.path))await add(record);
    }
    if(row.text.length>1024*1024)continue;
    let fence=null;
    for(const line of row.text.split("\n")){
      if(signal?.aborted || found.size>=64)return [...found.values()];
      if(fence){
        if(line.trim()===fence.marker){
          if(fence.html && fence.lines.join("").trim())
            await add({name:"Chat page.html",kind:"page",ext:"html",inline:fence.lines.join("\n")});
          fence=null;
        }else if(fence.html)fence.lines.push(line);
        continue;
      }
      const start=/^\s*(\x60{3,}|~{3,})(.*)$/u.exec(line);
      if(start){fence={marker:start[1],html:/^html$/iu.test(start[2].trim()),lines:[]};continue;}
      for(const match of line.matchAll(/(?:^|\s|\]\(|<)(\/(?:native\/tutor\/)?files\/outputs\/[^\s)>]+)/gu)){
        const record=output(match[1]);
        if(record && ![...found.values()].some(entry=>entry.path===record.path))await add(record);
        if(found.size>=64)break;
      }
    }
  }
  return [...found.values()];
}

async function bodyBytes(response){
  const reader=response.body?.getReader();
  if(!reader)throw Error();
  const chunks=[];
  let size=0;
  try{
    if(Number(response.headers.get("content-length"))>maxBytes)throw new RangeError();
    for(;;){
      const {value,done}=await reader.read();
      if(done)break;
      size+=value.byteLength;
      if(size>maxBytes)throw new RangeError();
      chunks.push(value);
    }
  }finally{await reader.cancel().catch(()=>{});}
  return new Blob(chunks,{type:"application/octet-stream"});
}

export async function openArtifact(item,signal,request=fetch){
  const {kind,artifactId,sourceId}=item;
  if(!["file","page"].includes(kind) || !/^[A-Za-z0-9_-]{1,256}$/u.test(sourceId) ||
     !/^[0-9a-f]{64}$/u.test(artifactId))throw Error();
  const session=await request("/native/tutor/api/sessions/"+sourceId+"?dt_workspace=",options(signal));
  if(!session.ok)throw Error();
  const transcript=await session.json();
  let ref;
  for(const row of draftMessages(transcript,sourceId)){
    const list=await artifacts([row],signal);
    ref=list.find(r=>r.kind===kind && r.artifactId===artifactId);
    if(ref || signal.aborted)break;
  }
  if(!ref || signal.aborted)throw Error();
  if(ref.inline)return {...ref,text:ref.inline,blob:new Blob([ref.inline],{type:"text/plain"})};
  const response=await request(ref.path+"?dt_workspace=",options(signal));
  if(!response.ok || response.status!==200)throw Error();
  const blob=await bodyBytes(response);
  const text=["md","txt","csv","html","htm"].includes(ref.ext) ? await blob.text() : null;
  return {...ref,text,blob};
}
