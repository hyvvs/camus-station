/**
 * Only operator-supplied environment variables select upstream origins.
 * Browser input cannot choose a network destination or a navigation target.
 */
const DEFAULTS = Object.freeze({
  deeptutor: 'http://127.0.0.1:3782',
  deeptutorApi: 'http://127.0.0.1:8001',
  openmaic: 'http://127.0.0.1:3000',
});

export function parseOrigin(raw, name) {
  let parsed;
  try {
    parsed = new URL(raw);
  } catch {
    throw new Error(`${name} must be an absolute HTTP(S) origin`);
  }
  if (
    !['http:', 'https:'].includes(parsed.protocol) ||
    !parsed.hostname ||
    parsed.username ||
    parsed.password ||
    parsed.pathname !== '/' ||
    parsed.search ||
    parsed.hash
  ) {
    throw new Error(`${name} must be an HTTP(S) origin without credentials, path, query or fragment`);
  }
  if (['0.0.0.0', '::', '[::]'].includes(parsed.hostname)) {
    throw new Error(`${name} must name a reachable host, not a bind-all address`);
  }
  return parsed.origin;
}

export function parseEndpoint(raw, name) {
  let parsed;
  try {
    parsed = new URL(raw);
  } catch {
    throw new Error(`${name} must be an absolute HTTP(S) URL`);
  }
  if (
    !['http:', 'https:'].includes(parsed.protocol) ||
    !parsed.hostname ||
    parsed.username ||
    parsed.password ||
    parsed.search ||
    parsed.hash
  ) {
    throw new Error(`${name} must be an HTTP(S) URL without credentials, query or fragment`);
  }
  return parsed.href;
}

export function readConfig(env = process.env) {
  return Object.freeze({
    continuousFrontend: env.CAMUS_CONTINUOUS_FRONTEND === "1",
    deeptutor: parseOrigin(env.SHELL_DEEPTUTOR_URL || DEFAULTS.deeptutor, 'SHELL_DEEPTUTOR_URL'),
    deeptutorApi: parseOrigin(
      env.SHELL_DEEPTUTOR_API_URL || DEFAULTS.deeptutorApi,
      'SHELL_DEEPTUTOR_API_URL',
    ),
    openmaic: parseOrigin(env.SHELL_OPENMAIC_URL || DEFAULTS.openmaic, 'SHELL_OPENMAIC_URL'),
    // Display-only. The gateway API contract, login and Skills Hub are not wired yet.
    skillsGatewayEndpoint: env.SHELL_SKILLS_GATEWAY_URL
      ? parseEndpoint(env.SHELL_SKILLS_GATEWAY_URL, 'SHELL_SKILLS_GATEWAY_URL')
      : null,
  });
}
