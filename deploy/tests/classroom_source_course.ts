import { PGlite } from '@electric-sql/pglite';
import { sourceHost } from './source-course';
import { configureGenerationRunHooks } from '@/lib/server/generation-run-hooks';
import { readFileSync } from 'node:fs';

it('runs the bounded native planner and a normal course in one worker', async () => {
  const db = new PGlite();
  const query = async (sql: string, values?: unknown[]) => {
    const r = values?.length ? await db.query(sql, values) : (await db.exec(sql)).at(-1)!;
    return { ...r, rowCount: r.affectedRows || r.rows.length };
  };
  const connection = {query, release() {}, on() {}, off() {}};
  const pool = {query, async connect() {return connection;}, on() {}, async end() {}} as unknown as Pool;
  try {
    const url = 'postgres://localhost:1/camus_offline';
    process.env.DATABASE_URL = url;
    process.env.ASSET_S3_BUCKET = '';
    resetGenerationRunSchemaForTests();
    await getServerPersistenceProvider(url, () => pool);
    const documents = createOwnerBoundDocumentStore({
      pool, ownerId: OWNER, validateScene: validateAppScene, validateStage: validateAppStage,
    });
    const plan = JSON.parse(readFileSync(process.env.CAMUS_TEST_PLAN!,'utf8'));
    const calls: string[] = [];
    let denied = '';
    const stalled = gate(), wake = gate();
    let racing = false;
    const original = fakeServices({research:async()=>null});
    const ticket = 'e'.repeat(64);
    const host = sourceHost(original.services, async (lease, step) => {
      expect(lease.owner).toBe(OWNER);
      expect(lease.ticket).toBe(ticket);
      calls.push(step);
      if (step === denied) throw Error('revoked');
      if (racing && step === 'actions' && calls.filter(s=>s==='actions').length === 2) {
        stalled.release();
        await wake.promise;
      }
      return plan;
    });
    configureGenerationRunHooks(host.hooks);
    const limits = {maxActiveRunsPerOwner:4,maxWaitingRunsPerOwner:3};
    const input = runInput({outlineReview:'auto',learnerProfile:undefined,requirement:'Camus passage study'});
    const guarded = async () => {
      const row = await createGenerationRun(OWNER,input,{...limits,authorize: async (tx,runId)=>{
        const decision = await host.hooks.authorizeStart!({ownerId:OWNER,input,runId,tx,
          request:new Request('http://localhost',{headers:{'x-camus-course':ticket}})} as never);
        if (!decision.allow) throw Error('refused');
        return decision.attributes;
      }});
      const next = await claim(row.id);
      const opts = {services:host.services,signal:new AbortController().signal};
      const execution = executeGenerationRun(next!,opts);
      if (racing) {
        await Promise.race([stalled.promise,execution.then(()=>{throw Error('worker finished early');})]);
        const replacement = (await takeOver(row.id))!;
        expect(replacement.lease.generation).toBe(next!.lease.generation+1);
        expect(await executeGenerationRun(replacement,opts)).toBe('completed');
        const prior = await readGenerationRun(row.id,OWNER);
        const snapshot = await documents.loadDocument(prior!.stageId!);
        wake.release();
        expect(await execution).toBe('interrupted');
        await expect(commitGenerationRun(next!.lease,{events:[]})).rejects.toBeInstanceOf(GenerationRunLeaseLostError);
        expect(await documents.loadDocument(prior!.stageId!)).toEqual(snapshot);
        expect(snapshot?.scenes.map(scene=>scene.content)).toEqual(plan.chapters.map((c:any)=>c.content));
      } else await execution;
      return (await readGenerationRun(row.id, OWNER))!;
    };
    const saved = await guarded();
    expect(saved).toMatchObject({state:'completed',error:null});
    expect(saved.agents?.agents.map(agent=>agent.id)).toEqual(['camus-guide','camus-reader']);
    const document = await documents.loadDocument(saved.stageId!);
    expect(document?.outline?.generationComplete).toBe(true);
    expect(document?.scenes.map(scene=>scene.content)).toEqual(plan.chapters.map((c:any)=>c.content));
    expect(document?.scenes[0].actions).toEqual([{type:'spotlight',id:'focus-camus-passage-1',elementId:'passage-1'}]);
    expect(document?.scenes[1].actions).toEqual([]);
    expect(calls).toEqual(expect.arrayContaining(['start','claim','research','outline','agents','content','actions','narration']));
    expect(original.calls.outline).toHaveLength(0);
    calls.length = 0;
    racing = true;
    expect((await guarded()).state).toBe('completed');
    expect(calls.filter(s=>s==='outline')).toHaveLength(1);
    expect(calls.filter(s=>s==='claim')).toHaveLength(2);
    racing = false;
    denied='actions';
    const paused = await guarded();
    expect(paused.state).toBe('paused');
    expect(paused.error?.errorCode).toBe('SOURCE_CHANGED');
    expect(original.calls.sceneActions).toHaveLength(0);
    denied='claim';
    expect((await guarded()).state).toBe('paused');
    const before = calls.length;
    const stock = await createGenerationRun(OWNER,runInput({outlineReview:'auto'}),limits);
    expect(await executeGenerationRun((await claim(stock.id))!,{
      services:host.services,signal:new AbortController().signal,
    })).toBe('completed');
    expect(original.calls.outline).toHaveLength(1);
    expect(calls).toHaveLength(before);
    // Older clients may send only the id and a default teacher. The server
    // must use the persisted course, including for follow-ups and tool calls.
    process.env.OPENMAIC_AGENT_RUNTIME_ENABLED = 'true';
    const {savedPassage, passageAdmission} = await import('./source-course-admission');
    const {probeStageAccess} = await import('./source-course-probe');
    const {POST: pi} = await import('./source-course-pi');
    const {POST: open} = await import('./source-course-start');
    const {POST: send} = await import('./source-course-send');
    const {getAgentSessionStore} = await import('@/lib/server/agent-runtime/store');
    const stageId = saved.stageId!;
    const request = (body: object) => new NextRequest('http://localhost/api/test',
      {method:'POST',headers:cookie(OWNER_COOKIE),body:JSON.stringify(body)});
    const post = (stage: object) => pi(request({messages:[],config:{agentIds:['default-1']},
      storeState:{stage,scenes:[]}}));
    expect(await savedPassage(OWNER,[stageId])).toBe(true);
    expect(await savedPassage(OTHER,[stageId])).toBe(false);
    expect((await post({id:stageId})).status).toBe(409);
    expect((await post({id:'local-copy',agentIds:['camus-guide']})).status).toBe(409);
    expect((await open(request({stageId,existingCourse:true}))).status).toBe(409);
    const refs = [{kind:'course',stageId,title:'Course'}];
    expect((await open(request({prompt:'Read',courseRefs:refs}))).status).toBe(409);
    const sessions = await getAgentSessionStore();
    const meta = await sessions.createSession({ownerId:OWNER,prompt:'Study',stageId,
      existingCourse:true,status:'succeeded'});
    const response = await send(request({text:'What next?'}),{params:Promise.resolve({id:meta.id})});
    expect(response.status).toBe(409);
    expect((await sessions.getSession(meta.id))?.status).toBe('succeeded');
    expect((await probeStageAccess(OWNER,stageId)).kind).toBe('missing');
    const ordinary = (await readGenerationRun(stock.id,OWNER))!.stageId!;
    expect((await probeStageAccess(OWNER,ordinary)).kind).toBe('owned');
    expect(await passageAdmission(OWNER,[ordinary])).toBeNull();
    expect((await documents.loadDocument(stageId))).toEqual(document);
    // A changed visible roster and regenerated scene ids do not release
    // a source course to stock model routes. Use only a disposable copy.
    await db.query("UPDATE document_stages SET data=data-'agentIds'-'generatedAgentConfigs' WHERE id=$1",[stageId]);
    await db.query("UPDATE document_scenes SET id='edited-'||id WHERE stage_id=$1",[stageId]);
    expect((await post({id:stageId})).status).toBe(409);
    expect((await probeStageAccess(OWNER,stageId)).kind).toBe('missing');
  } finally { await db.close(); }
}, 65000);
