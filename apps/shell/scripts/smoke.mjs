import assert from 'node:assert/strict';
import { BRAND } from '../lib/brand.mjs';

const origin = process.env.SHELL_SMOKE_URL || 'http://127.0.0.1:4100';

async function get(path) {
  const response = await fetch(new URL(path, origin), {
    signal: AbortSignal.timeout(10_000),
  });
  const body = await response.text();
  assert.equal(response.status, 200, `${path}: expected 200, got ${response.status}: ${body.slice(0, 400)}`);
  console.log(`GET ${path} → HTTP ${response.status}`);
  return { response, body };
}

const home = await get('/');
assert.ok(home.body.includes(BRAND.name));
assert.match(home.body, /Routing and identity are not unified yet/);
assert.match(home.body, /http:\/\/127\.0\.0\.1:3782\/chat/);
assert.match(home.body, /http:\/\/127\.0\.0\.1:3000\//);

const skills = await get('/skills');
assert.match(skills.body, /Skills Hub not connected/);
assert.match(skills.body, /\/space\/skills/);

const health = await get('/api/health');
const healthData = JSON.parse(health.body);
assert.equal(healthData.shell, 'ok');
assert.equal(healthData.sharedSignIn, false);
assert.equal(healthData.skillsHubWired, false);
assert.equal(health.response.headers.get('x-frame-options'), 'DENY');

const upstream = await get('/api/upstream-status');
const data = JSON.parse(upstream.body);
assert.equal(data.upstreams.length, 3);
assert.ok(data.upstreams.every((item) =>
  ['responding', 'redirect', 'error', 'unreachable'].includes(item.status)));
assert.match(data.scope, /No SSO/);

console.log('PASS: shell HTTP smoke. Upstream probes are reported, not assumed healthy.');
