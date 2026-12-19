import { PGlite } from '@electric-sql/pglite';
import { sourceHost } from './source-course';
import { configureGenerationRunHooks } from '@/lib/server/generation-run-hooks';
import {spawn} from 'node:child_process';
import {createInterface} from 'node:readline';

it('carries actual gateway checkpoints through native generation then discussion', async () => {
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
    const child = spawn(process.env.CAMUS_TEST_PYTHON!, ['-B',process.env.CAMUS_TEST_COURSE!],
      {windowsHide:true,stdio:['pipe','pipe','pipe']});
    const done = new Promise((resolve,reject)=>{
      child.once('error',reject);child.once('close',resolve);
    });
    let errors='';
    child.stderr.on('data',chunk=>{errors+=chunk;});
    const replies = createInterface({input:child.stdout})[Symbol.asyncIterator]();
    const read=async()=>{
      for (;;) {
        const {value,done:end}=await replies.next();
        if (end) {await done;throw Error(errors.slice(-1200));}
        if (value.startsWith('COURSE ')) return JSON.parse(value.slice(7));
      }
    };
    const send=(data:unknown)=>child.stdin.write(JSON.stringify(data)+'\n');
    try {
      const {owner,ticket}=await read();
      const documents = createOwnerBoundDocumentStore({
        pool, ownerId: owner, validateScene: validateAppScene, validateStage: validateAppStage,
      });
      const host=sourceHost(fakeServices().services,async (lease,step)=>{
        send({...lease,step});
        return (await read()).plan;
      });
      configureGenerationRunHooks(host.hooks);
      const input=runInput({requirement:'Camus passage study',learnerProfile:undefined,outlineReview:'auto'});
      const row = await createGenerationRun(owner,input,{
        maxActiveRunsPerOwner:2,maxWaitingRunsPerOwner:2,
        authorize: async (tx,runId)=>{
          const decision=await host.hooks.authorizeStart!({ownerId:owner,input,runId,tx,
            request:new Request('http://localhost',{headers:{'x-camus-course':ticket}})} as never);
          if (!decision.allow) throw Error('refused');
          return decision.attributes;
        },
      });
      const next = await claim(row.id);
      expect(await executeGenerationRun(next!,{services:host.services,signal:new AbortController().signal})).toBe('completed');
      const saved = (await readGenerationRun(row.id,owner))!;
      const document=await documents.loadDocument(saved.stageId!);
      send({run:{id:row.id,state:saved.state,stageId:saved.stageId},document});
      expect(await read()).toEqual({verified:true});
      expect(await done,errors.slice(-900)).toBe(0);
      expect(await documents.loadDocument(saved.stageId!)).toEqual(document);
    } finally {child.stdin.end();}
  } finally {await stopAgentEventNotifyBus();await db.close();}
},65000);
