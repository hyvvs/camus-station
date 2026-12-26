import { AsyncLocalStorage } from 'node:async_hooks';
import { createHash } from 'node:crypto';
import { mkdir, readFile, readdir, unlink, writeFile } from 'node:fs/promises';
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

// The native session and message IDs are generated inside the original
// transaction. A file written by the hook is only a candidate, never proof
// of delivery. It must match a committed row visible to the same owner.
type EventReader = {
  readEventsAfter:(id:string,after:number,limit:number)=>Promise<readonly {id:number;type:string;data:unknown}[]>;
};
type RecoveryStore = EventReader & {listSessionsByOwner:(owner:string)=>Promise<readonly {id:string}[]>};
type Candidate = (session:{ownerId:string;id:string},message?:string)=>Promise<void>;
const contextKey=Symbol.for("camus.classroom.delivery");
const shared=globalThis as typeof globalThis & {[contextKey]?:AsyncLocalStorage<Candidate>};
const current=shared[contextKey]??=new AsyncLocalStorage<Candidate>();

export async function recordSkillCommit(session:{ownerId:string;id:string},message?:string){
  await current.getStore()?.(session,message);
}

async function resolveCommit(key:string,dir:string,request:string,sessions:readonly {id:string}[],reader:EventReader){
  const marker=await readFile(join(dir,hash(key,request,"candidate")),"utf8");
  const created=sessions.find(row=>hash(key,request,"created",row.id)===marker);
  if(created)return created.id;
  const posted=sessions.find(row=>hash(key,request,"posted",row.id)===marker);
  if(!posted)return;
  const target=await readFile(join(dir,hash(key,request,"message")),"utf8");
  let after=0;
  // Only a missing final receipt needs this read. Page through the matching
  // conversation and compare a random native request ID, never prompt text.
  for(;;){
    const events=await reader.readEventsAfter(posted.id,after,64);
    for(const event of events){
      if(event.type!=="user_message" || !event.data || typeof event.data!=="object")continue;
      const id=Reflect.get(event.data,"clientRequestId");
      if(typeof id==="string" && id && hash(key,request,posted.id,id)===target)return posted.id;
    }
    const last=events.at(-1)?.id;
    if(events.length<64 || !last || last<=after)return;
    after=last;
  }
}

// A new guarded attempt has a single-use ticket until its first possible
// write. A missing, legacy, incomplete or already consumed ticket proves
// nothing. Do not infer safety from a timeout or an empty session list.
function ticket(key:string,dir:string,request:string){
  const ready=join(dir,hash(key,"ready"));
  const started=join(dir,hash(key,"started"));
  const value=hash(key,request,"guarded");
  return {
    create:()=>writeFile(ready,value,{flag:"wx",mode:0o600}),
    async available(){
      if(await readFile(ready,"utf8").catch(()=>"")!==value)return false;
      try{await readFile(started);return false;}
      catch(error){return (error as NodeJS.ErrnoException).code==="ENOENT";}
    },
    async consume(){
      // Concurrent renames can all succeed on Windows. CREATE_NEW / O_EXCL
      // admits one writer even if every contender read the ticket earlier.
      await writeFile(started,value,{flag:"wx",mode:0o600});
      await unlink(ready);
    },
  };
}

// Look up an existing receipt only. Never claim, authorize or repeat a send.
// The supplied list is already scoped to visible sessions of the current owner.
export async function locateSkillSend(owner:string,token:string,sessions:readonly {id:string}[],reader?:EventReader) {
  const uncertain={state:"unconfirmed"} as const;
  if(!attemptId.test(token))return uncertain;
  const {key,dir,claim,receipt}=sendPaths(owner,token);
  let request;
  try { request=await readFile(claim,"utf8"); }
  catch(error){
    return (error as NodeJS.ErrnoException).code==="ENOENT" ? {state:"missing"} as const : uncertain;
  }
  if(!/^[a-f0-9]{64}$/.test(request))return uncertain;
  try {
    const saved=await readFile(receipt,"utf8");
    const match=sessions.find(session=>hash(key,request,session.id)===saved);
    if(match)return {state:"accepted",id:match.id} as const;
  }catch{}
  if(reader){
    if(await ticket(key,dir,request).available())return {state:"retryable"} as const;
    try{
      const id=await resolveCommit(key,dir,request,sessions,reader);
      if(id)return {state:"accepted",id} as const;
    }catch{}
  }
  return uncertain;
}

// Same private volume and digest-only receipt format as worker decisions.
// Only a freshly authorized, byte-identical retry can race for a ticket.
// The winner consumes it before binding materials or entering the native
// transaction. Beyond that point only a durable receipt can confirm a send.
export async function claimSkillSend(owner:string, destination:string | null, body:object,store?:RecoveryStore,guarded=false) {
  const token=Reflect.get(body,"camusAttempt");
  if(token===undefined)return {kind:"start",run:<T>(fn:()=>T)=>fn(),complete:async (_id:string)=>{}} as const;
  const uncertain={kind:"uncertain"} as const;
  if(typeof token!=="string" || !attemptId.test(token))return uncertain;
  const {key,dir,receipt,claim}=sendPaths(owner,token);
  const request=hash(key,"request",destination,body);
  const digest=(id:string)=>hash(key,request,id);
  const gate=ticket(key,dir,request);
  try{
    await mkdir(dir,{recursive:true,mode:0o700});
    try{
      await writeFile(claim,request,{flag:"wx",mode:0o600});
      if(guarded)await gate.create();
    }catch(error){
      if((error as NodeJS.ErrnoException).code!=="EEXIST" || await readFile(claim,"utf8")!==request)return uncertain;
      const saved=await readFile(receipt,"utf8").catch(()=>"");
      if(/^[a-f0-9]{64}$/.test(saved))return {kind:"accepted",matches:(id:string)=>digest(id)===saved} as const;
      if(!guarded || !store || !await gate.available()){
        if(store){
          const id=await resolveCommit(key,dir,request,await store.listSessionsByOwner(owner),store);
          if(id)return {kind:"accepted",matches:(other:string)=>other===id} as const;
        }
        return uncertain;
      }
    }
  }catch{return uncertain;}
  const expectsPost=destination!==null || ["materialIds","courseRefs"].some(field=>{
    const refs=Reflect.get(body,field);
    return Array.isArray(refs) && refs.length>0;
  });
  const candidate:Candidate=async(session,message)=>{
    if(session.ownerId!==owner || (destination!==null && session.id!==destination))return;
    if(Boolean(message)!==expectsPost)return;
    const save=(name:string,value:string)=>writeFile(join(dir,hash(key,request,name)),value,{flag:"wx",mode:0o600});
    try{
      if(message)await save("message",hash(key,request,session.id,message));
      await save("candidate",hash(key,request,message?"posted":"created",session.id));
    }catch{
      // The final receipt can still confirm a successful send. If both writes
      // fail, the claim remains exclusive and the UI reports uncertainty.
    }
  };
  let started=!guarded;
  return {kind:"start",run:async <T>(fn:()=>T)=>{
    if(!started){
      // Atomic across requests, server processes and restarts. A single
      // request can span creation, binding and the first native message.
      await gate.consume();
      started=true;
    }
    return current.run(candidate,fn);
  },complete:async (id:string)=>{
    if(!started)return;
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
