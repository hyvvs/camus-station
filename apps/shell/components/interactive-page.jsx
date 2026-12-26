"use client";
import {useContext,useEffect,useRef,useState} from "react";
import {StudyHomeContext} from "./frame-boundary.jsx";
import {openArtifact} from "../lib/skill-artifacts.mjs";
import {pageRequest,plainReply,studyDocument} from "../lib/study-page.mjs";
import css from "./skill-library.module.css";

function Reader({item,source,card}){
  const frame=useRef(null), request=useRef(null);
  const [documentState,show]=useState(null), [draft,review]=useState(null);
  const [busy,working]=useState(false),[notice,announce]=useState("");
  const context=useContext(StudyHomeContext);
  function open(dark){
    try{show({...studyDocument(source,card,dark),dark});}
    catch{show({failed:true});}
  }
  useEffect(()=>{
    open(getComputedStyle(document.documentElement).colorScheme.includes("dark"));
    return ()=>request.current?.abort();
  },[source,card]);
  useEffect(()=>{
    function receive(event){
      const value=pageRequest(event,frame.current?.contentWindow,documentState?.token);
      if(value && !request.current){review(value);announce("");}
    }
    window.addEventListener("message",receive);
    return ()=>window.removeEventListener("message",receive);
  },[documentState]);
  async function accept(){
    if(request.current || !draft.text.trim())return;
    if(draft.action==="copy"){
      try{await navigator.clipboard.writeText(draft.text);announce("Copied.");}
      catch{announce("Select the text above to copy it.");}
      return;
    }
    if(!plainReply(draft.text))return;
    const controller=new AbortController();
    request.current=controller;
    working(true);announce("");
    try{
      if(!card && (await openArtifact(item,controller.signal)).text!==source)throw Error();
      if(!controller.signal.aborted)context.reviewReply(draft.text.trim(),card?"":item.sourceId);
    }catch{
      if(!controller.signal.aborted)announce("Couldn’t confirm the original. Check access or copy your reply.");
    }finally{
      if(!controller.signal.aborted){working(false);request.current=null;}
    }
  }
  if(!documentState)return null;
  if(documentState.failed)return <p role="status">This page is too large or complex. Use the text view or download it.</p>;
  return <section aria-label="Interactive study">
    <div className={css.tools}>
      <span>Offline · Camus controls only</span>
      <button type="button" onClick={()=>{
        const {token,dark}=documentState;
        frame.current?.contentWindow?.postMessage({token,dark:!dark},"*");
        show({...documentState,dark:!dark});
      }} disabled={busy}>
        {documentState.dark?"Light":"Dark"} page
      </button>
    </div>
    <iframe className={css.studyFrame} title="Interactive study page" ref={frame}
      sandbox="allow-scripts" referrerPolicy="no-referrer" srcDoc={documentState.html}/>
    {draft && <>
      <label>{draft.action==="reply"?"Review your reply":"Review text to copy"}
        <textarea value={draft.text} dir="auto" maxLength={1500} disabled={busy}
          onChange={event=>{review({...draft,text:event.target.value});announce("");}}/>
      </label>
      {draft.action==="reply" && !plainReply(draft.text) && <p>Use a plain reply without commands or mentions.</p>}
      <div className={css.tools}>
        <button type="button" disabled={busy || (draft.action==="reply"?!plainReply(draft.text):!draft.text.trim())} onClick={accept}>
          {draft.action==="copy"?"Copy reviewed text":busy?"Checking…":card?"Review in new Chat":"Review in Chat"}
        </button>
        <button type="button" onClick={()=>{request.current?.abort();request.current=null;working(false);review(null);announce("");}}>Dismiss</button>
      </div>
      {notice && <span role="status">{notice}</span>}
    </>}
  </section>;
}

export function InteractivePage({item,source,card=false,children}){
  const [active,toggle]=useState(false);
  return <>
    {!active && children}
    <div className={css.tools}><button type="button" aria-expanded={active} onClick={()=>toggle(!active)}>
      {active?"Close interactive page":card?"Study this card":"Open interactive page"}
    </button></div>
    {active && <Reader item={item} source={source} card={card}/>}
  </>;
}
