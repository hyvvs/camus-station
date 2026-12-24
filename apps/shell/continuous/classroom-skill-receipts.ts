import { createHash } from 'node:crypto';
import { mkdir, readFile, readdir, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import type { LoadedSkill } from './server/agent-runtime/skills';

function hash(...values: unknown[]) {
  return createHash('sha256').update(JSON.stringify(values)).digest('hex');
}

function fingerprint(skill: LoadedSkill) {
  return hash(skill.id, skill.name, skill.title, skill.description, skill.content,
    skill.filePath, skill.virtualFileContent);
}

const attemptId = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/;
function sendPaths(owner:string,token:string) {
  const key=hash("skill-send",owner,token);
  const dir=join(process.cwd(),"data",".camus-skill-jobs",key);
  return {key,dir,claim:join(dir,hash(key,"claim")),receipt:join(dir,hash(key,"accepted"))};
}

// Look up an existing receipt only. Never claim, authorize or repeat a send.
// The supplied list is already scoped to visible sessions of the current owner.
export async function locateSkillSend(owner:string,token:string,sessions:readonly {id:string}[]) {
  const uncertain={state:"unconfirmed"} as const;
  if(!attemptId.test(token))return uncertain;
  const {key,claim,receipt}=sendPaths(owner,token);
  let request;
  try { request=await readFile(claim,"utf8"); }
  catch(error){
    return (error as NodeJS.ErrnoException).code==="ENOENT" ? {state:"missing"} as const : uncertain;
  }
  if(!/^[a-f0-9]{64}$/.test(request))return uncertain;
  try {
    const saved=await readFile(receipt,"utf8");
    const match=sessions.find(session=>hash(key,request,session.id)===saved);
    return match ? {state:"accepted",id:match.id} as const : uncertain;
  }catch{return uncertain;}
}

// Same private volume and digest-only receipt format as worker decisions.
// The claim precedes every side effect. A crash without a completion receipt
// leaves the attempt uncertain, never permission to enqueue it twice.
export async function claimSkillSend(owner:string, destination:string | null, body:object) {
  const token=Reflect.get(body,"camusAttempt");
  if(token===undefined)return {kind:"start",complete:async (_id:string)=>{}} as const;
  const uncertain={kind:"uncertain"} as const;
  if(typeof token!=="string" || !attemptId.test(token))return uncertain;
  const {key,dir,receipt,claim}=sendPaths(owner,token);
  const request=hash(key,"request",destination,body);
  const digest=(id:string)=>hash(key,request,id);
  try{
    await mkdir(dir,{recursive:true,mode:0o700});
    try{
      await writeFile(claim,request,{flag:"wx",mode:0o600});
    }catch(error){
      if((error as NodeJS.ErrnoException).code!=="EEXIST" || await readFile(claim,"utf8")!==request)return uncertain;
      const saved=await readFile(receipt,"utf8");
      return {kind:"accepted",matches:(id:string)=>digest(id)===saved} as const;
    }
  }catch{return uncertain;}
  return {kind:"start",complete:async (id:string)=>{
    // Never let a receipt write failure roll back an accepted native message.
    // The exclusive claim still prevents a replay.
    try{await writeFile(receipt,digest(id),{flag:"wx",mode:0o600});}catch{}
  }} as const;
}

const changed = 'A personal skill changed. Review it in Skills before continuing.';

// Attempts change on takeover. The durable user message stays the same.
// Only opaque hashes live in the private Classroom volume, outside public/.
export function skillReceipts(owner: string, session: string, sequence: () => number) {
  const directory = () => join(process.cwd(), 'data', '.camus-skill-jobs', hash(owner, session, sequence()));
  return {
    async restore(available: LoadedSkill[]) {
      const dir = directory();
      let keys: string[];
      try {
        keys = await readdir(dir);
      } catch (error) {
        if ((error as NodeJS.ErrnoException).code === 'ENOENT') return [];
        throw error;
      }
      const restored: LoadedSkill[] = [];
      for (const key of keys) {
        const matches = available.filter(skill => skill.source === 'user' && hash(skill.id) === key);
        if (matches.length !== 1 || await readFile(join(dir, key), 'utf8') !== fingerprint(matches[0])) {
          throw new Error(changed);
        }
        restored.push(matches[0]);
      }
      return restored;
    },
    async record(skills: LoadedSkill[]) {
      if (!skills.length) return;
      const dir = directory();
      await mkdir(dir, {recursive: true, mode: 0o700});
      for (const skill of skills) {
        const path = join(dir, hash(skill.id));
        const digest = fingerprint(skill);
        try {
          await writeFile(path, digest, {flag: 'wx', mode: 0o600});
        } catch (error) {
          if ((error as NodeJS.ErrnoException).code !== 'EEXIST') throw error;
          if (await readFile(path, 'utf8') !== digest) throw new Error(changed);
        }
      }
    },
  };
}
