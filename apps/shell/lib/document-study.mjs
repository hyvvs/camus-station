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

export async function listPdfs(scope, classroom, offset=0) {
  const response = await fetch(classroom?"/api/materials":files(scope)+"&limit=100&offset="+offset,
    {cache:"no-store",credentials:"same-origin"});
  if (!response.ok) throw new Error("Couldn’t load the PDF list.");
  const data = await response.json();
  const items = classroom ? data.materials : data;
  return {rows:items.map(item=>pdfOption(item,scope,classroom)).filter(Boolean),
    next:!classroom && items.length===100 ? offset+100 : null};
}

export async function readingPdfs(scope) {
  const response = await fetch("/native/tutor/api/reading/materials?dt_workspace="+encodeURIComponent(scope),
    {cache:"no-store",credentials:"same-origin"});
  if (!response.ok) throw new Error("Couldn’t load Reading.");
  const items = await response.json();
  return {rows:items.filter(row=>row.has_raw_view && row.render_mode==="pdf").map(row=>({
    key:"reading-"+row.material_id, name:row.title||row.filename,
    pointer:{reference:{engine:"tutor",kind:"reading-material",id:row.material_id}, workspace:workspace(scope)},
  }))};
}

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
  if (!snapshot || !active()) throw new Error("Refresh your workspace before selecting a PDF.");
  if (snapshot.selection && contextScope(snapshot.selection)!==scope)
    throw new Error("Return to your active workspace to select a PDF.");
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
