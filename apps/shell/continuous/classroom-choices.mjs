// Keep the native slash replacement, caret and surrounding draft intact.
export function insertCommandTopic(inserted,option) {
  if(!option.camusPackage || !option.camusTopic)return inserted;
  const before=inserted.draft.slice(0,inserted.caret);
  const after=inserted.draft.slice(inserted.caret);
  const prefix=before+(/\s$/.test(before)?"":" ")+option.camusTopic;
  return {draft:prefix+after,caret:prefix.length};
}

// One instance per native composer. The command carries only IDs and digests.
// The server matches them against its own tokenizer and owner catalog.
export function classroomChoices() {
  const picks = new Map();
  const names = text => new Set(text.split(/\s+/).filter(t => t.startsWith("/")).map(t => t.slice(1)));
  function prune(text) {
    const present = names(text);
    for (const handle of picks.keys()) if (!present.has(handle)) picks.delete(handle);
  }
  function remember(option) {
    if (option.camusVersion) {
      picks.set(option.name, {id:option.id, versionRef:option.camusVersion});
    } else picks.delete(option.name);
  }
  function forMessage(text) {
    const present = names(text);
    const chosen = Array.from(picks, ([name, pick]) => present.has(name) ? pick : null).filter(Boolean);
    return chosen.length ? {camusSkillChoices:chosen} : {};
  }
  return {prune, remember, forMessage};
}
