import { PGlite } from '@electric-sql/pglite';
import { sourceHost } from './source-course';
import { configureGenerationRunHooks } from '@/lib/server/generation-run-hooks';
import { readFileSync } from 'node:fs';

it('recovers interrupted guided runs without repeating a scene or widening access', async () => {
  const db = new PGlite(process.env.CAMUS_RECOVERY_DB!);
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
    const phase = process.env.CAMUS_RECOVERY_PHASE;
    const original = fakeServices({research:async()=>null});
    const calls: string[] = [];
    const reached = gate();
    const delayed = gate();
    let controller = new AbortController();
    const host = sourceHost(original.services, async (lease, step) => {
      expect(lease.owner).toBe(OWNER);
      const kind = lease.ticket[0];
      calls.push(step);
      if (phase === 'start' && step === 'actions' && calls.filter(c=>c==='actions').length === 2) {
        if (kind === 'a') controller.abort();
        else {
          reached.release();
          await delayed.promise; // exit the worker while the second action is pending
        }
      }
      if (phase === 'resume' && kind === 'b') throw Error('grant expired');
      return plan;
    });
    configureGenerationRunHooks(host.hooks);
    const limits = {maxActiveRunsPerOwner:4,maxWaitingRunsPerOwner:3};
    const input = runInput({outlineReview:'auto',learnerProfile:undefined,requirement:'Camus passage study'});
    if (phase === 'start') {
      await db.exec('CREATE TABLE receipts (id text, worker integer, generation integer, kind text, stage text, partial jsonb)');
      for (const kind of ['a','b']) {
        const ticket = kind.repeat(64);
        calls.length = 0;
        controller = new AbortController();
        const row = await createGenerationRun(OWNER,input,{...limits,authorize: async (tx,runId)=>{
          const decision = await host.hooks.authorizeStart!({ownerId:OWNER,input,runId,tx,
            request:new Request('http://localhost',{headers:{'x-camus-course':ticket}})} as never);
          if (!decision.allow) throw Error('refused');
          return decision.attributes;
        }});
        const first = (await claim(row.id))!;
        expect(first.takeover).toBe(false);
        const running = executeGenerationRun(first,{services:host.services,signal:controller.signal});
        if (kind === 'a') expect(await running).toBe('interrupted');
        else await Promise.race([reached.promise, running.then(()=>{throw Error('unexpected termination');})]);
        expect((await readGenerationRunSteps(row.id)).has('scene:0:narration')).toBe(true);
        const stage = (await readGenerationRun(row.id,OWNER))!.stageId!;
        const doc = (await documents.loadDocument(stage))!;
        expect(doc.scenes.map(s=>s.id)).toEqual(['scene-camus-passage-1']);
        await db.query('INSERT INTO receipts VALUES ($1,$2,$3,$4,$5,$6)',[
          row.id,process.pid,first.lease.generation,kind,stage,JSON.stringify(doc.scenes[0])]);
      }
    } else {
      const {rows} = await db.query<any>('SELECT * FROM receipts ORDER BY kind');
      expect(rows).toHaveLength(2);
      for (const {id,worker,generation,kind,stage,partial} of rows) {
        expect(process.pid).not.toBe(worker);
        const permitted = kind === 'a';
        if (phase === 'resume') {
          const next = (await takeOver(id))!;
          expect(next.takeover).toBe(true);
          expect(next.lease.generation).toBe(generation + 1);
          calls.length = 0;
          await executeGenerationRun(next,{services:host.services,signal:controller.signal});
          expect(calls[0]).toBe('claim');
          expect(calls).not.toContain('outline');
          expect(calls.filter(s=>s==='actions')).toHaveLength(permitted ? 1 : 0);
          if (!permitted) expect(calls).toEqual(['claim']);
          await db.query('UPDATE receipts SET worker=$1 WHERE id=$2',[process.pid,id]);
        } else {
          expect(phase).toBe('reopen');
          expect(await claim(id,'worker-c')).toBeNull();
        }
        const saved = (await readGenerationRun(id,OWNER))!;
        expect(saved.stageId).toBe(stage);
        expect(saved.state).toBe(permitted?'completed':'paused');
        if (!permitted) expect(saved.error?.errorCode).toBe('SOURCE_CHANGED');
        const doc = (await documents.loadDocument(stage))!;
        expect(doc.scenes[0]).toEqual(partial);
        expect(doc.scenes.map(s=>s.content)).toEqual(
          plan.chapters.slice(0,permitted ? 2 : 1).map((c:any)=>c.content));
        expect(doc.outline?.generationComplete).toBe(permitted);
      }
    }
    expect(original.calls.outline).toEqual([]);
    expect(original.calls.sceneContent).toEqual([]);
    expect(original.calls.sceneActions).toEqual([]);
  } finally { await db.close(); }
}, 65000);
