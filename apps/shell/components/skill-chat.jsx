'use client';

import { useEffect, useState } from 'react';
import { gatewayGet, gatewayPost, consumeStream } from '../lib/gateway.mjs';

export function SkillChat({ settingsUrl, tutorUrl }) {
  const [session, setSession] = useState(null);
  const [chats, setChats] = useState([]);
  const [chat, setChat] = useState(null);
  const [messages, setMessages] = useState([]);
  const [text, setText] = useState('');
  const [reply, setReply] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  async function open(id) {
    const result = await gatewayGet('/skill-chats/' + encodeURIComponent(id));
    setChat(result); setMessages(result.messages || []); setReply('');
    window.history.replaceState(null, '', '/skill-chat?id=' + encodeURIComponent(id));
  }
  async function refreshChats() {
    const result = await gatewayGet('/skill-chats');
    setChats(result.chats);
  }
  useEffect(() => {
    (async () => {
      try {
        const account = await gatewayGet('/auth/session'); setSession(account);
        if (account.authenticated) {
          await refreshChats();
          const id = new URLSearchParams(window.location.search).get('id');
          if (id) await open(id);
        }
      } catch (err) { setError(err.message); }
      finally { setLoading(false); }
    })();
  }, []);
  async function start() {
    setBusy(true); setError('');
    try {
      const created = await gatewayPost('/skill-chats/socratic');
      await refreshChats(); await open(created.chatId);
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }
  async function send(event) {
    event.preventDefault();
    if (!chat || !text.trim() || busy) return;
    const prompt = text.trim();
    setText(''); setBusy(true); setError(''); setReply('');
    setMessages(previous => [...previous, { role: 'user', content: prompt, id: 'pending-' + Date.now() }]);
    let terminal = false;
    let modelUnavailable = false;
    try {
      const response = await gatewayPost('/skill-chats/' + chat.chatId + '/messages', { text: prompt }, true);
      await consumeStream(response, event => {
        if (event.type === 'content') setReply(previous => previous + event.content);
        if (event.type === 'error') {
          setError(event.message); terminal = true;
          modelUnavailable = event.code === 'model_unavailable';
        }
        if (event.type === 'done') {
          terminal = true;
          if (event.status !== 'completed') setError('The tutor did not complete this reply. Check model settings.');
        }
      });
      if (!terminal) setError('The reply was interrupted. Reopen the conversation to check its progress.');
      await open(chat.chatId);
      await refreshChats();
    } catch (err) {
      setError(err.message);
      // Reconcile the optimistic row with the native transcript. A failed
      // transport can still have accepted the turn, so do not retry silently.
      try { await open(chat.chatId); } catch {}
    }
    finally { if (modelUnavailable) setText(prompt); setBusy(false); }
  }
  async function choose(id) {
    if (busy) return;
    setError('');
    try { await open(id); } catch (err) { setError(err.message); }
  }
  return <div className="skill-workspace">
    <div className="chat-header">
      <div><p className="eyebrow">GUIDED LEARNING</p><h1>Socratic tutor</h1>
        <p>Build understanding, one question at a time.</p></div>
      <a href={settingsUrl} className="secondary-action">Model settings <span aria-hidden="true">↗</span></a>
    </div>
    <div className="chat-layout">
      <aside className="chat-history" aria-label="Saved conversations">
        <div className="chat-history-top"><h2>Conversations</h2>
          {session?.authenticated && <button className="new-chat" onClick={start} disabled={busy || loading}>+ New</button>}
        </div>
        {chats.map((item, index) => <button key={item.chatId} className={'chat-history-item ' + (item.chatId === chat?.chatId ? 'selected' : '')} disabled={busy} onClick={() => choose(item.chatId)}>
          <strong>Socratic session {index + 1}</strong><small>{item.nativeSessionId ? 'Continue learning' : 'Ready to begin'}</small>
        </button>)}
        {!chats.length && <p className="quiet-text">Your saved conversations appear here.</p>}
      </aside>
      <section className="chat-surface" aria-label="Socratic conversation">
        <header className="skill-bar"><span className="skill-icon">S</span><div><strong>Socratic tutor</strong><small>Guided practice · DeepTutor</small></div>
          {chat && <span className="active-skill"><i/> Skill active</span>}
        </header>
        <div className="chat-transcript" aria-live="polite">
          {!messages.length && !reply && <div className="chat-empty">
            <div className="large-skill-icon">S</div>
            <h2>{chat ? 'What would you like to understand?' : 'Learn by asking questions.'}</h2>
            <p>Explore an idea, work through a tricky concept, or practice what you already know.</p>
            {loading ? <p className="quiet-text">Loading your workspace…</p> : !session?.authenticated ?
              <a href="/sign-in" className="primary-action">Sign in to begin</a> : !chat ?
              <button className="primary-action" onClick={start} disabled={busy}>{busy ? 'Preparing your tutor…' : 'Start Socratic chat'}</button> : null}
          </div>}
          {messages.map((message, index) => <article className={'chat-message ' + message.role} key={message.id ?? index}><span>{message.role === 'user' ? 'You' : 'Socratic tutor'}</span><p>{message.content}</p></article>)}
          {reply && <article className="chat-message assistant"><span>Socratic tutor</span><p>{reply}</p></article>}
          {busy && chat && !reply && <p className="quiet-text">Waiting for your tutor…</p>}
        </div>
        {error && <div className="chat-error" role="alert">{error}</div>}
        {chat && <form className="chat-composer" onSubmit={send}>
          <label className="sr-only" htmlFor="chat-message">Your message</label>
          <textarea id="chat-message" value={text} onChange={event => setText(event.target.value)} placeholder="Ask about a topic or answer the tutor…" rows="3" disabled={busy}/>
          <div className="composer-controls"><span>Model from Tutor settings</span><button className="primary-action" type="submit" disabled={!text.trim() || busy}>{busy ? 'Replying…' : 'Send ↑'}</button></div>
        </form>}
        {chat?.nativeSessionId && <a className="native-link" href={tutorUrl}>Open DeepTutor conversations ↗</a>}
      </section>
    </div>
  </div>;
}
