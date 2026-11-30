'use client';

import { useEffect, useState } from 'react';
import { BRAND } from '../lib/brand.mjs';
import { gatewayGet, gatewayPost, getIdentityMode, workspaceReady } from '../lib/gateway.mjs';

export function Account({ home = "/" }) {
  const [session, setSession] = useState(null);
  const [error, setError] = useState('');
  const [signingOut,setSigningOut]=useState(false);
  useEffect(()=>{try{const message=sessionStorage.getItem('camus.logoutNotice');if(message){setError(message);sessionStorage.removeItem('camus.logoutNotice');}}catch{}},[]);
  useEffect(() => {
    let stopped=false;
    async function load(){try{const value=await gatewayGet('/auth/session');if(!stopped){setSession(value);setError('');}}catch(e){if(!stopped)setError(e.message);}}
    load();
    const refresh=()=>workspaceReady().catch(e=>{if(!stopped)setError(e.message);});
    const timer=setInterval(refresh,60000);window.addEventListener('focus',refresh);
    return()=>{stopped=true;clearInterval(timer);window.removeEventListener('focus',refresh);};
  }, []);
  if(session?.mode==='local-workspace')return <div className="account"><a className="account-button" href={home==='/'?'/settings/connections':new URL('settings/connections',home).href}>AI settings</a></div>;
  async function logout() {
    setSigningOut(true);try { const result=await gatewayPost('/auth/logout'); if(result.chatgptRevocationConfirmed===false){try{sessionStorage.setItem('camus.logoutNotice',result.message);}catch{window.alert(result.message);}}window.location.assign(home); }
    catch { setError('Could not sign out. Try again.');setSigningOut(false); }
  }
  return <div className="account">
    {session===null ? null : session.authenticated ? <button className="account-button" disabled={signingOut} onClick={logout}>{signingOut?"Signing out...":"Sign out"}</button> :
      <a className="account-button" href={home === "/" ? "/sign-in" : new URL("sign-in", home).href}>Sign in</a>}
    {error && <span role="alert" className="account-error">{error}</span>}
  </div>;
}

function LegacyLogin() {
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


export function Login() {
  const [mode,setMode]=useState(null),[error,setError]=useState('');
  async function open(){setError('');try{const value=await getIdentityMode();setMode(value);if(value==='local-workspace'){await workspaceReady(true);window.location.replace('/');}}catch(e){setError(e.message);}}
  useEffect(()=>{open();},[]);
  return <section className="sign-in-card">
    {mode==='account'?<><p className="eyebrow">YOUR WORKSPACE</p><h1>Sign in to {BRAND.name}</h1><p>Access your learning conversations and tools.</p><LegacyLogin/></>:<><h1>Opening your workspace</h1><p>Your personal learning tools are opening.</p>{error && <><p role="alert">{error}</p><button className="secondary-action" onClick={open}>Try again</button></>}</>}
  </section>;
}
