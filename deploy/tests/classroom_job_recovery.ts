// Appended only to the fixture definitions from the original generation suite.
// Each phase runs in a separate Vitest process with the same temporary database.
it('resumes and reopens a lesson after the generating process exits', async () => {
  const phase = process.env.CAMUS_RECOVERY_PHASE;
  const schema = 'camus_job_recovery';
  const snapshot = async (result: { outline?: unknown; scenes: unknown[] }, done: boolean) => {
    const dir = process.env.CAMUS_LESSON_SNAPSHOTS;
    if (!dir) return;
    const { writeFile } = await import('node:fs/promises');
    const { join } = await import('node:path');
    expect(result.outline).toMatchObject({ producer: 'server-job', generationComplete: done });
    const data = { scenes: result.scenes, outline: result.outline };
    await writeFile(join(dir, done ? 'complete.json' : 'partial.json'), JSON.stringify(data), { flag: 'wx' });
  };
  const pool = new Pool({ connectionString: contractUrl, options: `-c search_path=${schema}` });
  try {
    if (phase === 'start') {
      await pool.query(`CREATE SCHEMA ${schema}`);
      await pool.query('CREATE TABLE test_receipt (id text, worker integer, generation integer)');
    }
    const url = contractUrl + '?application_name=camus-recovery';
    process.env.DATABASE_URL = url;
    process.env.ASSET_S3_BUCKET = '';
    resetGenerationRunSchemaForTests();
    await getServerPersistenceProvider(url, () => pool);
    const documents = createOwnerBoundDocumentStore({
      pool, ownerId: OWNER, validateScene: validateAppScene, validateStage: validateAppStage,
    });

    if (phase === 'start') {
      const run = await createGenerationRun(OWNER, runInput({outlineReview:'auto'}), {
        maxActiveRunsPerOwner: 2, maxWaitingRunsPerOwner: 2,
      });
      const first = await claim(run.id);
      expect(first?.takeover).toBe(false);
      const reached = gate();
      const original = fakeServices();
      const source = fakeServices({
        research: async () => null,
        sceneContent: async (owner, input, ctx) => {
          if (input.outline.id === 'o2') {
            reached.release();
            // The test worker exits while the second scene is still pending.
            await new Promise<void>(() => {});
          }
          return original.services.sceneContent(owner, input, ctx);
        },
      });
      await Promise.race([
        reached.promise,
        executeGenerationRun(first!, {
          services: source.services, signal: new AbortController().signal,
        }).then(() => { throw new Error('Generation ended before suspension'); }),
      ]);
      expect((await readGenerationRunSteps(run.id)).has('scene:0:narration')).toBe(true);
      const partial = await readGenerationRun(run.id, OWNER);
      const document = await documents.loadDocument(partial!.stageId!);
      expect(document!.scenes.map(scene => scene.id)).toEqual(['scene-o1']);
      await snapshot(document!, false);
      await pool.query('INSERT INTO test_receipt VALUES ($1,$2,$3)',
                       [run.id, process.pid, first!.lease.generation]);
      return;
    }

    const {rows: [receipt]} = await pool.query('SELECT * FROM test_receipt');
    expect(receipt.worker).not.toBe(process.pid);
    const id = receipt.id;
    if (phase === 'resume') {
      const next = await takeOver(id);
      expect(next?.takeover).toBe(true);
      expect(next!.lease.generation).toBe(receipt.generation + 1);
      const resumed = fakeServices({research: async () => null});
      expect(await executeGenerationRun(next!, {
        services: resumed.services, signal: new AbortController().signal,
      })).toBe('completed');
      expect(resumed.calls.sceneContent.map(call => call.outline.id)).toEqual(['o2', 'o3']);
      expect(resumed.calls.outline).toEqual([]);
      expect(resumed.calls.agentProfiles).toEqual([]);
      await pool.query('UPDATE test_receipt SET worker=$1', [process.pid]);
    } else {
      expect(phase).toBe('reopen');
      expect(await claim(id, 'worker-c')).toBeNull();
    }
    const saved = await readGenerationRun(id, OWNER);
    expect(saved).toMatchObject({state: 'completed', error: null});
    const document = await documents.loadDocument(saved!.stageId!);
    expect(document!.scenes.map(scene => scene.id)).toEqual(['scene-o1','scene-o2','scene-o3']);
    if (phase === 'reopen') await snapshot(document!, true);
  } finally {
    await stopAgentEventNotifyBus();
    await pool.end();
  }
}, 30000);
