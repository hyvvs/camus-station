"use client";
import {useEffect, useMemo, useRef, useState} from 'react';
import {activeWorkspaceId, scopedUrl} from './tutor-workspace-scope';
import {retrievedPages, savedPages} from './chat-sources.mjs';
import styles from './chat-sources.module.css';

function requestFor(workspace) {
  return (path,signal) => {
    if (activeWorkspaceId() !== workspace) throw Error('Workspace changed');
    return fetch(scopedUrl(path,workspace),{cache:'no-store',redirect:'error',signal});
  };
}

function Preview({page,workspace}) {
  const [image,setImage] = useState(null);
  const [problem,setProblem] = useState('');
  useEffect(()=>{
    const controller = new AbortController();
    let url;
    async function open() {
      const response = await requestFor(workspace)(page.url,controller.signal);
      if (response.status === 422) {
        setProblem('The saved page no longer matches this file. Check the original in Knowledge.');
        return;
      }
      if (!response.ok || response.headers.get('X-Source-Document-ID') !== page.digest ||
          response.headers.get('Content-Type')?.split(';')[0] !== 'image/png') throw Error('Page unavailable');
      const blob = await response.blob();
      if (controller.signal.aborted || activeWorkspaceId() !== workspace) return;
      url = URL.createObjectURL(blob);
      setImage(url);
    }
    open().catch(()=>{if (!controller.signal.aborted) setProblem('Couldn’t open this page. Select it again to retry.');});
    return ()=>{controller.abort(); if (url) URL.revokeObjectURL(url);};
  },[page.url,page.digest,workspace]);
  return <div className={styles.preview}>
    <strong>{page.kb} · {page.file} · p. {page.number}</strong>
    {page.excerpt && (page.excerpt.length > 150 || page.excerpt.split('\n').length > 4
      ? <details><summary>Retrieved text</summary><p>{page.excerpt}</p></details>
      : <p>{page.excerpt}</p>)}
    {problem || !image ? <span role="status">{problem || 'Opening page…'}</span> :
      <div className={styles.scroll} role="region" aria-label="Original page" tabIndex={0}>
        <img onLoad={event=>{
          const group = event.currentTarget.closest('[role="group"]');
          const selected = group?.querySelector('button[aria-expanded="true"]');
          if (selected && selected.getClientRects().length) selected.scrollIntoView({block:'start',behavior:'instant'});
        }} src={image} alt={page.name+' · page '+page.number} onError={()=>setProblem('Couldn’t display this page. Select it again to retry.')} />
      </div>}
  </div>;
}

function PageList({session,message,turn,workspace,events,selected,stored}) {
  const live = useMemo(()=>retrievedPages(events,selected),[events,selected]);
  const [saved,setSaved] = useState(null);
  const [status,setStatus] = useState('');
  const [active,setActive] = useState(null);
  const [all,setAll] = useState(false);
  const inflight = useRef(null);
  useEffect(()=>()=>inflight.current?.abort(),[]);
  const pages = saved ?? live;
  async function restore() {
    if (inflight.current) return;
    const controller = inflight.current = new AbortController();
    setStatus('loading');
    try {
      const restored = await savedPages({session,message,turn,selected,request:requestFor(workspace),signal:controller.signal});
      if (controller.signal.aborted || activeWorkspaceId() !== workspace) return;
      setSaved(restored);
      setStatus(restored.length ? '' : 'empty');
    } catch {
      if (!controller.signal.aborted) setStatus('error');
    } finally { inflight.current = null; }
  }
  if (!pages.length) {
    if (!stored) return null;
    return <div className={styles.sources}>
      {status === 'empty' ? <span role="status">No PDF pages were recorded for this answer.</span> :
        <button type="button" onClick={restore} disabled={status==='loading'}>
          {status==='loading'?'Loading sources…':status==='error'?'Retry loading sources':'View sources'}
        </button>}
    </div>;
  }
  const current = pages.find(p=>p.key===active);
  const multiple = new Set(pages.map(page=>page.kb)).size>1;
  return <div className={styles.sources} role="group" aria-label="Retrieved pages">
    <span>Retrieved pages</span>
    {pages.slice(0,all?pages.length:3).map(p=>
      <button key={p.key} type="button" aria-expanded={p.key===active} title={p.kb+' · '+p.file}
        onClick={()=>setActive(p.key===active?null:p.key)}>
        {multiple && p.kb+' · '}{p.name} · p. {p.number}
      </button>)}
    {pages.length>3 && <button type="button" aria-expanded={all}
      onClick={()=>{setAll(!all);setActive(null);}}>{all?'Show fewer':'+'+(pages.length-3)+' more'}</button>}
    {current && <Preview key={current.key} page={current} workspace={workspace} />}
  </div>;
}

export default function ChatSources({snapshot,session,message,trace,events}) {
  const selected = snapshot?.knowledgeBases;
  if (!Array.isArray(selected) || !selected.length) return null;
  const workspace = snapshot.workspaceId ?? activeWorkspaceId();
  if (workspace !== activeWorkspaceId()) return null;
  const turn = trace?.turn_id;
  return <PageList key={JSON.stringify([workspace,session,message,turn,selected])}
    {...{workspace,session,message,turn,selected,events}} stored={Boolean(session && message && turn && trace.truncated)} />;
}
