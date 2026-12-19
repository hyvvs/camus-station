// Appended only to the fixture prelude from the pinned native generation suite.
import {spawn} from 'node:child_process';
import {Duplex} from 'node:stream';
import {writeFileSync} from 'node:fs';

// pg supports a custom stream. Bridge stdio to the synthetic database inside
// the private Compose network. No new listener, port mapping or data export.
function postgresStream() {
  const id = process.env.CAMUS_TEST_CONTAINER!;
  expect(id).toMatch(/^[a-f0-9]{64}$/);
  const script = [
    "const s=require('node:net').connect(5432,'postgres');",
    "process.stdin.pipe(s); s.pipe(process.stdout);",
    "s.on('close',()=>process.stdin.destroy());",
  ].join('');
  const child = spawn('docker',['exec','-i',id,'node','-e',script],{
    windowsHide:true, stdio:['pipe','pipe','ignore'],
  });
  const stream = Duplex.from({readable:child.stdout!, writable:child.stdin!});
  child.once('error', error=>stream.destroy(error));
  return Object.assign(stream, {
    setNoDelay() {}, setKeepAlive() {},
    ref() {child.ref();}, unref() {child.unref();},
    connect() {queueMicrotask(()=>stream.emit('connect'));},
  });
}

it('generates into the active temporary Classroom store', async () => {
  const owner = process.env.CAMUS_TEST_OWNER!;
  expect(owner).toMatch(/^user:[a-f0-9]{48}$/);
  const url = 'postgres://localhost:1/camus_offline';
  process.env.DATABASE_URL = url;
  process.env.ASSET_S3_BUCKET = '';
  resetGenerationRunSchemaForTests();
  const options = {user:'openmaic', database:'openmaic', password:process.env.CAMUS_TEST_PASSWORD,
    stream:postgresStream, max:5, connectionTimeoutMillis:10000};
  const pool = new Pool(options);
  try {
    await getServerPersistenceProvider(url, () => pool);
    const run = await createGenerationRun(owner, runInput({outlineReview:'auto'}), {
      maxActiveRunsPerOwner:2, maxWaitingRunsPerOwner:2,
    });
    const next = await claim(run.id);
    expect(next).toBeTruthy();
    const source = fakeServices({research:async () => null});
    expect(await executeGenerationRun(next!, {
      services:source.services, signal:new AbortController().signal,
    })).toBe('completed');
    const saved = await readGenerationRun(run.id, owner);
    expect(saved).toMatchObject({state:'completed', error:null});
    const documents = createOwnerBoundDocumentStore({
      pool, ownerId:owner, validateScene:validateAppScene, validateStage:validateAppStage,
    });
    const original = await documents.loadDocument(saved!.stageId!);
    expect(original?.scenes.map(scene=>scene.id)).toEqual(['scene-o1','scene-o2','scene-o3']);
    expect(original?.outline).toMatchObject({generationComplete:true});
    writeFileSync(process.env.CAMUS_TEST_STAGE!, saved!.stageId!);
  } finally {
    await pool.end();
  }
}, 70000);
