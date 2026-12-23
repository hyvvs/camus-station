// Display-only facets. Grants and executable compatibility always come from
// the current inventory and the engine's admission checks.
export const skillOrigins={
  builtin:"Built in",personal:"Personal",workspace:"Workspace",admin:"Shared",
  github:"GitHub",local:"Local import",installed:"Installed package"
};

const methods={
  Study:/\b(?:study|tutor(?:ing)?|socratic|learn(?:ing)?|quiz(?:zes)?|practice|review|flashcards?|assessment)\b|学习|练习|测验|复习/iu,
  Explain:/\b(?:explain(?:er|ing)?|explanation|visuali[sz](?:e|ation)|diagrams?|html|illustrate)\b|解释|讲解|可视化/iu,
  Reading:/\b(?:read(?:ing|er)?|books?|chapter|pdf|epub|papers?|literature|annotat(?:e|ion))\b|阅读|读书|论文/iu,
  Classroom:/\b(?:classroom|teaching|slides?|presentations?|lessons?|lectures?|courses?|pptx?)\b|课件|课堂|课程/iu
};
export const purposes=[...Object.keys(methods),"Other"];

// A destination is an intersection of native access, the exact approved
// package and the actions the current picker can actually offer.
export function draftChoice(row,engine,command,options){
  if(row.availability?.[engine]!=="available")return null;
  const guidance=row.package?.guidance;
  if(!guidance){
    const target=row.targets?.[engine] || row.native;
    return !command && target?.engine===engine && row.review==="personal-instructions" ?
      {...target,versionRef:row.versionRef} : null;
  }
  const exact=options.filter(item=>item.id===guidance.id && item.versionRef===guidance.versionRef);
  if(!guidance.id || !guidance.versionRef || exact.length!==1)return null;
  const {id,versionRef,launcher}=exact[0];
  if(command && !launcher?.commands.some(action=>action.name===command))return null;
  return {id,versionRef,launcher,layer:"package",engine};
}

export function withRuntime(row,classroom){
  if((!row.package?.guidance?.id && row.review!=="personal-instructions") ||
     row.availability?.classroom!=="available" || classroom==="ready")return row;
  const availability={...row.availability};
  delete availability.classroom;
  return {...row,availability,destinationIssues:{...row.destinationIssues,classroom}};
}

export function describeSkill(row){
  const origin=row.package?.origin;
  const layer=row.native?.layer;
  const source=origin ? (origin.remote?"github":"local") :
    row.origin==="installed" ? "installed" :
    row.targets || layer==="user" || layer==="account" ? "personal" : layer;
  const title=[row.name,row.handle,row.native?.id,row.package?.skillId,row.description].join(" ");
  const purposeText=title.split(/\b(?:do not use|not for|don't use|never use)\b/iu,1)[0].replaceAll("_"," ");
  const topics=Object.keys(methods).filter(key=>methods[key].test(purposeText));
  if(!topics.length)topics.push("Other");
  const actions=row.package?.guidance?.launcher?.commands.flatMap(action=>[
    "/"+action.name,action.label,...action.fields.flatMap(field=>["--"+field.name,field.label])
  ]) || [];
  const terms=[title,...actions,skillOrigins[source],row.package?.sourceLabel,row.versionRef,...(row.licenseIds || [])]
    .join(" ").normalize("NFKC").toLowerCase();
  return {...row,discovery:{source,topics,terms}};
}

// A matching handle offers a comparison, never a link or a permission.
// Ambiguity on either side keeps the individual review controls intact.
export function copyPairs(rows){
  const handles=new Map(), pairs=new Map();
  for(const row of rows){
    if(!row.canReviewCopy || row.targets)continue;
    const chat=row.origin==="tutor";
    if(!chat && row.origin!=="classroom")continue;
    const handle=chat?row.native?.id:row.handle;
    if(!handle || row.native?.layer!==(chat?"account":"user"))continue;
    if(!handles.has(handle))handles.set(handle,[]);
    handles.get(handle).push(row);
  }
  for(const group of handles.values()){
    const [a,b]=group;
    if(group.length!==2 || a.origin===b.origin ||
      group.some(row=>row.availability?.[row.origin]!=="available"))continue;
    pairs.set(a.id,b);
    pairs.set(b.id,a);
  }
  return pairs;
}

export function matchesSkill(row,{target,source,purpose,query}){
  const info=row.discovery;
  if(source && info.source!==source || purpose && !info.topics.includes(purpose))return false;
  if(target==="installed"){
    if(row.origin!=="installed")return false;
  }else if(target){
    // Native entries remain discoverable for management even when disabled.
    // Imported packages only appear under engines that currently admit them.
    if(!row.targets?.[target] && row.native?.engine!==target && row.availability?.[target]!=="available")return false;
  }
  return !query || query.trim().normalize("NFKC").toLowerCase().split(/\s+/u).every(term=>info.terms.includes(term));
}
