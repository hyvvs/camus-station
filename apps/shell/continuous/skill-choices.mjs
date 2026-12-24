// The native reducer owns these arrays. Never key a decision by handle alone
// (two drafts can approve different edits). Native preferences stay string[].
const decisions = new WeakMap();

// Alias identity changes even for a rollback to identical bytes. Never
// substitute by slug, display name or the position in the picker.
export const isPackageId=id=>/^cs-[a-z0-9-]{1,28}-[0-9a-f]{20}$/.test(id);
export const packageLabel=id=>isPackageId(id) ? id.slice(3,-21) : undefined;
export const packageHandles=text=>text.split(/\s+/).filter(t=>t.startsWith("/") && isPackageId(t.slice(1))).map(t=>t.slice(1));

export function unavailablePackages(ids,catalog,native=[]){
  return [...new Set(ids)].filter(id=>isPackageId(id) &&
    !native.some(row=>row.id===id || row.name===id) && !catalog.some(row=>row.id===id));
}

export function removePackageHandles(text,missing){
  // Match Classroom admission's complete, whitespace-delimited tokens.
  // Leave native mentions, punctuation, formatting and all other text alone.
  return text.replace(/\S+/g,word=>word.startsWith("/") && isPackageId(word.slice(1)) &&
    missing.includes(word.slice(1)) ? "" : word);
}

export function addSkillSelection(selected, option, decision) {
  const next = [...selected, option.id];
  decisions.set(next, [...(decisions.get(selected) ?? []), {
    id: option.id, layer: option.source, versionRef: decision.versionRef ?? null,
  }]);
  return next;
}

export function retainSkillChoices(previous, next) {
  if (decisions.has(next)) return next;
  const kept = decisions.get(previous)?.filter(item => next.includes(item.id));
  if (!kept?.length) return next;
  const copy = [...next];
  decisions.set(copy, kept);
  return copy;
}

// A failed row can outlive the workspace, tab and selection that created
// it. Read the native owner-scoped records again before every retry.
export function belongsToWorkspace(snapshot,workspace){
  const wire=snapshot?.replacementRequest ?? snapshot?.submissionRequest;
  return (!Object.hasOwn(snapshot??{},"workspaceId") || (snapshot.workspaceId??"")===workspace) &&
    (!Object.hasOwn(wire??{},"workspace_id") || (wire.workspace_id??"")===workspace);
}

export function currentSubmission(row,records,workspace){
  if(!belongsToWorkspace(row.requestSnapshot,workspace))return false;
  const saved=records.find(item=>item.submissionId===row.failedSubmissionId);
  if(!saved)return row.failedSubmissionNotSaved===true;
  if(saved.retryRequiresReview || saved.content!==row.content || !belongsToWorkspace(saved.requestSnapshot,workspace))return false;
  const command=s=>s?.replacementRequest ?? s?.submissionRequest;
  return JSON.stringify(command(row.requestSnapshot))===JSON.stringify(command(saved.requestSnapshot));
}

// Uploaded Chat files normally travel inline. Only probe native attachment
// links that lack their own bytes. Never fetch a user-provided external URL.
export async function checkChatFiles(snapshot,read){
  const original=snapshot?.replacementRequest ?? snapshot?.submissionRequest;
  const files=original?.attachments ?? snapshot?.attachments ?? [];
  if(!Array.isArray(files) || files.length!==(snapshot?.attachments??[]).length)return "review";
  for(const file of files){
    if(file?.base64)continue;
    if(!file?.url || /^blob:/i.test(file.url))return "missing";
    if(!file.url.startsWith("/files/attachments/"))continue;
    const match=/^\/files\/attachments\/[a-zA-Z0-9_-]+\/[a-zA-Z0-9_-]+\/([^/?#]+)$/.exec(file.url);
    if(!match)return "review";
    try{
      const name=decodeURIComponent(match[1]);
      if(!name || name==="." || name===".." || /[\\/\0]/.test(name))return "review";
      const result=await read(file.url,{cache:"no-store",redirect:"error",headers:{Range:"bytes=0-0"}});
      await result.body?.cancel();
      if([403,404,410].includes(result.status))return "missing";
      if(!result.ok)return "offline";
    }catch{return "offline";}
  }
  return "ready";
}

// A lost acknowledgement must use the exact native submission again. Only
// a rejected message can be revised, and only with the learner's consent.
// Keep saved decisions after a reload when the WeakMap is empty.
function savedPicks(snapshot){
  return (snapshot?.replacementRequest ?? snapshot?.submissionRequest)?.config?._camus_skill_choices;
}

export function retryWithoutUnavailable(snapshot, catalog){
  const selection=snapshot.resourceSelection;
  const pins=savedPicks(snapshot) ?? decisions.get(selection.skills) ?? [];
  const packages=selection.skills.filter(id=>isPackageId(id) &&
    !pins.some(pin=>pin.id===id && pin.layer!=="package"));
  const missing=unavailablePackages(packages,catalog);
  if(!missing.length)return null;
  const skills=selection.skills.filter(id=>!missing.includes(id));
  decisions.set(skills,pins.filter(pin=>skills.includes(pin.id)));
  const next={...snapshot,resourceSelection:{...selection,skills}};
  delete next.submissionRequest;
  delete next.replacementRequest;
  delete next.replacesSubmissionId;
  return {next,names:missing.map(packageLabel)};
}

export function skillTurnCommand(command, selected, snapshot) {
  const choices = decisions.get(selected) ?? savedPicks(snapshot)?.filter(pin=>selected.includes(pin.id));
  if (!choices?.length) return command;
  return {...command, config: {...command.config, _camus_skill_choices: choices}};
}
