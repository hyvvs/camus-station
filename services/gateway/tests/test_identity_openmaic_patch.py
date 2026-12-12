"""Local-only real jose/host-method contract test with synthetic keys.

Runs a Node/tsx child only when the pinned OpenMAIC development workspace
has already been installed. CI images without Node do not silently install
anything; this one extra runtime test is skipped there.
"""

import os
from pathlib import Path
import shutil
import subprocess
import unittest


OPENMAIC = next(
    (parent / "upstream" / "openmaic" for parent in Path(__file__).resolve().parents
     if (parent / "upstream" / "openmaic" / "package.json").is_file()),
    None,
)

# No network: the verifier's JWK request is intercepted with synthetic keys.
HOST_CONTRACT = r"""
const assert = require('node:assert/strict');
(async () => {
  const jose = await import('jose');
  const keys = await jose.generateKeyPair('RS256');
  const jwk = await jose.exportJWK(keys.publicKey);
  jwk.kid = 'synthetic-test-only'; jwk.alg = 'RS256'; jwk.use = 'sig';
  globalThis.fetch = async (resource) => {
    assert.equal(String(resource), 'http://gateway:8000/gateway/auth/jwks');
    return new Response(JSON.stringify({ keys: [jwk] }), {
      status: 200, headers: { 'content-type': 'application/json' },
    });
  };
  const module = await import(
    './lib/server/identity/host/gateway-jwt.ts'
  );
  const method = module.gatewayJwtMethod ?? module.default?.gatewayJwtMethod;
  assert.ok(method && typeof method.authenticate === 'function');
  const now = Math.floor(Date.now() / 1000);
  const sign = async (opts = {}) => {
    const input = new jose.SignJWT({})
      .setProtectedHeader({ alg: 'RS256', kid: jwk.kid })
      .setIssuer(opts.issuer || process.env.GATEWAY_ISSUER)
      .setAudience(opts.audience || 'openmaic')
      .setSubject(opts.subject || 'synthetic-owner')
      .setIssuedAt(opts.iat ?? now)
      .setNotBefore(opts.nbf ?? now - 1)
      .setExpirationTime(opts.exp ?? now + 60);
    return input.sign(opts.privateKey || keys.privateKey);
  };
  const check = async (value) => method.authenticate({
    headers: new Headers(value === null ? {} : { authorization: value }),
  });
  assert.equal((await check(null)).status, 'not-applicable');
  assert.equal((await check('')).status, 'invalid');
  assert.equal((await check('Bearer nope')).status, 'invalid');
  const good = await sign();
  const verified = await check('Bearer ' + good);
  assert.equal(verified.status, 'authenticated');
  assert.equal(verified.principal.ownerId, 'user:synthetic-owner');
  assert.equal(verified.principal.kind, 'user');
  assert.equal(verified.principal.assurance, 'verified');
  assert.deepEqual([...verified.principal.roles], ['course:publish']);
  assert.equal(verified.principal.roles.has('admin'), false);
  assert.deepEqual([...method.describeStoredOwner('user:synthetic-owner').roles],
    ['course:publish']);
  assert.equal(method.describeStoredOwner('anon:abc'), undefined);
  process.env.GATEWAY_INSTALLATION_OWNER_SUBJECT = 'synthetic-owner';
  const installation = await check('Bearer ' + good);
  assert.deepEqual([...installation.principal.roles], ['course:publish', 'admin']);
  assert.deepEqual([...method.describeStoredOwner('user:synthetic-owner').roles], ['course:publish', 'admin']);
  const other = await check('Bearer ' + await sign({subject:'another-owner'}));
  assert.deepEqual([...other.principal.roles], ['course:publish']);
  assert.deepEqual([...method.describeStoredOwner('user:another-owner').roles], ['course:publish']);
  delete process.env.GATEWAY_INSTALLATION_OWNER_SUBJECT;
  assert.deepEqual([...method.describeStoredOwner('user:undefined').roles], ['course:publish']);
  assert.deepEqual([...(await check('Bearer ' + good)).principal.roles], ['course:publish']);

  for (const token of [
    await sign({ audience: 'deeptutor' }),
    await sign({ issuer: 'https://wrong-issuer.example.test' }),
    await sign({ exp: now - 60 }),
    await sign({ nbf: now + 500 }),
    await sign({ subject: 'bad/name' }),
    await sign({ exp: now + 600 }),
    await sign({ privateKey: (await jose.generateKeyPair('RS256')).privateKey }),
  ]) {
    assert.equal((await check('Bearer ' + token)).status, 'invalid');
  }
  process.stdout.write('synthetic OpenMAIC jose host method: PASS\n');
})().catch((error) => { process.stderr.write(String(error)); process.exitCode = 1; });
"""

HOST_JWKS_OUTAGE = r"""
const assert = require('node:assert/strict');
(async () => {
  const jose = await import('jose');
  const pair = await jose.generateKeyPair('RS256');
  globalThis.fetch = async () => { throw new Error('synthetic-jwks-outage'); };
  const module = await import('./lib/server/identity/host/gateway-jwt.ts');
  const method = module.gatewayJwtMethod ?? module.default?.gatewayJwtMethod;
  const now = Math.floor(Date.now() / 1000);
  const token = await new jose.SignJWT({})
    .setProtectedHeader({alg: 'RS256', kid: 'unknown-key'})
    .setIssuer(process.env.GATEWAY_ISSUER)
    .setAudience('openmaic')
    .setSubject('synthetic-owner')
    .setIssuedAt(now)
    .setNotBefore(now - 1)
    .setExpirationTime(now + 60)
    .sign(pair.privateKey);
  await assert.rejects(() => method.authenticate({
    headers: new Headers({ authorization: 'Bearer ' + token }),
  }));
  process.stdout.write('synthetic OpenMAIC JWKS outage: fail closed\n');
})().catch((error) => { process.stderr.write(String(error)); process.exitCode = 1; });
"""


class OpenMaicHostPatchTests(unittest.TestCase):
    def run_node_contract(self, script):
        node = shutil.which("node")
        if OPENMAIC is None or not node or not (OPENMAIC / "node_modules" / "jose" / "package.json").exists() or not (
            OPENMAIC / "node_modules" / "tsx" / "package.json"
        ).exists():
            self.skipTest("Pinned local Node/tsx/jose workspace is not installed")
        env = os.environ.copy()
        env.pop("GATEWAY_INSTALLATION_OWNER_SUBJECT", None)
        env["GATEWAY_ISSUER"] = "https://synthetic-issuer.example.test"
        env["GATEWAY_JWKS_URL"] = "http://gateway:8000/gateway/auth/jwks"
        run = subprocess.run(
            [node, "--import", "tsx", "-e", script],
            cwd=OPENMAIC, env=env, text=True, capture_output=True,
            timeout=30, check=False,
        )
        self.assertEqual(run.returncode, 0, run.stdout + "\n" + run.stderr)
        return run.stdout

    def test_real_signed_owner_verifier_with_synthetic_jwks(self):
        stdout = self.run_node_contract(HOST_CONTRACT)
        self.assertIn("synthetic OpenMAIC jose host method: PASS", stdout)

    def test_jwks_outage_throws_instead_of_anon_fallback(self):
        stdout = self.run_node_contract(HOST_JWKS_OUTAGE)
        self.assertIn("synthetic OpenMAIC JWKS outage: fail closed", stdout)


if __name__ == "__main__":
    unittest.main()
