// Uses the existing isolated PostgreSQL runner and a loopback search server.
it('keeps the active search on its original service and reloads the next workspace selection', async () => {
  const { createServer } = await import('node:http');
  const { writeFileSync } = await import('node:fs');
  const { join } = await import('node:path');
  const { tmpdir } = await import('node:os');
  const { setDeploymentConfigForTests } = await import('@/lib/server/model-config/runtime');
  const { saveWorkspaceModelConfig } = await import('@/lib/persistence/workspace-model-config');
  const { buildWebSearchTool, resolveWebSearchCapability } = await import('@/lib/server/agent-runtime/web-search');
  const pool = new Pool({ connectionString: contractUrl });
  const calls: string[] = [];
  const observed: string[] = [];
  let signal!: () => void;
  let resume!: () => void;
  const started = new Promise<void>(resolve => { signal = resolve; });
  const release = new Promise<void>(resolve => { resume = resolve; });
  const server = createServer(async (req, res) => {
    const target = new URL(req.url!, 'http://127.0.0.1');
    const id = target.pathname.split('/')[1];
    calls.push(target.pathname);
    if (id === 'first') {
      signal();
      await release;
    }
    res.writeHead(200, {'Content-Type': 'application/json'});
    res.end(JSON.stringify({results: [{
      title: 'Optics', content: 'Synthetic evidence', url: 'https://example.test/' + id,
    }]}));
  });
  await new Promise<void>(resolve => server.listen(0, '127.0.0.1', resolve));
  try {
    const address = server.address();
    if (!address || typeof address === 'string') throw new Error('Loopback service unavailable');
    const path = join(tmpdir(), 'search.yml');
    const endpoint = (id: string) => ({
      preset: 'searxng', baseUrl: 'http://127.0.0.1:' + address.port + '/' + id,
    });
    writeFileSync(path, JSON.stringify({
      providers: {first:endpoint('first'), second:endpoint('second')}, slots: {},
    }), {flag: 'wx'});
    process.env.OPENMAIC_CONFIG = path;
    process.env.DATABASE_URL = contractUrl!;
    process.env.OPENMAIC_SECRET_KEY = 'test-only-local-search-key';
    setDeploymentConfigForTests();
    const { pool: db } = await getServerPersistenceProvider(contractUrl!, () => pool);
    const save = (id: string, revision: number | null) =>
      saveWorkspaceModelConfig(db, OWNER, {providers: {}, slots: {webSearch: id}}, revision);
    const search = async () => {
      const current = await resolveWebSearchCapability(OWNER);
      expect(current?.providerId).toBe('searxng');
      const tool = buildWebSearchTool(current, async urls => { observed.push(...urls); });
      return tool.execute('search', {query:'optics'}, new AbortController().signal);
    };
    const revision = await save('first', null);
    const held = search();
    await Promise.race([started, held.then(() => { throw new Error('First request did not wait'); })]);
    await save('second', revision);
    resume();
    await held;
    await search();
    expect(calls).toEqual(['/first/search','/second/search']);
    expect(observed).toEqual(['https://example.test/first','https://example.test/second']);
  } finally {
    resume();
    server.closeAllConnections();
    server.close();
    setDeploymentConfigForTests();
    await stopAgentEventNotifyBus();
    await pool.end();
  }
}, 20000);
