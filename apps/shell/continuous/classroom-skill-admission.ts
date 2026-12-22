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

// An activation-specific handle is a reference, never a permission. Only
// named, reviewed instructions enter this request. Native editors stay intact.
const handle = /^cs-[a-z0-9-]{1,28}-[0-9a-f]{20}$/;
type Projection = {id:string; title:string; description:string; body:string; versionRef:string};

export function namedPackages(text:string) {
  return text.split(/\s+/).filter(t=>t.startsWith('/') && handle.test(t.slice(1))).map(t=>t.slice(1));
}

export async function readPackages(owner:string, names:string[], native:LoadedSkill[],
                                   versions?:Map<string,string>): Promise<LoadedSkill[]> {
  const keys = [...new Set(names)].filter(id => !native.some(row=>row.id===id || row.name===id));
  if(!keys.length) return [];
  const key = process.env.CAMUS_CLASSROOM_SKILLS_KEY;
  if(process.env.MERGE_DESKTOP!=='1' || !key || key.length<32 ||
     !process.env.GATEWAY_INSTALLATION_OWNER_SUBJECT ||
     owner!=='user:'+process.env.GATEWAY_INSTALLATION_OWNER_SUBJECT) throw Error('Review your Classroom skills again.');
  const response = await fetch('http://gateway:8000/internal/skills/instructions/classroom', {
    method:'POST', cache:'no-store', redirect:'error', signal:AbortSignal.timeout(6000),
    headers:{'Content-Type':'application/json','X-Camus-Reader':key},
    body:JSON.stringify({owner,ids:keys}),
  });
  if(!response.ok) throw Error('Review your Classroom skills again.');
  const rows:Projection[]=await response.json();
  if(!Array.isArray(rows) || rows.length!==keys.length || keys.some(id=>!rows.some(row=>row.id===id)))
    throw Error('Review your Classroom skills again.');
  const {packageGuidance}=await import('./server/agent-runtime/skills');
  return rows.map(row=>{
    if(!/^sha256:[0-9a-f]{64}$/.test(row.versionRef) || !row.id.endsWith('-'+row.versionRef.slice(7,27)))
      throw Error('Review your Classroom skills again.');
    versions?.set(row.id,row.versionRef);
    return packageGuidance(row);
  });
}

// Keep future steers out of the active turn. Each revision has its own
// virtual path, and the same native message receipts as personal guidance.
export function packageScope(owner:string, enabled:boolean, native:LoadedSkill[]) {
  const first=new Map<string,number>();
  const loaded:LoadedSkill[]=[];
  async function remember(seq:number,text:string) {
    if(!enabled)return;
    const ids=namedPackages(text);
    const fresh=ids.filter(id=>!first.has(id));
    if(fresh.length)loaded.push(...await readPackages(owner,fresh,native));
    for(const id of ids)first.set(id,Math.min(first.get(id)??seq,seq));
  }
  function visible(seq:number) {
    return loaded.filter(row=>(first.get(row.id)??Infinity)<=seq);
  }
  async function live(rows:LoadedSkill[],seq:number) {
    const ids=visible(seq).map(row=>row.id);
    if(ids.some(id=>rows.some(row=>row.id===id || row.name===id)))throw Error('Review your Classroom skills again.');
    const checked:LoadedSkill[]=[];
    for(let i=0;i<ids.length;i+=3)checked.push(...await readPackages(owner,ids.slice(i,i+3),rows));
    return [...rows,...checked];
  }
  return {remember,visible,live};
}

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
  const ids=namedPackages(text);
  try {
    if(ids.length)all.push(...await readPackages(owner,ids,all,versions));
  } catch {return null;}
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
