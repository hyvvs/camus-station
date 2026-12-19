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
    const original = fakeServices({research:async()=>null});
    const ticket = 'e'.repeat(64);
    const host = sourceHost(original.services, async (lease, step) => {
      expect(lease.owner).toBe(OWNER);
      expect(lease.ticket).toBe(ticket);
      calls.push(step);
      if (step === denied) throw Error('revoked');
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
      await executeGenerationRun(next!,{services:host.services,signal:new AbortController().signal});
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
    expect(await documents.loadDocument(saved.stageId!)).toEqual(document);
  } finally { await db.close(); }
}, 65000);
