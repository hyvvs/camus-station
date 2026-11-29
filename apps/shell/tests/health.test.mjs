import test from 'node:test';
import assert from 'node:assert/strict';
import { probe, readUpstreamStatus } from '../lib/health.mjs';
import { readConfig } from '../lib/config.mjs';

const check = {
  id: 'test', label: 'Test HTTP', path: '/health',
  interpretation: 'Checks a single HTTP endpoint',
};

test('HTTP probes report an actual responding status without asserting feature parity', async () => {
  let count = 0;
  const fetcher = async (url, options) => {
    count++;
    assert.equal(url, 'http://127.0.0.1:3000/health');
    assert.equal(options.method, 'GET');
    assert.equal(options.redirect, 'manual');
    assert.equal(options.cache, 'no-store');
    return { status: 200 };
  };
  const result = await probe(check, 'http://127.0.0.1:3000', fetcher);
  assert.equal(count, 1);
  assert.equal(result.status, 'responding');
  assert.equal(result.httpStatus, 200);
  assert.match(result.interpretation, /single HTTP/);
});

test('redirects, failures and connection errors have distinct truthful statuses', async () => {
  assert.equal((await probe(check, 'http://localhost:1', async () => ({ status: 302 }))).status, 'redirect');
  assert.equal((await probe(check, 'http://localhost:1', async () => ({ status: 503 }))).status, 'error');
  const down = await probe(check, 'http://localhost:1', async () => { throw new Error('private token'); });
  assert.equal(down.status, 'unreachable');
  assert.equal(down.httpStatus, null);
  assert.equal(JSON.stringify(down).includes('private token'), false);
});

test('the snapshot checks the three fixed upstream targets and no arbitrary browser URL', async () => {
  const calls = [];
  const snapshot = await readUpstreamStatus(readConfig({}), async (url) => {
    calls.push(url);
    return { status: 200 };
  });
  assert.deepEqual(calls.sort(), [
    'http://127.0.0.1:3782/chat',
    'http://127.0.0.1:8001/health/ready',
    'http://127.0.0.1:3000/api/health',
  ].sort());
  assert.equal(snapshot.upstreams.length, 3);
  assert.match(snapshot.scope, /No SSO/);
  assert.ok(Number.isFinite(Date.parse(snapshot.checkedAt)));
});
