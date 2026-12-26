// Deliberately small interchange format. Never interpret YAML directives,
// tool declarations, paths or executable metadata as personal instructions.
import {projectCatalog} from "./home-study.mjs";

// The builder is local until the existing, explicit review action. Only accept
// listed General sessions, plain visible text and the two conversation roles.
export function draftChats(page){
  if(!Array.isArray(page?.sessions))throw Error("Couldn’t load chats.");
  const sessions=page.sessions.filter(s=>s?.content_workspace_id==="" &&
    /^[A-Za-z0-9_-]{1,256}$/.test(s.id ?? s.session_id ?? ""));
  return projectCatalog("chats",{sessions},"").map(({id,title})=>({id,title}));
}

// A publication lives in a physical workspace, distinct from the data
// workspace selected in Chat. Keep only the reference bound to this reply.
function publication(file,scope){
  if(file?.generated!==true || file.hidden || file.internal || file.origin!=="workspace" ||
     !/^ws_[a-f0-9]{32}$/u.test(file.workspace_id) || !/^wsi_[a-f0-9]{32}$/u.test(file.workspace_item_id) ||
     !/^[a-f0-9]{64}$/u.test(file.sha256) || typeof file.filename!=="string" ||
     !/^[\p{L}\p{M}\p{N}_-][\p{L}\p{M}\p{N}_. -]{0,234}\.(?:md|txt|csv|docx|pptx|xlsx|pdf|png|jpe?g|webp|wav|mp[34]|webm|htm[l]?)$/iu.test(file.filename) ||
     (file.data_workspace_id!==undefined && file.data_workspace_id!==scope))return [];
  const path="/files/workspace-items/"+file.workspace_id+"/"+file.workspace_item_id;
  const url=path+"?dt_workspace="+encodeURIComponent(scope);
  if(file.url!==url && file.url!=="/native/tutor"+url && (scope || file.url!==path))return [];
  return [{name:file.filename,path:"/native/tutor"+path,digest:file.sha256}];
}

// Named workspace history follows explicit native edit choices. Keep legacy
// transcripts and unselected forks intact. Verify each parent/child pair
// against the current transcript before excluding its sibling subtrees.
function workspaceMessages({messages,preferences}){
  const picks=preferences?.selected_branches;
  if(!picks || !Object.keys(picks).length)return messages;
  const children=new Map();
  for(const message of messages){
    if(!Number.isSafeInteger(message?.id) || !Object.hasOwn(message,"parent_message_id"))continue;
    const parent=String(message.parent_message_id);
    if(!children.has(parent))children.set(parent,[]);
    children.get(parent).push(message.id);
  }
  const pending=[],skipped=new Set();
  for(const [parent,selected] of Object.entries(picks)){
    const siblings=children.get(parent);
    if(siblings?.includes(selected)){
      for(const id of siblings)if(id!==selected)pending.push(id);
    }
  }
  while(pending.length){
    const id=pending.pop();
    if(skipped.has(id))continue;
    skipped.add(id);
    for(const child of children.get(String(id)) || [])pending.push(child);
  }
  return messages.filter(item=>!skipped.has(item?.id));
}

export function draftMessages(chat,id,scope=""){
  // The list exposes content_workspace_id. Native session details use preferences.
  const selected=chat?.content_workspace_id ?? chat?.preferences?.workspace_id ?? "";
  if((chat?.id ?? chat?.session_id)!==id || typeof scope!=="string" || selected!==scope ||
      (chat?.preferences?.workspace_id!=null && chat.preferences.workspace_id!==scope) ||
      !Array.isArray(chat.messages))throw Error("Reopen this chat in its workspace.");
  const result=[];
  for(const item of scope?workspaceMessages(chat):chat.messages){
    if(!["user","assistant"].includes(item?.role) || typeof item.content!=="string" ||
       item.hidden || item.metadata?.hidden || item.metadata?.internal || item.error ||
       item.status==="error" || item.status==="failed" || item.tool_call_id)continue;
    const value=item.content.replace(/\r\n?/g,"\n");
    const text=(item.role==="user"? value.replace(/^Use the installed merge-socratic-tutor-[a-f0-9]{12} skill for this turn\. Read its guidance with read_skill before answering\.\n\n/,""):value).trim();
    const files=item.role==="assistant" && Array.isArray(item.attachments) ? item.attachments : [];
    const publications=files.flatMap(file=>publication(file,scope));
    const generated=!scope && files.length ?
      item.attachments.filter(file=>file?.generated===true && typeof file.url==="string" &&
        !file.hidden && !file.internal && !file.workspace_id && !file.workspace_item_id &&
        /^\/(?:native\/tutor\/)?files\/outputs\//.test(file.url)).map(file=>file.url) : [];
    if(text || generated.length || publications.length)result.push({role:item.role,text,
      ...(scope && item.role==="assistant" && Number.isSafeInteger(item.id)?{messageId:item.id}:{}),
      ...(generated.length?{generated}:{}),...(publications.length?{publications}:{})});
  }
  return result;
}

// Exports are inert plain text. Hidden and tool-only records never enter draftMessages.
export function exportReplies(messages,indices){
  const wanted=new Set(indices);
  const output=messages.filter((row,i)=>wanted.has(i) && row.role==="assistant" && row.text)
    .map(row=>row.text).join("\n\n");
  if(!output || new TextEncoder().encode(output).length>1024*1024)
    throw Error("Choose up to 1 MiB of replies.");
  return output+"\n";
}

export function draftExcerpt(messages,indices){
  const text=messages.filter((row,i)=>indices.includes(i) && row.text).map(m=>m.text).join("\n\n");
  if(!text || /^---[ \t]*(\n|$)/.test(text) || /[\0\ud800-\udfff]/u.test(text) ||
     new TextEncoder().encode(text).length>65536)throw Error("Select up to 64 KiB of plain instructions without a file header.");
  return text;
}

export function nextVersionHandle(current,rows){
  const match=current.slice(3).match(/^(.+)-v([1-9][0-9]{0,5})$/);
  const family=match ? match[1] : current.slice(3);
  const used=new Set(rows.flatMap(r=>[r.name,r.handle,r.native?.id]));
  let number=match ? Number(match[2])+1 : 2;
  let handle;
  do{
    const suffix="-v"+number++;
    handle=family.slice(0,61-suffix.length).replace(/-+$/,"")+suffix;
  }while(used.has("my-"+handle));
  return handle;
}

// A revision is an independent, user-named copy. Never carry grants,
// assignments or destinations into a new installation.
export function versionDraft(skill, row, rows){
  if(row.review!=="personal-instructions" || row.package || row.name!==skill.handle ||
     !/^my-[a-z0-9]+(-[a-z0-9]+)*$/.test(skill.handle) || skill.handle.length>64 ||
     !/^sha256:[a-f0-9]{64}$/.test(row.versionRef))throw Error("Refresh Skills and choose a reviewed version.");
  const handle=nextVersionHandle(skill.handle,rows);
  const {description,instructions}=skill;
  return {handle,description,instructions,
    original:{handle:skill.handle,description,instructions,versionRef:row.versionRef}};
}

const problem="Use Markdown with just a name and a one-line description in the header.";
export function serializeSkill({handle,description,instructions}){
  return "---\nname: "+handle+"\ndescription: "+JSON.stringify(description)+"\n---\n\n"+instructions+"\n";
}

function scalar(text){
  if(text.startsWith('"')){
    try{
      const value=JSON.parse(text);
      if(typeof value==="string" && !/[\n\r]/.test(value))return value;
    } catch {}
  }else if(/^'(?:[^']|'')*'$/.test(text))return text.slice(1,-1).replaceAll("''","'");
  else if(!/^[>'!|%&*#@{[\x60]/.test(text) && !/\s#|:\s/.test(text))return text;
  throw Error(problem);
}

export async function readSkill(file){
  if(!/\.md$/i.test(file.name) || file.size>70*1024)throw Error("Choose a Markdown file up to 70 KiB.");
  let text;
  try{text=new TextDecoder("utf-8",{fatal:true}).decode(await file.arrayBuffer());}
  catch{throw Error("Choose a readable UTF-8 Markdown file.");}
  text=text.replace(/\r\n?/g,"\n").trim();
  let handle="",description="";
  if(/^---[ \t]*(\n|$)/.test(text)){
    const header=text.match(/^---[ \t]*\n([\s\S]*?)\n---[ \t]*(?:\n|$)/);
    if(!header)throw Error(problem);
    const fields=new Map();
    for(const line of header[1].split("\n")){
      if(!line.trim())continue;
      const pair=line.match(/^(name|description):[ \t]+(.+)$/);
      if(!pair || fields.has(pair[1]))throw Error(problem);
      fields.set(pair[1],scalar(pair[2].trim()));
    }
    const name=fields.get("name");
    description=fields.get("description");
    if(!name || !description || !description.trim() || Array.from(description).length>500)throw Error(problem);
    handle=name.replace(/^my-/,"");
    if(handle.length>61 || !/^[a-z0-9]+(-[a-z0-9]+)*$/.test(handle))throw Error("Use a lowercase skill name with numbers or single hyphens.");
    text=text.slice(header[0].length).trim();
  }
  if(!text || /^---[ \t]*(\n|$)/.test(text) || /[\0\ud800-\udfff]/u.test(text+description) ||
     new TextEncoder().encode(text).length>65536)throw Error("Use up to 64 KiB of plain instructions.");
  return {handle,description,instructions:text};
}
