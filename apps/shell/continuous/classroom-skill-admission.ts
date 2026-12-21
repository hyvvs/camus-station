import { AsyncLocalStorage } from 'node:async_hooks';
import { createHash } from 'node:crypto';
import type { LoadedSkill } from './server/agent-runtime/skills';
import { skillReceipts } from './camus-skill-receipts';

type Personal = { id: string; name: string; title: string; description: string; content: string };
type Admission = { owner: string; skills: LoadedSkill[] };
const contextKey = Symbol.for('camus.classroom.skill.admission');
const shared = globalThis as typeof globalThis & { [contextKey]?: AsyncLocalStorage<Admission> };
// Next route bundles can share the long-lived session store across module copies.
const current = shared[contextKey] ??= new AsyncLocalStorage<Admission>();

// Same canonical bytes as gateway.personal_skills.fingerprint (ensure_ascii).
export function personalVersion(skill: Personal) {
  const values = [skill.name];
  if (skill.title && skill.title !== skill.name) values.push(skill.title);
  values.push(skill.description, skill.content.trim());
  const encoded = JSON.stringify(values).replace(/[\x7f-\uffff]/g,
    c => '\\u' + c.charCodeAt(0).toString(16).padStart(4,'0'));
  return 'sha256:' + createHash('sha256').update(encoded).digest('hex');
}

export async function admitSkills(owner: string, text: string, body: object, explicit?: string) {
  const picks: unknown = Reflect.get(body, 'camusSkillChoices');
  const inactive = { run: <T>(action: () => T) => action() };
  if (process.env.MERGE_DESKTOP !== '1' || (!picks && !explicit && !text.includes('/'))) return inactive;
  if (picks !== undefined && !Array.isArray(picks)) return null;
  const { listSkills, skillsNamedInText } = await import('./server/agent-runtime/skills');
  const versions = new Map<string,string>();
  const all = await listSkills(owner, row => versions.set(row.id, personalVersion(row)));
  const selected = new Map<string, LoadedSkill>();
  for (const skill of skillsNamedInText(text, all)) {
    if (skill.source === 'user') selected.set(skill.id, skill);
  }
  // Submitted hashes only narrow the current owner's native choices. Never
  // activate a skill just because a client included some extra metadata.
  const seen = new Set<string>();
  for (const pick of picks ?? []) {
    if (!pick || typeof pick.id !== 'string' || seen.has(pick.id) || !selected.has(pick.id) ||
        typeof pick.versionRef !== 'string' || versions.get(pick.id) !== pick.versionRef) return null;
    seen.add(pick.id);
  }
  const forced = all.find(skill => skill.id === explicit && skill.source === 'user');
  if (forced) selected.set(forced.id, forced);
  if (!selected.size) return inactive;
  const admission = {owner, skills:[...selected.values()]};
  return {run: <T>(action: () => T) => current.run(admission, action)};
}

// The store invokes these hooks with its real owner, session and message
// sequence before commit. No prompt, picker data or version goes in the log.
export async function recordAdmission(session: {ownerId: string; id: string}, seq: number) {
  const decision = current.getStore();
  if (!decision) return;
  if (decision.owner !== session.ownerId) throw new Error('Review your Classroom skills again.');
  await skillReceipts(session.ownerId, session.id, () => seq).record(decision.skills);
}
