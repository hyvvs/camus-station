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

export function draftMessages(chat,id){
  if((chat?.id ?? chat?.session_id)!==id || (chat.content_workspace_id ?? "")!=="" ||
      !Array.isArray(chat.messages))throw Error("Reopen this chat in General.");
  const result=[];
  for(const item of chat.messages){
    if(!["user","assistant"].includes(item?.role) || typeof item.content!=="string" ||
       item.hidden || item.metadata?.hidden || item.metadata?.internal || item.error ||
       item.status==="error" || item.status==="failed" || item.tool_call_id)continue;
    const value=item.content.replace(/\r\n?/g,"\n");
    const text=(item.role==="user"? value.replace(/^Use the installed merge-socratic-tutor-[a-f0-9]{12} skill for this turn\. Read its guidance with read_skill before answering\.\n\n/,""):value).trim();
    const generated=item.role==="assistant" && Array.isArray(item.attachments) ?
      item.attachments.filter(file=>file?.generated===true && typeof file.url==="string" &&
        !file.hidden && !file.internal && !file.workspace_id && !file.workspace_item_id &&
        /^\/(?:native\/tutor\/)?files\/outputs\//.test(file.url)).map(file=>file.url) : [];
    if(text || generated.length)result.push({role:item.role,text,...(generated.length?{generated}:{})});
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

// A revision is an independent, user-named copy. Never carry grants,
// assignments or destinations into a new installation.
export function versionDraft(skill, row, rows){
  if(row.review!=="personal-instructions" || row.package || row.name!==skill.handle ||
     !/^my-[a-z0-9]+(-[a-z0-9]+)*$/.test(skill.handle) || skill.handle.length>64 ||
     !/^sha256:[a-f0-9]{64}$/.test(row.versionRef))throw Error("Refresh Skills and choose a reviewed version.");
  const match=skill.handle.slice(3).match(/^(.+)-v([1-9][0-9]{0,5})$/);
  const family=match ? match[1] : skill.handle.slice(3);
  const used=new Set(rows.flatMap(r=>[r.name,r.handle,r.native?.id]));
  let number=match ? Number(match[2])+1 : 2;
  let handle;
  do{
    const suffix="-v"+number++;
    handle=family.slice(0,61-suffix.length).replace(/-+$/,"")+suffix;
  }while(used.has("my-"+handle));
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
