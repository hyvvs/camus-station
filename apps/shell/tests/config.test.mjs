import test from 'node:test';
import assert from 'node:assert/strict';
import { parseEndpoint, parseOrigin, readConfig } from '../lib/config.mjs';

test('explicit default upstream origins are loopback only', () => {
  const config = readConfig({});
  assert.equal(config.deeptutor, 'http://127.0.0.1:3782');
  assert.equal(config.deeptutorApi, 'http://127.0.0.1:8001');
  assert.equal(config.openmaic, 'http://127.0.0.1:3000');
  assert.equal(config.skillsGatewayEndpoint, null);
  assert.ok(Object.isFrozen(config));
});

test('operator-provided addresses are used rather than invented routing prefixes', () => {
  const config = readConfig({
    SHELL_DEEPTUTOR_URL: 'http://localhost:3782/',
    SHELL_DEEPTUTOR_API_URL: 'http://localhost:8001',
    SHELL_OPENMAIC_URL: 'https://classroom.example.test',
    SHELL_SKILLS_GATEWAY_URL: 'http://localhost:4200/api/skills',
  });
  assert.equal(config.deeptutor, 'http://localhost:3782');
  assert.equal(config.openmaic, 'https://classroom.example.test');
  assert.equal(config.skillsGatewayEndpoint, 'http://localhost:4200/api/skills');
});

test('upstream origins reject secrets, paths and schemes outside HTTP(S)', () => {
  for (const raw of [
    'file:///etc/passwd',
    'http://user:secret@localhost:3000',
    'http://localhost:3000/secret',
    'https://example.test/?query=yes',
    'http://0.0.0.0:3000',
    'javascript:alert(1)',
    'localhost:3000',
  ]) {
    assert.throws(() => parseOrigin(raw, 'TEST_ORIGIN'), /TEST_ORIGIN/);
  }
});

test('skills endpoint is operator supplied and never embeds authentication', () => {
  assert.equal(parseEndpoint('http://127.0.0.1:4200/api/skills', 'SKILLS'), 'http://127.0.0.1:4200/api/skills');
  assert.throws(() => parseEndpoint('https://u:p@example.test/skills', 'SKILLS'));
  assert.throws(() => parseEndpoint('https://example.test/skills?token=secret', 'SKILLS'));
  assert.throws(() => parseEndpoint('javascript:alert(1)', 'SKILLS'));
});
