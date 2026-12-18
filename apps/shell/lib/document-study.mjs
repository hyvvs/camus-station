import {gatewayPost} from "./gateway.mjs";
import {contextScope, nativePointer} from "../continuous/shared-context.mjs";

const base = "/study-context/materials/library";
const workspace = id => ({engine:"tutor", kind:"workspace", id});
const files = scope => "/native/tutor/files/library/?dt_workspace="+encodeURIComponent(scope);

export function pdfOption(row, scope, classroom=false) {
  const name = classroom ? row.originalName : row.filename;
  const id = classroom ? row.materialId : row.id;
  const mime = classroom ? row.mime : row.mime_type;
  if (!id || (classroom && row.kind!=="source") || (mime!=="application/pdf" && !/\.pdf$/i.test(name||""))) return null;
  const reference = classroom ? {engine:"classroom",kind:"material",id} : {engine:"tutor",kind:"file",id};
  return {name:name || "Untitled PDF", key:reference.engine+"-"+id,
    pointer:{reference,workspace:classroom?null:workspace(scope)}};
}

const media = /\.(mp4|mov|mkv|webm|m4v|mp3|m4a|wav|aac|ogg|flac)$/i;
export function fileOption(row, scope, classroom, extensions) {
  const pdf = pdfOption(row,scope,classroom);
  if (pdf) return pdf;
  const name = classroom ? row.originalName : row.filename;
  const id = classroom ? row.materialId : row.id;
  const ext = name?.toLowerCase().match(/\.[^.]+$/)?.[0];
  if (!id || (classroom && row.kind!=="source") || !extensions.includes(ext) || media.test(name)) return null;
  const reference = classroom ? {engine:"classroom",kind:"material",id} : {engine:"tutor",kind:"file",id};
  return {name,key:reference.engine+"-"+id,type:"document",raw:true,
    pointer:{reference,workspace:classroom?null:workspace(scope)}};
}

export async function listDocuments(scope, classroom, formats, offset=0) {
  const response = await fetch(classroom?"/api/materials":files(scope)+"&limit=100&offset="+offset,
    {cache:"no-store",credentials:"same-origin"});
  if (!response.ok) throw new Error("Couldn’t load the document list.");
  const data = await response.json();
  const items = classroom ? data.materials : data;
  const extensions = await formats;
  return {rows:items.map(item=>fileOption(item,scope,classroom,extensions)).filter(Boolean),
    next:!classroom && items.length===100 ? offset+100 : null};
}

function readingOption(row,scope) {
  const pdf = row.render_mode==="pdf";
  if (!row.material_id || (pdf && !row.has_raw_view) || (!pdf && !row.unit_count)) return null;
  return {raw:row.has_raw_view,key:"reading-"+row.material_id, name:row.title||row.filename, type:pdf?"PDF":"document",
    pointer:{reference:{engine:"tutor",kind:"reading-material",id:row.material_id}, workspace:workspace(scope)}};
}

const native = (path, scope) => "/native/tutor/api/"+path+"?dt_workspace="+encodeURIComponent(scope);
async function catalog(path,scope) {
  const response = await fetch(native(path,scope),{cache:"no-store",credentials:"same-origin"});
  if (!response.ok) throw new Error("Couldn’t open the library.");
  return response.json();
}

export async function supportedDocuments(scope) {
  const response = await catalog("reading/supported-formats",scope);
  return response.extensions;
}

export async function readingDocuments(scope) {
  const items = await catalog("reading/materials",scope);
  return {rows:items.map(row=>readingOption(row,scope)).filter(Boolean)};
}

export async function notebooks(scope) {
  const {notebooks} = await catalog("notebooks",scope);
  return {rows:notebooks.filter(row=>row.id && row.record_count>0 && !row.unreadable).map(row=>({
    key:"notebook-"+row.id, name:row.name || "Untitled notebook", type:"notebook",
    pointer:{reference:{engine:"tutor",kind:"notebook",id:row.id},workspace:workspace(scope)},
  }))};
}

export async function lessons() {
  const response = await fetch("/api/stages",{cache:"no-store",credentials:"same-origin"});
  if (!response.ok) throw new Error("Couldn’t open Classroom.");
  const {stages} = await response.json();
  return {rows:stages.filter(row=>row.id && row.sceneCount>0).map(row=>({
    key:"lesson-"+row.id, name:row.name || row.title || "Untitled lesson", type:"lesson",
    pointer:{reference:{engine:"classroom",kind:"stage",id:row.id},workspace:null},
  }))};
}

export async function books(scope) {
  const {books} = await catalog("books",scope);
  return {rows:books.filter(row=>row.id && row.page_count>0).map(row=>({
    key:"book-"+row.id, name:row.title || "Untitled book", type:"book",
    pointer:{reference:{engine:"tutor",kind:"book",id:row.id}, workspace:workspace(scope)},
  }))};
}

// Only allow document imports. Media upload may start a billable transcription.
// Existing transcripts remain selectable in Reading.
export async function uploadDocument(file,scope) {
  if (/\.pdf$/i.test(file.name) || file.type==="application/pdf") return uploadPdf(file,scope);
  const ext = file.name.toLowerCase().match(/\.[^.]+$/)?.[0];
  const extensions = await supportedDocuments(scope);
  if (!file.size || !extensions.includes(ext) || media.test(file.name))
    throw new Error("Choose a supported document. For audio or video, import a transcript in Reading first.");
  const body = new FormData();
  body.append("file",file);
  const response = await fetch(native("reading/materials",scope),{method:"POST",body,credentials:"same-origin"});
  if (!response.ok) throw new Error(response.status===413?"Document too large for Reading.":"Couldn’t import this document in Reading.");
  const item = readingOption(await response.json(),scope);
  if (!item) throw new Error("Reopen the library to check this document.");
  return item;
}

export function evidenceHref(item,page) {
  const {reference,workspace} = item.pointer;
  if (reference.kind==="notebook") {
    const id=page.location?.recordId;
    if (![reference.id,id].every(value=>typeof value==="string" && /^[\w-]+$/.test(value))) return null;
    return "/notebooks/"+reference.id+"?dt_workspace="+encodeURIComponent(workspace.id)+"&record="+id;
  }
  if (reference.kind==="stage") {
    if (!reference.id || /[\\/]/.test(reference.id) || [".",".."].includes(reference.id)) return null;
    return "/classroom/"+encodeURIComponent(reference.id);
  }
  if (reference.kind==="book") {
    const id = page.location?.pageId;
    if (![reference.id,id].every(value=>typeof value==="string" && /^[\w-]+$/.test(value))) return null;
    return "/learning/books/"+reference.id+"/pages/"+id+"?dt_workspace="+encodeURIComponent(workspace.id);
  }
  if (item.type==="document") {
    if (!item.raw) return null;
    const url=originalHref(item.pointer,page.page)?.split("#")[0];
    const stamp=page.location?.label?.match(/^(\d+):(\d\d)$/);
    return url && stamp ? url+"#t="+(Number(stamp[1])*60+Number(stamp[2])) : url;
  }
  return originalHref(item.pointer,page.page);
}

export const unitName = job=>({chapter:"chapter",section:"section",slide:"slide",segment:"segment",scene:"scene",note:"note"})[job?.unit]||"page";

export function originalHref(pointer,page) {
  const {reference:ref} = pointer;
  if (!ref.id || /[\\/]/.test(ref.id) || [".",".."].includes(ref.id)) return null;
  const id = encodeURIComponent(ref.id);
  if (ref.engine==="classroom") return "/api/materials/"+id+"/original#page="+page;
  const route=ref.kind==="reading-material"?"/api/reading/materials/"+id+"/raw":"/files/library/"+id+"/download";
  return "/native/tutor"+route+"?dt_workspace="+encodeURIComponent(pointer.workspace.id)+"#page="+page;
}

export async function uploadPdf(file, scope) {
  if (!file.size || file.size>256*1024**2 || !/^%PDF-/.test(await file.slice(0,5).text()))
    throw new Error("Choose a PDF up to 256 MB.");
  const body = new FormData();
  body.append("filename",file.name);
  body.append("mime_type","application/pdf");
  body.append("file",file);
  const response = await fetch(files(scope),{method:"POST",body,credentials:"same-origin"});
  if (!response.ok) throw new Error("Couldn’t add this PDF to your library.");
  const item = pdfOption(await response.json(),scope);
  if (!item) throw new Error("Refresh your library to open this file.");
  return item;
}

export async function documentSession(client, scope, pointer, active) {
  const snapshot = await client.load();
  if (!snapshot || !active()) throw new Error("Refresh your workspace before selecting a source.");
  if (snapshot.selection && contextScope(snapshot.selection)!==scope)
    throw new Error("Return to your active workspace to select a source.");
  const intent = {revision:snapshot.revision, context:nativePointer("/",scope),
    selection:{mode:"selected",references:[pointer]}};
  const captured = await gatewayPost(base+"/capture",intent);
  if (!active()) return null;
  const {sourceId,versionId} = captured.sources[0];
  return (action,options={})=>gatewayPost(base+"/documents/"+action,
    {...intent,document:{sourceId,versionId,options}});
}

export function evidenceOptions({first,last,page,start,quote,citationId}) {
  return {first,last,page,start,quote,citationId};
}

// Independently authorize both editions before dispatch and again before
// presenting a pair. A partial failure must never look like a comparison.
async function withCurrentSources(scopes,active,request) {
  if (scopes.length<1 || scopes.length>2 || new Set(scopes.map(s=>s.item.key)).size!==scopes.length)
    throw new Error("Choose two different sources.");
  const check = async () => {
    const statuses = await Promise.all(scopes.map(s=>s.run("status",{sha256:s.sha256})));
    if (!active() || statuses.some((state,i)=>state.sha256!==scopes[i].sha256 || state.revision!==statuses[0].revision))
      throw new Error("Your sources changed. Select them again.");
  };
  if (scopes.length===2) await check();
  const results = await Promise.all(scopes.map(request));
  if (scopes.length===2) await check();
  if (!active()) throw new Error("This search has changed.");
  return results;
}

export function searchTogether(scopes,query,semantic,active) {
  const exact=query.trim().startsWith('"') && query.trim().endsWith('"');
  const useModel=semantic && !exact;
  return withCurrentSources(scopes,active,s=>s.run(useModel?"semantic":"search",{
    sha256:s.sha256,...s.range,query,...(useModel?{profile:s.semantic.profile}:{})
  }));
}

export async function verifyPair(scopes,results,chosen,active) {
  const changed=()=>new Error("These passages changed. Search again to compare them.");
  if (scopes.length!==2 || results.length!==2 || chosen.length!==2) throw changed();
  return withCurrentSources(scopes,active,async (s,i)=>{
    const hit=chosen[i], result=results[i];
    if (!hit || !result.hits.includes(hit) || hit.first!==s.range.first || hit.last!==s.range.last ||
        result.sha256!==s.sha256 || !result.sourceId || !result.versionId ||
        result.revision!==results[0].revision) throw changed();
    const proof=await s.run("verify",{sha256:s.sha256,...evidenceOptions(hit)});
    if (proof.sha256!==s.sha256 || proof.revision!==result.revision ||
        proof.sourceId!==result.sourceId || proof.versionId!==result.versionId ||
        proof.citation?.citationId!==hit.citationId || proof.citation.quote!==hit.quote ||
        proof.page!==hit.page || proof.citation.start!==hit.start ||
        Array.from(proof.text).slice(hit.start,hit.end).join("")!==hit.quote) throw changed();
    // Discard the rest of each page. Opening a full page verifies it again.
    const {text,...excerpt}=proof;
    return excerpt;
  });
}
