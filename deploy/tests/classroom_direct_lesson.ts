// Appended to the pinned generator suite in a disposable Vitest directory.
// The same native store supplies the generation run and every subsequent read.
import { PGlite } from '@electric-sql/pglite';

it('opens a newly generated course directly in the Library', async () => {
  const db = new PGlite();
  // Adapt the existing test-only embedded Postgres connection to pg's API.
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
    const run = await createGenerationRun(OWNER, runInput({outlineReview:'auto'}), {
      maxActiveRunsPerOwner: 2, maxWaitingRunsPerOwner: 2,
    });
    const next = await claim(run.id);
    expect(next).toBeTruthy();
    const source = fakeServices({research: async () => null});
    expect(await executeGenerationRun(next!, {
      services: source.services, signal: new AbortController().signal,
    })).toBe('completed');
    const saved = await readGenerationRun(run.id, OWNER);
    expect(saved).toMatchObject({state: 'completed', error: null});
    const key = saved!.stageId!;
    const original = await documents.loadDocument(key);
    expect(original?.scenes.map(scene=>scene.id)).toEqual(['scene-o1','scene-o2','scene-o3']);
    expect(original?.outline).toMatchObject({generationComplete:true});
    expect(await documents.readFreshnessManifest(key)).toBeTruthy();
    const folder = await documents.createFolder('camus-optics', 'Optics');
    expect(await documents.setStageFolder(key, folder.folder.id)).toBe(true);
    expect((await documents.listDocuments(folder.folder.id)).map(row=>row.id)).toEqual([key]);
    expect(await documents.setStageFolder(key, null)).toBe(true);
    expect(await documents.listDocuments(folder.folder.id)).toEqual([]);
    await documents.setStageFolder(key, folder.folder.id);
    await documents.deleteFolder(folder.folder.id, 'ungroup');
    expect((await documents.listDocuments()).map(row=>row.id)).toEqual([key]);
    const foreign = createOwnerBoundDocumentStore({
      pool, ownerId: 'other-test-user', validateScene: validateAppScene, validateStage: validateAppStage,
    });
    const {spawn} = await import('node:child_process');
    const {createInterface} = await import('node:readline');
    const child = spawn(process.env.CAMUS_TEST_PYTHON!, ['-B', process.env.CAMUS_TEST_READER!, '--reader', key],
      {windowsHide:true, stdio:['pipe','pipe','pipe']});
    const done = new Promise((resolve,reject)=>{
      child.once('error',reject);
      child.once('close',resolve);
    });
    let store = documents, errors = '', verified = false, changeAfterRead = false;
    child.stderr.on('data', chunk=>{ errors+=chunk; });
    try {
      for await (const line of createInterface({input:child.stdout})) {
        if (line === 'VERIFIED') verified=true;
        if (!line.startsWith('READ ')) continue;
        const [action, ids] = JSON.parse(line.slice(5));
        let reply;
        if (action==='switch-after-read') {
          changeAfterRead=true;
          reply=true;
        } else if (action==='restore') {
          expect(store).toBe(foreign);
          expect(changeAfterRead).toBe(false);
          store=documents;
          reply=true;
        } else if (action==='other-owner') {
          store=foreign;
          reply=true;
        } else if (action==='manifest') {
          reply=await store.readFreshnessManifest(key);
          if (store===foreign) expect(reply).toBeNull();
        } else {
          expect(action).toBe('scenes');
          const requested = new Set(ids.split(','));
          const document = await store.loadDocument(key);
          reply=document && {scenes:document.scenes.filter(row=>requested.has(row.id))};
          if (changeAfterRead) {
            expect(reply?.scenes.length).toBe(3);
            store=foreign;
            changeAfterRead=false;
          }
        }
        child.stdin.write(JSON.stringify(reply)+'\n');
      }
      expect(await done,errors.slice(-1500)).toBe(0);
      expect(verified).toBe(true);
    } finally {
      child.stdin.end();
    }
    expect(await documents.loadDocument(key)).toEqual(original);
  } finally {
    await stopAgentEventNotifyBus();
    await db.close();
  }
}, 80000);
