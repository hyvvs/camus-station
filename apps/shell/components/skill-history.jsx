"use client";
import {useEffect,useMemo,useState} from "react";
import {conversationOutputs,historyPageSize,groupsFor,originals,outputMessages,timeline,watchWorkspace} from "../lib/skill-history.mjs";
import {matchOutputs,outputIndex} from "../lib/skill-artifacts.mjs";
import {GeneratedLinks} from "./skill-artifacts.jsx";
import css from "./skill-library.module.css";

function Reply({id,scope,reply,results,index,files,Save}){
  const [open,toggle]=useState(false);
  const indices=useMemo(()=>[index],[index]);
  return <details onToggle={event=>{if(event.target===event.currentTarget)toggle(event.currentTarget.open);}}>
    <summary>Answer {index+1}{!open && <> · <bdi>{reply.text.slice(0,72) || "Generated attachment"}</bdi></>}
      {!open && files.length>0 && <small> · <bdi>{files[0].name}</bdi>{files.length>1 && " +"+(files.length-1)}</small>}
    </summary>
    {open && <>
      {reply.text && <pre dir="auto" tabIndex={0}>{reply.text}</pre>}
      {Save && reply.text && <div className={css.tools}>
        <Save label="Save this reply" read={()=>({kind:"replies",text:reply.text})}/>
      </div>}
      <GeneratedLinks history chat={{id}} scope={scope} messages={results} indices={indices} Save={Save}/>
    </>}
  </details>;
}

function Replies({id,scope,Save}){
  const [results,set]=useState(null);
  const [query,search]=useState(""),[kind,filter]=useState("");
  const index=useMemo(()=>results?outputIndex(results,scope):[],[results,scope]);
  useEffect(()=>{
    async function read(signal){
      const data=await outputMessages(id,signal,scope);
      if(!signal.aborted)set(old=>scope && JSON.stringify(old)===JSON.stringify(data)?old:data);
    }
    if(scope)return watchWorkspace(read,()=>set(false),{shared:true});
    const controller=new AbortController();
    read(controller.signal).catch(()=>{if(!controller.signal.aborted)set(false);});
    return ()=>controller.abort();
  },[id,scope]);
  if(!results)return <p role="status">{results===false?"This conversation is unavailable.":"Reading replies…"}</p>;
  if(!results.length)return <p>No visible answers yet.</p>;
  const matches=matchOutputs(index,results,kind,query);
  return <section aria-label="Conversation outputs" className={css.excerptList}>
    {(scope || results.length>1 || index.some(row=>row.files.length) || query || kind) && <OutputFilters {...{query,search,kind,filter}}/>}
    {!matches.length && <p role="status">No matching answers in this conversation.</p>}
    {matches.map(({index,files})=><Reply key={index} reply={results[index]} {...{id,scope,results,index,files,Save}}/>)}
  </section>;
}

function OutputFilters({query,search,kind,filter}){
  return <div className={css.tools}>
      <label className={css.search}><input type="search" aria-label="Find an answer or file" placeholder="Find an answer or file"
        value={query} onChange={event=>search(event.target.value)}/></label>
      <select aria-label="Conversation output type" className={css.historySource} value={kind} onChange={event=>filter(event.target.value)}>
        <option value="">All answers</option>
        <option value="file">With files</option>
        <option value="page">With pages</option>
      </select>
    </div>;
}

// Preserve an open preview only while its own original is unchanged.
function refreshed(previous,row){
  if(!previous || JSON.stringify(previous.results)!==JSON.stringify(row.results))return row;
  return {...row,results:previous.results,index:previous.index};
}

function AcrossChats({scope,Save}){
  const [offset,page]=useState(0),[limit,extend]=useState(12);
  const [query,search]=useState(""),[kind,filter]=useState("");
  const [snapshot,set]=useState(null);
  useEffect(()=>watchWorkspace(async signal=>{
    const data=await conversationOutputs(offset,signal,scope,change=>{
      if(signal.aborted)return;
      set(old=>{
        if(!old)return old;
        if(change.listed)return {...old,rows:old.rows.filter(row=>change.listed.includes(row.id))};
        if(!change.row)return {...old,unavailable:true,rows:old.rows.filter(row=>row.id!==change.id)};
        return {...old,rows:old.rows.map(row=>row.id===change.id?refreshed(row,change.row):row)};
      });
    });
    if(!signal.aborted)set(old=>({...data,rows:data.rows.map(row=>refreshed(old?.rows?.find(r=>r.id===row.id),row))}));
  },()=>set(false),{shared:!!scope}),[offset,scope]);
  const matches=useMemo(()=>snapshot?snapshot.rows.map(row=>({
    row,answers:matchOutputs(row.index,row.results,kind,query)
  })).filter(group=>group.answers.length):[],[snapshot,query,kind]);
  const count=matches.reduce((n,group)=>n+group.answers.length,0);
  function turn(delta){
    set(null);
    extend(12);
    page(offset+delta*historyPageSize);
  }
  let remaining=limit;
  return <section aria-label="Outputs across chats" className={css.originals}>
    <p>Page {offset/historyPageSize+1} · Search replies and filenames in up to {historyPageSize} chats on this page.</p>
    <OutputFilters {...{query,kind}} search={value=>{search(value);extend(12);}} filter={value=>{filter(value);extend(12);}}/>
    {snapshot===null && <p role="status">Reading conversations…</p>}
    {(snapshot===false || snapshot?.unavailable) && <p role="status">{snapshot===false?
      "Conversations are unavailable.":"Some conversations are unavailable."}</p>}
    {snapshot && !count && <p role="status">No matching answers on this page.</p>}
    {matches.map(({row,answers})=>{
      if(remaining<=0)return null;
      const visible=answers.slice(0,remaining);
      remaining-=visible.length;
      return <div key={row.key} className={css.savedRow}>
        <div className={css.tools}>
          <strong><bdi>{row.title}</bdi></strong>
          <a href={row.href}>Open in Chat</a>
        </div>
        <div className={css.excerptList}>
          {visible.map(({index,files})=><Reply key={row.results[index].messageId ?? index}
            id={row.id} results={row.results} reply={row.results[index]} {...{index,files,scope,Save}}/>)}
        </div>
      </div>;
    })}
    <div className={css.tools}>
      {count>limit && <button type="button" onClick={()=>extend(n=>n+12)}>Show more answers</button>}
      {offset>0 && <button type="button" onClick={()=>turn(-1)}>Newer chats</button>}
      {snapshot?.more && <button type="button" onClick={()=>turn(1)}>Earlier chats</button>}
    </div>
  </section>;
}

function Recent({Save,scope}){
  const historyGroups=useMemo(()=>groupsFor(scope),[scope]);
  const [state,set]=useState({}),[query,search]=useState(""),[group,filter]=useState("");
  const [selected,expand]=useState(""),[offset,next]=useState(0),[limit,extend]=useState(12);
  useEffect(()=>{
    if(scope){
      // A refreshed page replaces its old rows. Appending here would retain
      // revoked titles, and miss deletions that shifted the next page up.
      const stop=Object.keys(historyGroups).map(kind=>{
        const unavailable=()=>set(old=>({...old,[kind]:{rows:[],error:true}}));
        return watchWorkspace(async signal=>{
          const rows=[];
          let more=false;
          for(let start=0;start<=offset;start+=32){
            const page=await originals(kind,start,signal,scope);
            if(signal.aborted)return;
            rows.push(...page.rows);
            more=page.more;
            if(!more)break;
          }
          set(old=>({...old,[kind]:{rows,more}}));
        },unavailable,{shared:true});
      });
      return ()=>stop.forEach(end=>end());
    }
    const controller=new AbortController();
    const {signal}=controller;
    for(const kind of (offset?["chats"]:Object.keys(historyGroups))){
      originals(kind,offset,signal,scope).then(({rows,more})=>{
        if(!signal.aborted)set(old=>({...old,[kind]:{more,rows:[...(old[kind]?.rows || []),...rows]}}));
      },()=>{if(!signal.aborted)set(old=>({...old,[kind]:{rows:old[kind]?.rows || [],error:true}}));});
    }
    return ()=>controller.abort();
  },[offset,scope,historyGroups]);
  const rows=useMemo(()=>timeline(Object.fromEntries(Object.entries(state).map(([k,v])=>[k,v.rows]))),[state]);
  const items=rows.filter(r=>(!group || r.group===group) &&
    [r.title,r.detail,r.kind,r.lesson?.title].join(" ").toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()));
  const waiting=Object.keys(historyGroups).filter(k=>!state[k]);
  const errors=Object.keys(historyGroups).filter(k=>state[k]?.error);
  return <>
    <p>{scope ? "Chats and notebooks in this workspace. Change branches in Chat to review other replies and files." :
      "Originals in General. Open a conversation to see its replies. Saving a copy leaves the original in place."}</p>
    <div className={css.tools}>
      <label className={css.search}><input type="search" aria-label="Search originals" placeholder="Find a session or output"
        value={query} onChange={event=>{search(event.target.value);extend(12);expand("");}}/></label>
      <select aria-label="History source" value={group} className={css.historySource} onChange={event=>{filter(event.target.value);extend(12);expand("");}}>
        <option value="">All sources</option>
        {Object.entries(historyGroups).map(([key,title])=><option key={key} value={key}>{title}</option>)}
      </select>
    </div>
    {waiting.length>0 && <p role="status">Loading originals…</p>}
    {!!errors.length && <p role="status">Unavailable · {errors.map(k=>historyGroups[k]).join(", ")}</p>}
    {!waiting.length && !items.length && <p>No matching originals here.</p>}
    <div className={css.originals}>
      {items.slice(0,limit).map(row=><div key={row.key} className={css.savedRow}>
        <button type="button" aria-expanded={selected===row.key} onClick={()=>expand(selected===row.key?"":row.key)}>
          <strong><bdi>{row.title}</bdi></strong>
          <small>{row.kind}{row.detail && " · "+row.detail}</small>
          {row.updated>0 && <time dateTime={new Date(row.updated).toISOString()}>{new Date(row.updated).toLocaleDateString()}</time>}
        </button>
        {selected===row.key && <>
          <div className={css.tools}>
            <a href={row.href}>{row.group==="chats"?"Open in Chat":"Open original · "+row.kind}</a>
            {Save && row.lesson && <>
              <a href={row.lesson.href}>Open lesson · <bdi>{row.lesson.title}</bdi></a>
              <Save label="Link lesson" read={()=>({kind:"lessons",sourceId:row.lesson.id})}/>
            </>}
            {Save && ["notes","lessons","skills","sessions"].includes(row.group) &&
              <Save label="Link original" read={()=>({kind:row.group,sourceId:row.id})}/>}
          </div>
          {row.chatId && <Replies key={row.chatId} scope={scope} id={row.chatId} Save={Save}/>}
        </>}
      </div>)}
    </div>
    {limit<items.length ? <div className={css.tools}>
      <button type="button" onClick={()=>extend(value=>value+12)}>Show more originals</button>
    </div> : (!group || group==="chats") && state.chats?.more && <div className={css.tools}><button type="button" disabled={!!waiting.length}
      onClick={()=>{set(old=>({...old,chats:{...old.chats,more:false}}));extend(value=>value+12);next(value=>value+32);}}>Earlier chats</button></div>}
  </>;
}

export function OriginalHistory({Save,scope=""}){
  const [open,toggle]=useState(false),[revision,refresh]=useState(0);
  const [across,choose]=useState(false);
  const View=across?AcrossChats:Recent;
  return <details className={css.excerpt+" "+css.saved}
    onToggle={event=>{
      if(event.target!==event.currentTarget)return;
      toggle(event.currentTarget.open);
      if(!event.currentTarget.open)choose(false);
    }}>
    <summary>Session and output history</summary>
    {open && <section aria-label="Original history">
      <div className={css.tools}>
        <button type="button" onClick={()=>choose(!across)}>{across?"Back to originals":"Search across chats"}</button>
        <button type="button" onClick={()=>refresh(v=>v+1)}>Refresh originals</button>
      </div>
      <View key={scope+"/"+revision} scope={scope} Save={scope?undefined:Save}/>
    </section>}
  </details>;
}
