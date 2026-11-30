'use client';

import { useEffect, useState } from 'react';
import { gatewayGet, gatewayPost } from '../lib/gateway.mjs';

export function Account({ home = "/" }) {
  const [session, setSession] = useState(null);
  const [error, setError] = useState('');
  const [signingOut,setSigningOut]=useState(false);
  useEffect(()=>{try{const message=sessionStorage.getItem('camus.logoutNotice');if(message){setError(message);sessionStorage.removeItem('camus.logoutNotice');}}catch{}},[]);
  useEffect(() => { gatewayGet('/auth/session').then(setSession).catch(() => setSession(null)); }, []);
  async function logout() {
    setSigningOut(true);try { const result=await gatewayPost('/auth/logout'); if(result.chatgptRevocationConfirmed===false){try{sessionStorage.setItem('camus.logoutNotice',result.message);}catch{window.alert(result.message);}}window.location.assign(home); }
    catch { setError('Could not sign out. Try again.');setSigningOut(false); }
  }
  return <div className="account">
    {session?.authenticated ? <button className="account-button" disabled={signingOut} onClick={logout}>{signingOut?"Signing out...":"Sign out"}</button> :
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
  const [chatgpt, setChatgpt] = useState(false);
  useEffect(() => { setReady(true); gatewayGet("/chatgpt/sign-in/available").then(result=>setChatgpt(result.available)).catch(()=>{}); if(new URLSearchParams(location.search).get("chatgpt")==="failed")setError("ChatGPT sign-in did not finish. Try again or sign in locally."); }, []);
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError('');
    try { await gatewayPost('/auth/login', { username, password }); window.location.assign('/'); }
    catch (err) { setError(err.message); }
    finally { setBusy(false); setPassword(''); }
  }
  async function continueChatGPT() { setBusy(true);setError("");try { const result=await gatewayPost("/chatgpt/sign-in/start"); if(new URL(result.authorizeUrl).origin!=="https://auth.openai.com")throw new Error("Invalid sign-in destination.");window.location.assign(result.authorizeUrl); } catch(err){setError(err.message);setBusy(false);} }
  return <form className="sign-in-form" data-login-ready={ready} onSubmit={submit}>
    {chatgpt && <button className="secondary-action" type="button" disabled={!ready||busy} onClick={continueChatGPT}>Continue with ChatGPT</button>}
    {!chatgpt && <p className="muted">Sign in locally to connect ChatGPT or another model provider.</p>}
    <label>Username<input autoComplete="username" disabled={!ready} required value={username} onChange={e => setUsername(e.target.value)}/></label>
    <label>Password<input autoComplete="current-password" type="password" disabled={!ready} required value={password} onChange={e => setPassword(e.target.value)}/></label>
    {error && <p role="alert" className="chat-error">{error}</p>}
    <button className="primary-action" type="submit" disabled={!ready || busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
  </form>;
}
