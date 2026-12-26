let identityMode, modeLoading, opening, refreshAfter = 0;
const rawGet = (path,signal) => fetch('/gateway' + path, {cache:'no-store',credentials:'same-origin',signal});
async function failure(response, fallback) {
  let message=fallback;
  try { const value=await response.json(); if(typeof value.detail==='string')message=value.detail; } catch {}
  const error=new Error(message);error.status=response.status;return error;
}
export async function getIdentityMode() {
  if(identityMode)return identityMode;
  if(!modeLoading)modeLoading=(async()=>{const response=await rawGet('/auth/mode');if(!response.ok)throw await failure(response,'Your workspace is not ready. Try again.');const value=await response.json();if(!['account','local-workspace'].includes(value.mode))throw new Error('Workspace mode is unavailable.');identityMode=value.mode;return identityMode;})().finally(()=>{modeLoading=null;});
  return modeLoading;
}
export async function workspaceReady(force=false) {
  if(await getIdentityMode()!=='local-workspace')return false;
  if(!force && Date.now()/1000<refreshAfter)return true;
  if(!opening)opening=(async()=>{
    const csrfResponse=await rawGet('/auth/csrf');if(!csrfResponse.ok)throw await failure(csrfResponse,'Your workspace could not open.');
    const {csrfToken}=await csrfResponse.json();
    const response=await fetch('/gateway/workspace/open',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRF-Token':csrfToken},body:'{}'});
    if(!response.ok)throw await failure(response,'Your workspace could not open. Try again.');
    const value=await response.json();refreshAfter=value.refreshAfter;return true;
  })().finally(()=>{opening=null;});
  return opening;
}
export async function gatewayGet(path,signal) {
  if(path==='/auth/mode')return {mode:await getIdentityMode()};
  await workspaceReady();
  let response=await rawGet(path,signal);
  if(response.status===401 && !signal?.aborted && identityMode==='local-workspace'){await workspaceReady(true);response=await rawGet(path,signal);}
  if(!response.ok)throw await failure(response,response.status===401?'Sign in to manage your workspace.':'Could not load your workspace. Try again.');
  return response.json();
}
export async function gatewayPost(path, body = {}, stream = false, signal) {
  await workspaceReady();
  const {csrfToken}=await gatewayGet('/auth/csrf');
  const response=await fetch('/gateway'+path,{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRF-Token':csrfToken},body:JSON.stringify(body),signal});
  if(!response.ok)throw await failure(response,'The request could not be completed.');
  if(typeof window!=='undefined' && ['/connections/activate','/connections/restore','/connections/routing'].includes(path))window.dispatchEvent(new Event('camus:engine-settings-changed'));
  return stream?response:response.json();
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

export function chatgptCallbackFailure(search) {
  if (search.get("chatgpt") !== "failed") return null;
  const messages = {
    invalid_grant: "OpenAI rejected the sign-in code. ChatGPT has not been reconnected.",
    invalid_state: "This sign-in attempt expired or the app restarted before it finished.",
    identity_invalid: "ChatGPT's sign-in response could not be verified. The saved account is unchanged.",
    account_mismatch: "The returned ChatGPT account did not match the selected account.",
    registration_mismatch: "The returned app registration did not match the selected account.",
    temporarily_unavailable: "ChatGPT sign-in is temporarily unavailable. The saved account is unchanged.",
    consent_declined: "ChatGPT sign-in was not approved.",
    invalid_client: "OpenAI could not verify this app registration.",
  };
  return Object.hasOwn(messages, search.get("reason")) ? messages[search.get("reason")] : "ChatGPT sign-in did not finish. Your saved model is unchanged.";
}
