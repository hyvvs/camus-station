"use client";

import {useCallback, useLayoutEffect, useRef, useState} from "react";

// Keep the draft and the version that produced it together. A background
// refresh, a run finishing, or the return from a different tool can deliver
// a more recent document. None of those authorizes rebasing the draft.
export function useMemoryEditor({layer, docKey, apiFetch, apiUrl, setToast, t}) {
  const url = "/api/memory/doc/"+layer+"/"+docKey+"/checked";
  const [state, set] = useState({});
  const pending = useRef(null);
  const refreshAfterSave = useRef(false);
  const active = state.url === url ? state : {};
  const {saved, draft, latest, failed, saving} = active;
  const editing = draft !== undefined;

  const savedLabel = t("Saved");
  const sync = useCallback(async (edit, poll=false)=>{
    if (pending.current) {
      if (poll) return;
      if (pending.current.writing) {refreshAfterSave.current=true; return;}
      pending.current.abort();
    }
    const job = new AbortController();
    job.writing = !!edit;
    pending.current = job;
    if (edit) set(old=>({...old,saving:true}));
    try {
      const endpoint=apiUrl(url);
      const opts={cache:"no-store",signal:job.signal};
      let response=await apiFetch(endpoint,edit ? {...opts,method:"PUT",
        headers:{"Content-Type":"application/json"},body:JSON.stringify(edit)} : opts);
      const conflict=edit && response.status===409;
      if (conflict && !job.signal.aborted) response=await apiFetch(endpoint,opts);
      if (!response.ok) throw Error();
      const next=await response.json();
      if (job.signal.aborted) return;
      if (!/^[a-f0-9]{64}$/.test(next?.revision) || typeof next.content!=="string") throw Error();
      const committed=edit && !conflict;
      set(old=>{
        if (!committed && old.url===url && old.draft!==undefined) {
          return {...old,saving:false,failed:false,latest:old.saved.revision===next.revision ? null : next};
        }
        if (old.url===url && old.saved?.revision===next.revision && !old.failed && !old.saving) return old;
        return {url,saved:next};
      });
      if (committed) setToast(savedLabel);
    } catch {
      if (!job.signal.aborted) set(old=>({...old,url,failed:true,saving:false}));
    } finally {
      if (job===pending.current) {
        pending.current=null;
        if (refreshAfterSave.current) {
          refreshAfterSave.current=false;
          void sync();
        }
      }
    }
  },[url,apiFetch,apiUrl,setToast,savedLabel]);
  const loadDoc=useCallback(()=>sync(),[sync]);
  useLayoutEffect(()=>{
    set(old=>old.url===url ? {...old,saving:false} : {url});
    void loadDoc();
    const refresh=()=>{if (!document.hidden) void sync(null,true);};
    const timer=setInterval(refresh,30000);
    window.addEventListener("online",refresh);
    document.addEventListener("visibilitychange",refresh);
    return ()=>{
      pending.current?.abort();
      pending.current=null;
      refreshAfterSave.current=false;
      clearInterval(timer);
      window.removeEventListener("online",refresh);
      document.removeEventListener("visibilitychange",refresh);
    };
  },[url,loadDoc,sync]);

  return {
    loadDoc, content:saved?.content ?? "", revision:saved?.revision, editing, saving,
    ready:!!saved && !saving && !latest && !failed,
    editorValue:draft ?? "",
    start:()=>set(old=>old.saved ? {...old,draft:old.saved.content} : old),
    cancel:()=>set(old=>({...old,saved:old.latest || old.saved,latest:null,draft:undefined})),
    setEditorValue:value=>set(old=>({...old,draft:value})),
    saveDoc:()=>sync({revision:saved.revision,content:draft}),
    notice: failed ? <div role="alert" className="text-sm">
      {t("Couldn’t verify the saved version.")} <button type="button" className="underline" onClick={loadDoc}>{t("Retry")}</button>
    </div> : latest ? <div role="alert" className="min-w-0 text-sm">
      <p>{t("Memory changed elsewhere. Compare the saved version below with your draft.")}</p>
      <pre className="my-2 max-h-32 overflow-auto whitespace-pre-wrap break-words rounded-lg border border-[var(--border)] p-2 text-xs">
        {latest.content || t("The saved document is empty.")}
      </pre>
      <button type="button" className="underline" onClick={()=>set(old=>
        old.latest===latest ? {...old,saved:latest,latest:null} : old)}>
        {t("Keep my draft and edit against this version")}
      </button>
    </div> : null
  };
}
