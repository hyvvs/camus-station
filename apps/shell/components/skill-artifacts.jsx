"use client";
import {createContext,useContext,useEffect,useRef,useState} from "react";
import {artifacts,checkArtifactAccess,openArtifact} from "../lib/skill-artifacts.mjs";
import {watchWorkspace} from "../lib/skill-history.mjs";
import {InteractivePage} from "./interactive-page.jsx";
import css from "./skill-library.module.css";

function LinkAction({name,kind,artifactId,sourceId,Save}){
  const [label,edit]=useState(""), [saved,mark]=useState(false);
  return <div className={css.actions}>
    <bdi>{name}</bdi>
    <label className={css.search}><input disabled={saved} aria-label={"Label for "+name} placeholder="Optional private label" dir="auto"
      value={label} maxLength={80} onChange={event=>edit(event.target.value)}/></label>
    <Save onSaved={mark} label={"Link "+kind} read={()=>({kind,sourceId,artifactId,...(label.trim()?{label:label.trim()}:{})})}/>
  </div>;
}

function Original({record,sourceId,scope,Save,history,messageId}){
  const [selected,select]=useState(null);
  return <>
    {Save && <LinkAction {...record} sourceId={sourceId} Save={Save}/>}
    <div className={css.tools}>
      <button type="button" aria-expanded={!!selected} onClick={()=>select(selected ? null :
        {sourceId,scope,kind:record.kind,artifactId:record.artifactId,messageId})}>
        {selected?"Close":"Preview"} <bdi>{record.name}</bdi>
      </button>
    </div>
    {selected && <ArtifactViewer compact history={history} item={selected}/>}
  </>;
}

export function GeneratedLinks({chat,messages,indices,Save,scope="",history=false}){
  const [result,show]=useState(null);
  useEffect(()=>{
    const controller=new AbortController();
    const update=items=>{if(!controller.signal.aborted)show({items,indices,messages});};
    artifacts(indices.map(i=>messages[i]),controller.signal,scope).then(update,()=>update(null));
    return ()=>controller.abort();
  },[indices,messages,scope]);
  if(result?.indices!==indices || result.messages!==messages || !indices.length)return null;
  if(!result.items)return <p>Couldn’t read generated links. Reopen this chat to try again.</p>;
  if(!result.items.length)return null;
  return <section aria-label="Generated files and pages">
    {Save && <strong>Generated files and pages</strong>}
    {Save && <p>Save a link to the original. It stays available while you can open the reply and file.</p>}
    {result.items.map(record=>{
      const messageId=scope && indices.length===1 ? messages[indices[0]]?.messageId : undefined;
      return <Original history={history} key={record.artifactId+":"+messageId} record={record}
        scope={scope} sourceId={chat.id} messageId={messageId} Save={Save}/>;
    })}
  </section>;
}

// Parse in an inert template. Only text and block boundaries ever cross into
// React. No nodes, attributes, resources, styles or links are transplanted.
function pageText(source){
  if(source.length>512*1024)return "";
  const template=document.createElement("template");
  template.innerHTML=source;
  const parts=[];
  const walk=document.createTreeWalker(template.content,NodeFilter.SHOW_ELEMENT|NodeFilter.SHOW_TEXT,{
    acceptNode(node){
      return /^(script|style|template|noscript|iframe|object|svg|math|title)$/i.test(node.localName)
        ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT;
    }
  });
  while(walk.nextNode()){
    const node=walk.currentNode;
    if(node.nodeType===Node.TEXT_NODE)parts.push(node.data);
    else if(/^(h[1-6]|p|br|div|li|tr|section|article|pre|blockquote)$/i.test(node.localName))parts.push("\n");
    else if(/^(td|th|label|button|option)$/i.test(node.localName))parts.push("  ");
  }
  return parts.join("").replace(/\n{3,}/g,"\n\n").trim();
}

function download(source){
  const link=document.createElement("a");
  link.download=source.name+(source.kind==="page" || source.ext==="csv"?".txt":"");
  link.href=URL.createObjectURL(source.blob);
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),30000);
}

export const WorkspaceHistoryContext=createContext(null);

async function checkedOriginal(item,signal,viewer){
  const source=await openArtifact(item,signal);
  // Check again after the transfer. Native publication access alone does
  // not establish that the same workspace view is still open.
  if(item.scope && viewer!==null){
    const response=await fetch("/gateway/skill-library?dt_workspace="+encodeURIComponent(item.scope),
      {cache:"no-store",redirect:"error",signal});
    const current=response.ok && await response.json();
    if(!viewer || current.scope?.id!==item.scope || current.engines?.tutor?.status!=="ready" ||
        current.scope?.historyContext!==viewer)throw Error("Workspace access changed");
  }
  return source;
}

export function ArtifactViewer({item,compact=false,history=false}){
  const viewer=useContext(WorkspaceHistoryContext);
  const [result,show]=useState(null), [attempt,reload]=useState(0);
  const [notice,announce]=useState("");
  const transfer=useRef(null);
  const [checking,setChecking]=useState(false);
  useEffect(()=>{
    const controller=new AbortController();
    const update=value=>{if(!controller.signal.aborted)show({item,attempt,...value});};
    show(null);announce("");setChecking(false);
    const timeout=setTimeout(()=>{update({error:"The original took too long to open."});controller.abort();},20000);
    checkedOriginal(item,controller.signal,viewer).then(source=>{
      const preview=item.kind==="page"?pageText(source.text):source.text;
      update({source,preview});
    }).catch(error=>update({error:error instanceof RangeError ?
      "This file is larger than 8 MiB. Open it in Chat." : "Original unavailable. Check access in Chat."})).finally(()=>clearTimeout(timeout));
    return ()=>{
      clearTimeout(timeout);controller.abort();
      transfer.current?.abort();
      transfer.current=null;
    };
  },[item,attempt,viewer]);
  useEffect(()=>{
    if(!item.scope || !result?.source || result.item!==item || result.attempt!==attempt)return;
    function unavailable(){
      transfer.current?.abort();
      transfer.current=null;
      setChecking(false);
      announce("");
      show({item,attempt,error:"Couldn’t verify this original. Check access in Chat."});
    }
    return watchWorkspace(async signal=>{
      // Recheck identity and publication access without downloading a second
      // large file. The actual copy/download always verifies the full bytes.
      await checkArtifactAccess(item,signal);
    },unavailable,{initial:false,shared:true});
  },[item,attempt,result]);
  if(!result || result.item!==item || result.attempt!==attempt)return <p role="status">Checking original…</p>;
  const {error,source,preview}=result;
  const page=item.kind==="page";
  async function exportOriginal(copy){
    if(transfer.current)return;
    const controller=new AbortController();
    transfer.current=controller;
    let active=source;
    const timeout=setTimeout(()=>controller.abort(),20000);
    try{
      // General also contains mutable legacy paths. Never download replacement
      // bytes that the learner has not seen. Inline pages are content-addressed.
      setChecking(true);announce("Checking access…");
      active=await checkedOriginal(item,controller.signal,viewer);
      if(active.contentHash!==source.contentHash){
        if(!controller.signal.aborted)show({item,attempt,error:"This file changed. Check again to review the new version."});
        announce("");
        return;
      }
      if(controller.signal.aborted)throw Error();
      announce("");
      if(copy){
        try{
          await navigator.clipboard.writeText(active.text);
          if(!controller.signal.aborted)announce("Source copied.");
        }catch{
          if(!controller.signal.aborted)announce("Download the page source to copy it.");
        }
      }else download(active);
    }catch{
      if(transfer.current===controller){
        announce("");
        show({item,attempt,error:"Couldn’t verify this original. Check access in Chat."});
      }
    }finally{
      clearTimeout(timeout);
      if(transfer.current===controller){
        transfer.current=null;
        setChecking(false);
      }
    }
  }
  const textView=preview ? <pre dir="auto" tabIndex={0}>{preview.slice(0,32000)}{preview.length>32000?"…":""}</pre> :
    <p>Download to review the full file.</p>;
  return <section aria-label="Linked output">
    {error ? <p role="alert">{error}</p> : <>
      {!compact && <strong><bdi>{source.name}</bdi></strong>}
      {item.scope && <details>
        <summary>{source.digest?"Verified workspace file":"Page from this answer"}</summary>
        <p><bdi>{source.name}</bdi> · {source.blob.size.toLocaleString()} bytes
          {item.messageId!==undefined && " · Message "+item.messageId}</p>
        {source.digest && <pre dir="ltr">SHA-256 · {source.digest}</pre>}
      </details>}
      {page && !item.scope ? <InteractivePage item={item} source={source.text}>
        <p>Text preview · Open the page for offline study controls.</p>
        {textView}
      </InteractivePage> : textView}
    </>}
    <div className={css.tools}>
      {!history && source && <a href={"/chat/"+encodeURIComponent(item.sourceId)+"?dt_workspace="+encodeURIComponent(item.scope || "")}>Open in Chat</a>}
      {source && <button type="button" disabled={checking} onClick={()=>exportOriginal(false)}>{page?"Download page source":"Download file"}</button>}
      {source && page && <button type="button" disabled={checking} onClick={()=>exportOriginal(true)}>Copy source</button>}
      <button type="button" disabled={checking} onClick={()=>reload(v=>v+1)}>Check again</button>
      {notice && <span role="status">{notice}</span>}
    </div>
  </section>;
}
