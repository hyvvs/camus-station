// The native reducer owns these arrays. Never key a decision by handle alone
// (two drafts can approve different edits). Native preferences stay string[].
const decisions = new WeakMap();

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

export function skillTurnCommand(command, selected) {
  const choices = decisions.get(selected);
  if (!choices?.length) return command;
  return {...command, config: {...command.config, _camus_skill_choices: choices}};
}
