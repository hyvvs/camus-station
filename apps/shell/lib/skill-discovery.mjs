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
  const terms=[title,skillOrigins[source],row.package?.sourceLabel,row.versionRef,...(row.licenseIds || [])]
    .join(" ").normalize("NFKC").toLowerCase();
  return {...row,discovery:{source,topics,terms}};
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
