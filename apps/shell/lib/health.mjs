import { linkFor } from './navigation.mjs';

const CHECKS = Object.freeze([
  {
    id: 'deeptutor-web',
    label: 'Tutor web',
    key: 'deeptutor',
    path: '/chat',
    interpretation: 'Page response only; not a model, session or parity check',
  },
  {
    id: 'deeptutor-api',
    label: 'Tutor API',
    key: 'deeptutorApi',
    path: '/health/ready',
    interpretation: 'FastAPI readiness response; not a model inference check',
  },
  {
    id: 'openmaic',
    label: 'Classroom API',
    key: 'openmaic',
    path: '/api/health',
    interpretation: 'OpenMAIC health response; not a classroom generation check',
  },
]);

export async function probe(check, origin, fetcher = fetch, timeoutMs = 2000) {
  const url = linkFor(origin, check.path);
  try {
    const response = await fetcher(url, {
      method: 'GET',
      redirect: 'manual',
      cache: 'no-store',
      signal: AbortSignal.timeout(timeoutMs),
    });
    const state = response.status >= 200 && response.status < 300
      ? 'responding'
      : response.status >= 300 && response.status < 400
        ? 'redirect'
        : 'error';
    return {
      id: check.id,
      label: check.label,
      url,
      status: state,
      httpStatus: response.status,
      interpretation: check.interpretation,
    };
  } catch {
    // Never leak host/network errors, credentials or learner content to the UI.
    return {
      id: check.id,
      label: check.label,
      url,
      status: 'unreachable',
      httpStatus: null,
      interpretation: check.interpretation,
    };
  }
}

export async function readUpstreamStatus(config, fetcher = fetch, timeoutMs = 2000) {
  const upstreams = await Promise.all(
    CHECKS.map((check) => probe(check, config[check.key], fetcher, timeoutMs)),
  );
  return {
    checkedAt: new Date().toISOString(),
    scope: 'Read-only HTTP probes. No SSO, routing, model or feature-parity verification.',
    upstreams,
  };
}
