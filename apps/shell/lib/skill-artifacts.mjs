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

async function digest(bytes){
  const hash=await crypto.subtle.digest("SHA-256",bytes);
  return Array.from(new Uint8Array(hash),n=>n.toString(16).padStart(2,"0")).join("");
}

function* records(messages,scope,signal){
  for(const row of messages){
    if(row?.role!=="assistant" || typeof row.text!=="string")continue;
    for(const file of row.publications || []){
      if(signal?.aborted)return;
      const ext=file.name.split(".").at(-1).toLowerCase();
      yield {...file,ext,kind:["html","htm"].includes(ext)?"page":"file"};
    }
    for(const url of scope ? [] : row.generated || []){
      if(signal?.aborted)return;
      const record=output(url);
      if(record)yield record;
    }
    if(row.text.length>1024*1024)continue;
    let fence=null;
    for(const line of row.text.split("\n")){
      if(signal?.aborted)return;
      if(fence){
        if(line.trim()===fence.marker){
          if(fence.html && fence.lines.join("").trim())
            yield {name:"Chat page.html",kind:"page",ext:"html",inline:fence.lines.join("\n")};
          fence=null;
        }else if(fence.html)fence.lines.push(line);
        continue;
      }
      const start=/^\s*(\x60{3,}|~{3,})(.*)$/u.exec(line);
      if(start){fence={marker:start[1],html:/^html$/iu.test(start[2].trim()),lines:[]};continue;}
      if(scope)continue; // Legacy paths have no workspace binding.
      for(const match of line.matchAll(/(?:^|\s|\]\(|<)(\/(?:native\/tutor\/)?files\/outputs\/[^\s)>]+)/gu)){
        const record=output(match[1]);
        if(record)yield record;
      }
    }
  }
}

// Search only the visible answers already returned for this session.
// No artifact requests, durable index or cross-workspace cache.
export function outputIndex(messages,scope=""){
  return messages.map((reply,index)=>{
    const files=[],seen=new Set();
    for(const record of records([reply],scope)){
      const identity=record.digest ? JSON.stringify([record.name,record.path,record.digest]) : record.path || record.inline;
      if(seen.has(identity))continue;
      seen.add(identity);
      files.push({name:record.name,kind:record.kind});
      if(files.length===64)break;
    }
    return {index,files};
  });
}

export function matchOutputs(index,messages,kind,query){
  const term=query.trim().normalize("NFKC").toLowerCase();
  const includes=value=>value.normalize("NFKC").toLowerCase().includes(term);
  return index.filter(row=>{
    const files=kind ? row.files.filter(file=>file.kind===kind) : row.files;
    return (!kind || files.length>0) && (!term || files.some(file=>includes(file.name)) || includes(messages[row.index].text));
  });
}

export async function artifacts(messages, signal, scope=""){
  const found=new Map();
  async function add(record){
    if(signal?.aborted || found.size>=64)return;
    const bytes=new TextEncoder().encode(record.path || ("inline-page\n"+record.inline));
    const artifactId=await digest(scope || record.digest ?
      new TextEncoder().encode(JSON.stringify([scope,record.digest,record.name,record.path,record.inline])) : bytes);
    found.set(artifactId,{...record,artifactId});
  }
  for(const record of records(messages,scope,signal)){
    if(signal?.aborted || found.size>=64)break;
    if(record.path && !record.digest && [...found.values()].some(entry=>entry.path===record.path))continue;
    await add(record);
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

async function currentReference(item,signal,request){
  const {kind,artifactId,sourceId,scope=""}=item;
  if(typeof scope!=="string")throw Error();
  const query="?dt_workspace="+encodeURIComponent(scope);
  if(!["file","page"].includes(kind) || !/^[A-Za-z0-9_-]{1,256}$/u.test(sourceId) ||
     !/^[0-9a-f]{64}$/u.test(artifactId))throw Error();
  if(signal.aborted)throw Error();
  const session=await request("/native/tutor/api/sessions/"+sourceId+query,options(signal));
  if(!session.ok)throw Error();
  const transcript=await session.json();
  for(const row of draftMessages(transcript,sourceId,scope)){
    if(item.messageId!==undefined && item.messageId!==row.messageId)continue;
    const list=await artifacts([row],signal,scope);
    const ref=list.find(r=>r.kind===kind && r.artifactId===artifactId);
    if(signal.aborted)throw Error();
    if(ref)return ref;
  }
  throw Error();
}

export async function checkArtifactAccess(item,signal,request=fetch){
  const ref=await currentReference(item,signal,request);
  if(ref.inline)return;
  // Named-workspace files are verified native publications with a HEAD route.
  const response=await request(ref.path+"?dt_workspace="+encodeURIComponent(item.scope || ""),
    {...options(signal),method:"HEAD"});
  if(signal.aborted || response.status!==200)throw Error();
}

export async function openArtifact(item,signal,request=fetch){
  const scope=item.scope || "";
  const query="?dt_workspace="+encodeURIComponent(scope);
  const ref=await currentReference(item,signal,request);
  if(ref.inline)return {...ref,text:ref.inline,blob:new Blob([ref.inline],{type:"text/plain"})};
  const response=await request(ref.path+query,options(signal));
  if(!response.ok || response.status!==200)throw Error();
  const blob=await bodyBytes(response);
  const contentHash=await digest(await blob.arrayBuffer());
  if(ref.digest && contentHash!==ref.digest)throw Error();
  const text=["md","txt","csv","html","htm"].includes(ref.ext) ? await blob.text() : null;
  // A publication can disappear from the conversation while bytes are in flight.
  // Never release a file from a hidden reply or previous workspace.
  // A shared publication can be withdrawn independently of the transcript
  // while a response is streaming. Recheck both before releasing any bytes.
  if(scope)await checkArtifactAccess(item,signal,request);
  else await currentReference(item,signal,request);
  if(signal.aborted)throw Error();
  return {...ref,text,blob,contentHash};
}
