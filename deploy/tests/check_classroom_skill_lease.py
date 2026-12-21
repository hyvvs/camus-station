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
        subprocess.run(["docker", "run", "--rm", "--network=none", "--pull=never",
                        "--read-only", "--log-driver=none", "--memory=12g", "--memory-swap=12g",
                        "--cpus=6", "--tmpfs", "/tmp:exec,size=1024m", "--tmpfs", "/scratch:exec,size=8g",
                        "-v", str(source / "overlay") + ":/input:ro",
                        "-v", str(ROOT / "upstream/openmaic/tests") + ":/original-tests:ro",
                        "--entrypoint", "sh", IMAGES["classroom"], "-ec", PROGRAM],
                       cwd=ROOT, check=True, timeout=240)


if __name__ == "__main__":
    main()
