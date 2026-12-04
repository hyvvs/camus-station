/** Preserve the original workspace scoping; namespace only local Tutor transports. */
/** @param {string} value @param {string} origin @returns {string} */
export function tutorTransportUrl(value, origin) {
  if (!value.startsWith('/') && !/^https?:\/\//.test(value)) return value;
  if (value.startsWith('//')) return value;
  const url = new URL(value, origin);
  if (url.origin !== origin) return value;
  const path = url.pathname;
  if (!(path === '/api' || path.startsWith('/api/') || path === '/ws' || path.startsWith('/ws/') || path === '/health/ready' || ['/files/library', '/files/outputs', '/files/attachments', '/files/workspace-items'].some(prefix => path === prefix || path.startsWith(prefix + '/')))) return value;
  const namespaced = '/native/tutor' + path + url.search + url.hash;
  return value.startsWith('/') ? namespaced : origin + namespaced;
}
