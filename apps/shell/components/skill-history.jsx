"use client";
import {useEffect,useMemo,useState} from "react";
import {historyGroups,originals,outputMessages,timeline} from "../lib/skill-history.mjs";
import {GeneratedLinks} from "./skill-artifacts.jsx";
import css from "./skill-library.module.css";

function Replies({id,Save}){
  const [results,set]=useState(null);
  useEffect(()=>{
    const controller=new AbortController();
    outputMessages(id,controller.signal).then(data=>{
      if(!controller.signal.aborted)set(data);
    },()=>{if(!controller.signal.aborted)set(false);});
    return ()=>controller.abort();
  },[id]);
  if(!results)return <p role="status">{results===false?"This conversation is unavailable.":"Reading replies…"}</p>;
  if(!results.length)return <p>No visible answers yet.</p>;
  return <section aria-label="Conversation outputs" className={css.excerptList}>
    {results.map((reply,index)=><details key={index}>
      <summary>Answer {index+1} · <bdi>{reply.text.slice(0,72) || "Generated attachment"}</bdi></summary>
      {reply.text && <pre dir="auto" tabIndex={0}>{reply.text}</pre>}
      <div className={css.tools}>
        {reply.text && <Save label="Save this reply" read={()=>({kind:"replies",text:reply.text})}/>}
      </div>
      <GeneratedLinks chat={{id}} messages={results} indices={[index]} Save={Save}/>
    </details>)}
  </section>;
}

function Recent({Save}){
  const [state,set]=useState({}),[query,search]=useState(""),[group,filter]=useState("");
  const [selected,expand]=useState(""),[offset,next]=useState(0);
  useEffect(()=>{
    const controller=new AbortController();
    const {signal}=controller;
    for(const kind of (offset?["chats"]:Object.keys(historyGroups))){
      originals(kind,offset,signal).then(({rows,more})=>{
        if(!signal.aborted)set(old=>({...old,[kind]:{more,rows:[...(old[kind]?.rows || []),...rows]}}));
      },()=>{if(!signal.aborted)set(old=>({...old,[kind]:{rows:old[kind]?.rows || [],error:true}}));});
    }
    return ()=>controller.abort();
  },[offset]);
  const rows=useMemo(()=>timeline(Object.fromEntries(Object.entries(state).map(([k,v])=>[k,v.rows]))),[state]);
  const items=rows.filter(r=>(!group || r.group===group) &&
    [r.title,r.detail,r.kind,r.lesson?.title].join(" ").toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()));
  const waiting=Object.keys(historyGroups).filter(k=>!state[k]);
  const errors=Object.keys(historyGroups).filter(k=>state[k]?.error);
  return <>
    <p>Originals in General. Open a conversation to see its replies. Saving a copy leaves the original in place.</p>
    <div className={css.tools}>
      <label className={css.search}><input type="search" aria-label="Search originals" placeholder="Find a session or output"
        value={query} onChange={event=>{search(event.target.value);expand("");}}/></label>
      <select aria-label="History source" value={group} className={css.historySource} onChange={event=>{filter(event.target.value);expand("");}}>
        <option value="">All sources</option>
        {Object.entries(historyGroups).map(([key,title])=><option key={key} value={key}>{title}</option>)}
      </select>
    </div>
    {waiting.length>0 && <p role="status">Loading originals…</p>}
    {!!errors.length && <p role="status">Unavailable · {errors.map(k=>historyGroups[k]).join(", ")}</p>}
    {!waiting.length && !items.length && <p>No matching originals here.</p>}
    <div className={css.excerptList}>
      {items.map(row=><div key={row.key} className={css.savedRow}>
        <button type="button" aria-expanded={selected===row.key} onClick={()=>expand(selected===row.key?"":row.key)}>
          <strong><bdi>{row.title}</bdi></strong>
          <small>{row.kind} · {row.detail}</small>
          {row.updated>0 && <time dateTime={new Date(row.updated).toISOString()}>{new Date(row.updated).toLocaleDateString()}</time>}
        </button>
        {selected===row.key && <>
          <div className={css.tools}>
            <a href={row.href}>Open original · {row.kind}</a>
            {row.lesson && <>
              <a href={row.lesson.href}>Open lesson · <bdi>{row.lesson.title}</bdi></a>
              <Save label="Link lesson" read={()=>({kind:"lessons",sourceId:row.lesson.id})}/>
            </>}
            {["notes","lessons","skills","sessions"].includes(row.group) &&
              <Save label="Link original" read={()=>({kind:row.group,sourceId:row.id})}/>}
          </div>
          {row.chatId && <Replies id={row.chatId} Save={Save}/>}
        </>}
      </div>)}
    </div>
    {state.chats?.more && <div className={css.tools}><button type="button" disabled={!!waiting.length}
      onClick={()=>{set(old=>({...old,chats:{...old.chats,more:false}}));next(value=>value+32);}}>Earlier chats</button></div>}
  </>;
}

export function OriginalHistory({Save}){
  const [open,toggle]=useState(false),[revision,refresh]=useState(0);
  return <details className={css.excerpt+" "+css.saved}
    onToggle={event=>{if(event.target===event.currentTarget)toggle(event.currentTarget.open);}}>
    <summary>Session and output history</summary>
    {open && <section aria-label="Original history">
      <Recent key={revision} Save={Save}/>
      <div className={css.tools}><button type="button" onClick={()=>refresh(v=>v+1)}>Refresh originals</button></div>
    </section>}
  </details>;
}
