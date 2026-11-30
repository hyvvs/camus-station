'use client';

import { useEffect, useState } from 'react';
import { gatewayGet, gatewayPost } from '../lib/gateway.mjs';

export function Account({ home = "/" }) {
  const [session, setSession] = useState(null);
  const [error, setError] = useState('');
  useEffect(() => { gatewayGet('/auth/session').then(setSession).catch(() => setSession(null)); }, []);
  async function logout() {
    try { await gatewayPost('/auth/logout'); window.location.assign(home); }
    catch { setError('Could not sign out. Try again.'); }
  }
  return <div className="account">
    {session?.authenticated ? <button className="account-button" onClick={logout}>Sign out</button> :
      <a className="account-button" href={home === "/" ? "/sign-in" : new URL("sign-in", home).href}>Sign in</a>}
    {error && <span role="alert" className="account-error">{error}</span>}
  </div>;
}

export function Login() {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [ready, setReady] = useState(false);
  useEffect(() => { setReady(true); }, []);
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError('');
    try { await gatewayPost('/auth/login', { username, password }); window.location.assign('/'); }
    catch (err) { setError(err.message); }
    finally { setBusy(false); setPassword(''); }
  }
  return <form className="sign-in-form" data-login-ready={ready} onSubmit={submit}>
    <label>Username<input autoComplete="username" disabled={!ready} required value={username} onChange={e => setUsername(e.target.value)}/></label>
    <label>Password<input autoComplete="current-password" type="password" disabled={!ready} required value={password} onChange={e => setPassword(e.target.value)}/></label>
    {error && <p role="alert" className="chat-error">{error}</p>}
    <button className="primary-action" type="submit" disabled={!ready || busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
  </form>;
}
