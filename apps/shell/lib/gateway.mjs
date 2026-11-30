export async function gatewayGet(path) {
  const response = await fetch('/gateway' + path, { cache: 'no-store', credentials: 'same-origin' });
  if (!response.ok) { const error = new Error(response.status === 401 ? 'Sign in to manage your workspace.' : 'Could not load your workspace. Try again.'); error.status = response.status; throw error; }
  return response.json();
}

export async function gatewayPost(path, body = {}, stream = false) {
  const { csrfToken } = await gatewayGet('/auth/csrf');
  const response = await fetch('/gateway' + path, {
    method: 'POST', credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrfToken },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    let message = 'The request could not be completed.';
    try { const error = await response.json(); if (typeof error.detail === 'string') message = error.detail; } catch {}
    throw new Error(message);
  }
  return stream ? response : response.json();
}

export async function consumeStream(response, onEvent) {
  if (!response.body) throw new Error('The reply stream was unavailable.');
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let pending = '';
  try {
    while (true) {
      const { value, done } = await reader.read();
      pending += decoder.decode(value, { stream: !done });
      let newline;
      while ((newline = pending.indexOf('\n')) >= 0) {
        const line = pending.slice(0, newline); pending = pending.slice(newline + 1);
        if (line.trim()) onEvent(JSON.parse(line));
      }
      if (done) break;
    }
    if (pending.trim()) onEvent(JSON.parse(pending));
  } finally { reader.releaseLock(); }
}
