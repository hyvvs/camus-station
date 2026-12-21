// Deliberately small interchange format. Never interpret YAML directives,
// tool declarations, paths or executable metadata as personal instructions.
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
