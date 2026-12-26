"""Run the original Classroom agent harness with the packaged skill guard, offline."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "deploy/desktop"))
from prepare_guided_site import IMAGES

# Append cases to a temporary copy in RAM so we can exercise the original
# private helpers, including the real runSession loop with a fake model.
PROGRAM = """
unset PG_CONTRACT_URL DATABASE_URL
export CI=1
cd /app
mkdir /scratch/app
tar --exclude='./.next' -cf - . | tar -xf - -C /scratch/app
cd /scratch/app
cp -R /original-tests/. tests/
cp -R /input/. .
harness=tests/agent-runtime/runner-skills-registration.test.ts
cat >> "$harness" <<'CASES'

describe("Camus dispatch guard",()=>{
  const method={id:"usk_chosen",ownerId:"owner-1",name:"my-compare",title:"Study",
    description:"One question",content:"Use diagrams",version:1,createdAt:new Date(),updatedAt:new Date()};
  it("binds only owner-visible handles, including multi-select and direct clients",async()=>{
    vi.stubEnv("MERGE_DESKTOP","1");
    try {
      const {admitSkills,personalVersion,recordAdmission}=await import("@/lib/camus-skill-admission");
      const {listSkills}=await import("@/lib/server/agent-runtime/skills");
      const {skillReceipts}=await import("@/lib/camus-skill-receipts");
      const other={...method,id:"usk_second",name:"my-second"};
      mocks.listUserSkills.mockResolvedValue([method,other]);
      const pick={id:method.id,versionRef:personalVersion(method)};
      const prompt="Try /my-compare and /my-second /my-second";
      const chosen=await admitSkills(method.ownerId,prompt,{camusSkillChoices:[pick]});
      expect(chosen).toBeTruthy();
      for(const choice of [[pick,pick], [null], {id:pick.id}, [{...pick,id:"usk_unknown"}]]){
        expect(await admitSkills(method.ownerId,prompt,{camusSkillChoices:choice})).toBeNull();
      }
      expect(await admitSkills(method.ownerId,"ordinary",{camusSkillChoices:[pick]})).toBeNull();
      const session={id:"admit",ownerId:method.ownerId};
      await expect(chosen!.run(()=>recordAdmission({...session,ownerId:"another"},7))).rejects.toThrow("Review");
      const native=await admitSkills(method.ownerId,"Ordinary text",{},other.id);
      const unselected=await admitSkills(method.ownerId,"No methods",{});
      const run=async (seq:number)=>{await Promise.resolve();await recordAdmission(session,seq);};
      await Promise.all([chosen!.run(()=>run(8)),native!.run(()=>run(9)),unselected!.run(()=>run(10))]);
      const all=await listSkills(method.ownerId);
      const restore=(seq:number)=>skillReceipts(method.ownerId,session.id,()=>seq).restore(all);
      expect((await restore(8)).map(s=>s.id).sort()).toEqual([method.id,other.id]);
      expect((await restore(9)).map(s=>s.id)).toEqual([other.id]);
      expect(await restore(10)).toEqual([]);
      for(const edited of [{content:"A new version"},{title:"Another title"},{description:"New"},
          {name:"my-new"},{id:"usk_replaced"}]){
        mocks.listUserSkills.mockResolvedValue([{...method,...edited}]);
        expect(await admitSkills(method.ownerId,prompt,{camusSkillChoices:[pick]})).toBeNull();
      }
      mocks.listUserSkills.mockResolvedValue([]);
      expect(await admitSkills(method.ownerId,prompt,{camusSkillChoices:[pick]})).toBeNull();
    } finally {vi.unstubAllEnvs();}
  });
  for (const change of ["same","withdrawn","disabled","reinstalled"]) {
    it("uses the reviewed package in a disconnected Classroom worker: "+change, async()=>{
      vi.stubEnv("MERGE_DESKTOP","1");
      vi.stubEnv("CAMUS_CLASSROOM_SKILLS_KEY","q".repeat(48));
      vi.stubEnv("GATEWAY_INSTALLATION_OWNER_SUBJECT","local");
      const ownerId="user:local", id="cs-short-study-"+"7".repeat(20);
      const pick={id,versionRef:"sha256:"+"7".repeat(64)};
      let current=true;
      const read=vi.fn(async (url:string, init:RequestInit)=>{
        expect(url).toBe("http://gateway:8000/internal/skills/instructions/classroom");
        expect(JSON.parse(String(init.body))).toEqual({owner:ownerId,ids:[id]});
        expect(new Headers(init.headers).get("x-camus-reader")).toBe("q".repeat(48));
        if(!current && change==="reinstalled")return Response.json([{id:"cs-short-study-"+"8".repeat(20),
          title:"Short study",description:"A prompt",versionRef:"sha256:"+"8".repeat(64),
          body:"Explain using a blue triangle."}]);
        return current?Response.json([{...pick,title:"Short study",description:"A prompt",
          body:"Explain using a blue triangle."}]):new Response("",{status:409});
      });
      vi.stubGlobal("fetch",read);
      try {
        const {admitSkills,recordAdmission,packageScope}=await import("@/lib/camus-skill-admission");
        const seq=71+["same","withdrawn","disabled","reinstalled"].indexOf(change);
        const prompt="Check /"+id, choices={camusSkillChoices:[pick]};
        const events=[{id:seq,ts:1,attempt:0,type:"user_message" as const,data:{text:prompt}}];
        mocks.listUserSkills.mockResolvedValue([]);
        expect(await admitSkills("user:other",prompt,choices)).toBeNull();
        expect(read).not.toHaveBeenCalled();
        expect(await admitSkills(ownerId,prompt,{camusSkillChoices:[{...pick,versionRef:"old"}]})).toBeNull();
        const picked=await admitSkills(ownerId,prompt,choices);
        const meta=makeMeta({ownerId,prompt});
        await picked!.run(()=>recordAdmission(meta,seq));
        const scope=packageScope(ownerId,true,[]);
        await scope.remember(seq,prompt);
        expect(scope.visible(seq-1)).toEqual([]);
        expect(scope.visible(seq)[0].content).toContain("blue triangle");
        if(change==="same"){
          const old={...events[0],id:seq-1,data:{text:"/cs-old-"+"9".repeat(20)}};
          const result=await runToBuildAgent({ownerId,prompt,deliveredUserMessageSeq:seq-1},[old,...events]);
          expect(JSON.stringify(result.promptedWith)).toContain("blue triangle");
          expect(read.mock.calls.length).toBeGreaterThan(4);
          return;
        }
        if(change==="withdrawn" || change==="reinstalled")current=false;
        else vi.stubEnv("CAMUS_CLASSROOM_SKILLS_KEY","");
        expect(await admitSkills(ownerId,prompt,choices)).toBeNull();
        const session=await makeEntryTree();
        const store=makeStore(meta,events);
        mocks.openEntryStorage.mockResolvedValue(session.getStorage());
        mocks.getAgentSessionStore.mockResolvedValue(store);
        mocks.buildAgent.mockClear();
        await runSession({running:new Map(),shuttingDown:false},meta);
        expect(mocks.buildAgent).not.toHaveBeenCalled();
        expect(store.finishSession).toHaveBeenCalledWith(SESSION_ID,WORKER_ID,
          expect.objectContaining({status:"failed",error:expect.stringContaining("Review")}));
      } finally {vi.unstubAllEnvs();vi.unstubAllGlobals();}
    });
  }
  for (const change of ["same","edited","removed","recreated"]) {
    it("checks a disconnected message before its first agent is built: "+change, async()=>{
      vi.stubEnv("MERGE_DESKTOP","1");
      try {
        const {admitSkills,personalVersion,recordAdmission}=await import("@/lib/camus-skill-admission");
        const seq=31+["same","edited","removed","recreated"].indexOf(change);
        const prompt="Check /my-compare";
        const events=[{id:seq,ts:1,attempt:0,type:"user_message" as const,data:{text:prompt}}];
        mocks.listUserSkills.mockResolvedValue([method]);
        const picked=await admitSkills(method.ownerId,prompt,{camusSkillChoices:[
          {id:method.id,versionRef:personalVersion(method)}]});
        const meta=makeMeta({prompt});
        await picked!.run(()=>recordAdmission(meta,seq));
        if(change==="same"){
          const result=await runToBuildAgent({prompt},events);
          expect(JSON.stringify(result.promptedWith)).toContain("Use diagrams");
          return;
        }
        mocks.listUserSkills.mockResolvedValue(change==="removed"?[]:
          [{...method,...(change==="edited"?{content:"Edit after submit"}:{id:"usk_new"})}]);
        const session=await makeEntryTree();
        const store=makeStore(meta,events);
        mocks.openEntryStorage.mockResolvedValue(session.getStorage());
        mocks.getAgentSessionStore.mockResolvedValue(store);
        mocks.buildAgent.mockClear();
        await runSession({running:new Map(),shuttingDown:false},meta);
        expect(mocks.buildAgent).not.toHaveBeenCalled();
        expect(store.finishSession).toHaveBeenCalledWith(SESSION_ID,WORKER_ID,
          expect.objectContaining({status:"failed",error:expect.stringContaining("Review it in Skills")}));
      } finally {vi.unstubAllEnvs();}
    });
  }
  it("uses only consumed references, including earlier turns and element selections",async()=>{
    const {guardSessionSources}=await import("@/lib/camus-skill-guard");
    const lookup=vi.fn(async (_owner:string,ids:string[])=>ids.includes("later"));
    const lease=guardSessionSources(method.ownerId,"start",lookup);
    lease.remember(8,{courseRefs:[{stageId:"later"}]});
    lease.remember(2,{elementRefs:[{stageId:"first"},{stageId:"first"}]});
    await lease.check(5);
    expect(lookup).toHaveBeenLastCalledWith(method.ownerId,["start","first"]);
    await expect(lease.check(8)).rejects.toThrow("Guide or Reader");
    await expect(lease.check(15)).rejects.toThrow("Guide or Reader");
    lookup.mockRejectedValueOnce(Error("private connection"));
    await expect(lease.check(2)).rejects.toThrow("could not verify");
  });
  for (const change of ["bound","offline","both"]) {
    it("rechecks the course and method on a disconnected lease: "+change, async()=>{
      vi.stubEnv("MERGE_DESKTOP","1");
      const source=await import("@/lib/camus-source-course-admission");
      const check=vi.spyOn(source,"savedPassage");
      try {
        const {admitSkills,recordAdmission}=await import("@/lib/camus-skill-admission");
        const seq=41+["bound","offline","both"].indexOf(change);
        const prompt="Check /my-compare";
        const events=[{id:seq,ts:1,attempt:0,type:"user_message" as const,data:{text:prompt}}];
        mocks.listUserSkills.mockResolvedValue([method]);
        const admission=await admitSkills(method.ownerId,prompt,{});
        const meta=makeMeta({prompt,attempt:2});
        await admission!.run(()=>recordAdmission(meta,seq));
        if(change==="offline")check.mockRejectedValue(Error("private storage"));
        else check.mockResolvedValue(true);
        if(change==="both")mocks.listUserSkills.mockResolvedValue([]);
        const session=await makeEntryTree();
        const store=makeStore(meta,events);
        mocks.openEntryStorage.mockResolvedValue(session.getStorage());
        mocks.getAgentSessionStore.mockResolvedValue(store);
        mocks.buildAgent.mockClear();
        await runSession({running:new Map(),shuttingDown:false},meta);
        expect(mocks.buildAgent).not.toHaveBeenCalled();
        const error=change==="both"?"Review it in Skills":change==="offline"?"could not verify":"Guide or Reader";
        expect(store.finishSession).toHaveBeenCalledWith(SESSION_ID,WORKER_ID,
          expect.objectContaining({status:"failed",error:expect.stringContaining(error)}));
        if(change!=="both")expect(check).toHaveBeenCalledWith(meta.ownerId,[meta.stageId]);
      } finally {check.mockRestore();vi.unstubAllEnvs();}
    });
  }
  for (const change of ["cancel","replaced","late","closed"]) {
    it("blocks calls or late results after "+change, async()=>{
      vi.stubEnv("MERGE_DESKTOP","1");
      const source=await import("@/lib/camus-source-course-admission");
      const check=vi.spyOn(source,"savedPassage").mockResolvedValue(false);
      try {
        const meta=makeMeta({prompt:"Ordinary course"});
        const session=await makeEntryTree();
        const store=makeStore(meta);
        mocks.openEntryStorage.mockResolvedValue(session.getStorage());
        mocks.getAgentSessionStore.mockResolvedValue(store);
        mocks.listUserSkills.mockResolvedValue([method]);
        let checked=false, read!:()=>Promise<unknown>;
        mocks.buildAgent.mockImplementation((options:BuildAgentOptions)=>{
          const agent=makeFakeAgent(()=>{});
          agent.prompt=async()=>{
            read=()=>options.tools.find(tool=>tool.name==="read")!.execute(
              "read-study",{path:"/__openmaic_user_skills__/usk_chosen/SKILL.md"});
            if(change==="closed") { checked=true; return; }
            if(change==="replaced")store.getSession.mockResolvedValue({...meta,lease:{workerId:"other"}});
            else {
              if(change==="late")store.getCancelRequestedAt.mockResolvedValueOnce(null);
              store.getCancelRequestedAt.mockResolvedValue(17 as never);
            }
            await expect(read()).rejects.toThrow();
            await expect(options.streamFn({} as Parameters<StreamFn>[0],
              {systemPrompt:options.systemPrompt,messages:[]})).rejects.toThrow();
            checked=true;
          };
          return agent;
        });
        await runSession({running:new Map(),shuttingDown:false},meta);
        expect(checked).toBe(true);
        if(change==="closed")await expect(read()).rejects.toThrow("ended");
        if(change==="replaced")expect(store.finishSession).not.toHaveBeenCalled();
        if(change==="cancel"||change==="late")expect(store.finishSession).toHaveBeenCalledWith(
          SESSION_ID,WORKER_ID,expect.objectContaining({status:"cancelled",consumeCancelRequestedAt:17}));
      } finally {check.mockRestore();vi.unstubAllEnvs();}
    });
  }
  for (const change of ["current","replaced","revoked","cancelled","restricted"]) {
    it("revalidates the separate summary worker before sending history: "+change, async()=>{
      vi.stubEnv("MERGE_DESKTOP","1");
      const source=await import("@/lib/camus-source-course-admission");
      const compaction=await import("@/lib/server/agent-runtime/compaction");
      const factory=vi.spyOn(compaction,"createAgentCompactionRuntime");
      const check=vi.spyOn(source,"savedPassage").mockResolvedValue(false);
      try {
        const send=vi.fn();
        mocks.createCallLlmStreamFn.mockReturnValue(send);
        mocks.listUserSkills.mockResolvedValue([method]);
        let checked=false;
        const meta=makeMeta({prompt:"/my-compare Study"});
        const session=await makeEntryTree();
        const store=makeStore(meta);
        mocks.openEntryStorage.mockResolvedValue(session.getStorage());
        mocks.getAgentSessionStore.mockResolvedValue(store);
        mocks.buildAgent.mockImplementation((options:BuildAgentOptions)=>{
          const agent=makeFakeAgent(()=>{});
          agent.prompt=async()=>{
            await options.transformContext!([]);
            const worker=factory.mock.calls.at(-1)![0].streamFn;
            if(change==="restricted")check.mockResolvedValue(true);
            if(change==="revoked")mocks.listUserSkills.mockResolvedValue([]);
            if(change==="replaced")store.getSession.mockResolvedValue(null);
            if(change==="cancelled")store.getCancelRequestedAt.mockResolvedValue(17 as never);
            const call=()=>worker({} as Parameters<StreamFn>[0],{messages:[]});
            if(change==="current"){
              await call();
              expect(send).toHaveBeenCalledTimes(1);
            } else {
              await expect(call()).rejects.toThrow();
              expect(send).not.toHaveBeenCalled();
            }
            checked=true;
          };
          return agent;
        });
        await runSession({running:new Map(),shuttingDown:false},meta);
        expect(checked).toBe(true);
        if(change==="replaced")expect(store.finishSession).not.toHaveBeenCalled();
        else expect(store.finishSession).toHaveBeenCalledWith(SESSION_ID,WORKER_ID,
          expect.objectContaining({status:change==="cancelled"?"cancelled":"succeeded"}));
      } finally {factory.mockRestore(); check.mockRestore(); vi.unstubAllEnvs();}
    });
  }
  it("rechecks attached course restrictions at stream and tool boundaries",async()=>{
    vi.stubEnv("MERGE_DESKTOP","1");
    const source=await import("@/lib/camus-source-course-admission");
    const check=vi.spyOn(source,"savedPassage").mockResolvedValue(false);
    try {
      mocks.listUserSkills.mockResolvedValue([method]);
      let checked=false;
      await runToBuildAgent({prompt:"Ordinary course"},[],[],async (options)=>{
        check.mockResolvedValue(true);
        await expect(options.transformContext!([])).rejects.toThrow("Guide or Reader");
        await expect(options.tools.find(tool=>tool.name==="read")!.execute(
          "read-study",{path:"/__openmaic_user_skills__/usk_chosen/SKILL.md"})).rejects.toThrow("Guide or Reader");
        await expect(options.streamFn({} as Parameters<StreamFn>[0],
          {systemPrompt:options.systemPrompt,messages:[]})).rejects.toThrow("Guide or Reader");
        checked=true;
      });
      expect(checked).toBe(true);
    } finally {check.mockRestore();vi.unstubAllEnvs();}
  });
  it("creates an owner skill without activating it and checks edits in the next conversation",async()=>{
    const db=await import("@/lib/server/agent-runtime/user-skills");
    const saved={id:"usk_created",name:"my-compare-method",title:"Compare two ideas",
      description:"Check two claims.",content:"Check the evidence first.",
      ownerId:"owner-1",version:1,createdAt:new Date(),updatedAt:new Date()};
    const create=vi.spyOn(db,"createUserSkill").mockResolvedValue(saved);
    let consumed=false;
    try {
      await runToBuildAgent({prompt:"Save this method"},[],[],async options=>{
        const tool=options.tools.find(item=>item.name==="create_skill")!;
        const result=await tool.execute("save",{name:saved.name,title:saved.title,
          description:saved.description,instructions:saved.content});
        expect(result.details).toMatchObject({name:saved.name,skillId:saved.id,source:"user"});
        expect(create).toHaveBeenCalledWith("owner-1",{name:saved.name,title:saved.title,
          description:saved.description,content:saved.content});
        expect(options.systemPrompt).not.toContain(saved.id);
        expect(options.systemPrompt).not.toContain(saved.content);
      });
      mocks.findUserSkillByRef.mockResolvedValue(saved);
      mocks.listUserSkills.mockResolvedValue([saved]);
      await runToBuildAgent({prompt:"Try it",skillId:saved.id},[],[],async options=>{
        const tool=options.tools.find(item=>item.name==="read")!;
        expect(await tool.execute("read",{path:"/__openmaic_user_skills__/usk_created/SKILL.md"})).toBeDefined();
        mocks.listUserSkills.mockResolvedValue([{...saved,content:"Revised instructions",version:2}]);
        await expect(options.transformContext!([])).rejects.toThrow("Review it in Skills");
        consumed=true;
      });
      expect(consumed).toBe(true);
    } finally { create.mockRestore(); }
  });
  it("checks original instructions after a worker takeover, with fresh choices on a later message", async()=>{
    vi.stubEnv("MERGE_DESKTOP","1");
    try {
      const first={id:"usk_saved",ownerId:"owner-1",name:"my-method",title:"Study",
        description:"Study questions",content:"Use diagrams",version:1,
        createdAt:new Date(),updatedAt:new Date()};
      const prompt="/my-method Start";
      const events=[{id:1,ts:1,attempt:0,type:"user_message" as const,data:{text:prompt}}];
      const choose=(skill:typeof first)=>{
        mocks.listUserSkills.mockResolvedValue([skill]);
        mocks.findUserSkillByRef.mockResolvedValue(skill);
      };
      choose(first);
      await runToBuildAgent({prompt,skillId:first.id},events);
      await runToBuildAgent({prompt,skillId:first.id,attempt:2},events);
      choose({...first,version:2,content:"Use flashcards"});
      const meta=makeMeta({prompt,skillId:first.id,attempt:3,claimReason:"orphaned"});
      const session=await makeEntryTree();
      const store=makeStore(meta,events);
      mocks.openEntryStorage.mockResolvedValue(session.getStorage());
      mocks.getAgentSessionStore.mockResolvedValue(store);
      mocks.buildAgent.mockClear();
      await runSession({running:new Map(),shuttingDown:false},meta);
      expect(mocks.buildAgent).not.toHaveBeenCalled();
      expect(store.finishSession).toHaveBeenCalledWith(SESSION_ID,WORKER_ID,
        expect.objectContaining({status:"failed",error:expect.stringContaining("Review it in Skills")}));
      await runToBuildAgent({prompt,skillId:first.id,attempt:4},[{...events[0],id:5}]);
    } finally { vi.unstubAllEnvs(); }
  });
  for (const change of ["edited","removed","replacement"]) {
    it("refuses a " + change + " personal method before dispatch and tools",async()=>{
      const skill = {id:"usk_study",ownerId:"owner-1",name:"my-method",title:"Study",
        description:"Study questions",content:"Use diagrams",version:1,
        createdAt:new Date(),updatedAt:new Date()};
      mocks.listUserSkills.mockResolvedValue([skill]);
      mocks.findUserSkillByRef.mockResolvedValue(skill);
      let checked=false;
      await runToBuildAgent({prompt:"/my-method Start",skillId:skill.id},[],[],async (options)=>{
        const read = ()=>options.tools.find(tool=>tool.name==="read")!.execute(
          "read-study",{path:"/__openmaic_user_skills__/usk_study/SKILL.md"});
        expect(await read()).toBeDefined();
        mocks.listUserSkills.mockResolvedValue(change==="removed"?[]:
          [{...skill,...(change==="edited"?{content:"different",version:2}:{id:"usk_new"})}]);
        await expect(options.transformContext!([])).rejects.toThrow("Review it in Skills");
        await expect(read()).rejects.toThrow("Review it in Skills");
        await expect(options.streamFn({} as Parameters<StreamFn>[0],
          {systemPrompt:options.systemPrompt,messages:[]})).rejects.toThrow("Review it in Skills");
        checked=true;
      });
      expect(checked).toBe(true);
    });
  }
});
CASES
node node_modules/vitest/vitest.mjs run --maxWorkers=2 "$harness"
"""


def main():
    scratch = ROOT / ".phase0-artifacts"
    if sys.platform == "win32" and shutil.disk_usage("C:/").free < 12 * 2**30:
        raise RuntimeError("Insufficient Docker disk reserve")
    with tempfile.TemporaryDirectory(dir=scratch) as work:
        source = Path(work) / "camus-classroom-identity-lease"
        subprocess.run(["node", "apps/shell/scripts/prepare-classroom-identity.cjs",
                        "--out", str(source), "--source-course"], cwd=ROOT, check=True,
                       env=dict(os.environ, TEMP=work, TMP=work, TMPDIR=work),
                       stdout=subprocess.DEVNULL, timeout=60)
        subprocess.run(["docker", "run", "--rm", "--label", "com.docker.compose.project=camus-classroom-lease", "--network=none", "--pull=never",
                        "--read-only", "--log-driver=none", "--memory=12g", "--memory-swap=12g",
                        "--cpus=6", "--tmpfs", "/tmp:exec,size=1024m", "--tmpfs", "/scratch:exec,size=8g",
                        "-v", str(source / "overlay") + ":/input:ro",
                        "-v", str(ROOT / "upstream/openmaic/tests") + ":/original-tests:ro",
                        "--entrypoint", "sh", IMAGES["classroom"], "-ec", PROGRAM],
                       cwd=ROOT, check=True, timeout=240)


if __name__ == "__main__":
    main()
