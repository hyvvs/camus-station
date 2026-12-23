"use client";

import {useEffect,useRef,useState} from "react";
import {ArtifactViewer} from "./skill-artifacts.jsx";
import {RefreshCw} from "lucide-react";
import {gatewayPost} from "../lib/gateway.mjs";
import {originals,watchWorkspace} from "../lib/skill-history.mjs";
import {serializeSkill} from "../lib/personal-skill-file.mjs";
import {InteractivePage} from "./interactive-page.jsx";
import css from "./skill-library.module.css";

export function downloadText(text,name,type="text/plain"){
  downloadFile(new Blob([text],{type:type+";charset=utf-8"}),name);
}

export function downloadFile(file,name){
  const href=URL.createObjectURL(file);
  const a=document.createElement("a");
  a.href=href;a.download=name;a.click();
  setTimeout(()=>URL.revokeObjectURL(href),30000);
}

export function saveMarkdown(skill){
  downloadText(serializeSkill(skill),"SKILL.md","text/markdown");
}

const savedPath="/skill-library/saved/";
const answerLabels={slack:"Slack answer",mattermost:"Mattermost answer",telegram:"Telegram answer",
  feishu:"Feishu answer",napcat:"NapCat answer",whatsapp:"WhatsApp answer",zulip:"Zulip answer",
  msteams:"Teams answer",wecom:"WeCom answer",qq:"QQ answer",dingtalk:"DingTalk answer"};
const savedLabels={trial:"Full trial",card:"Review card",file:"Generated file",page:"Generated page",tutor:"Chat trial",classroom:"Classroom trial",partner:"Partner answer",replies:"Saved replies"};

export function SaveCopy({label,read,disabled,onSaved}){
  const [busy,working]=useState(false),[error,warn]=useState(""),[done,mark]=useState(false);
  useEffect(()=>{
    if(!done)return;
    const removed=event=>{if(event.detail===done){mark(false);onSaved?.(false);}};
    window.addEventListener("camus:removed-skill-copy",removed);
    return ()=>window.removeEventListener("camus:removed-skill-copy",removed);
  },[done,onSaved]);
  async function save(){
    working(true);warn("");
    try{
      let value;
      try{value=read();}catch(e){warn(e.message);return;}
      const saved=await gatewayPost(savedPath+"save",value);
      mark(saved.id);onSaved?.(true);
      window.dispatchEvent(new Event("camus:saved-skill-copy"));
    }catch(e){warn(e.status ? e.message : "Couldn’t confirm saving. Check saved items before retrying.");}
    finally{working(false);}
  }
  return <>
    <button type="button" disabled={disabled || busy || !!done} onClick={save}>
      {busy?"Saving…":done?"Saved in Skills":label}
    </button>
    {error && <span role="alert">{error}</span>}
  </>;
}

const catalogs={lessons:"Lessons",notes:"Notebooks",skills:"Skill chats",sessions:"Classroom runs"};

// Keep only an ID. Resolve names and destinations through the same live,
// scoped inventories as Home, including after a rename or withdrawal.
function useCatalog(kind,active,revision,selection){
  const [values,set]=useState(null), [attempt,reload]=useState(0);
  const inspect=selection?.kind===kind ? selection.id : null;
  useEffect(()=>{
    set(null);
    if(!active)return;
    const update=data=>set({revision,inspect,attempt,data});
    return watchWorkspace(async signal=>{
      const {rows}=await originals(kind,0,signal);
      if(signal.aborted)return;
      const choices=new Map();
      for(const row of rows){
        // A duplicate ID must never resolve to the last row by accident.
        choices.set(row.id,choices.has(row.id)?null:row);
      }
      for(const [id,row] of choices)if(!row)choices.delete(id);
      update(choices);
    },()=>update(false),{shared:true});
  },[active,kind,revision,inspect,attempt]);
  const current=active && values?.revision===revision && values.inspect===inspect && values.attempt===attempt;
  return {data:current?values.data:null,retry:()=>reload(n=>n+1)};
}

function LinkPicker({kind,choose,available,retry,rows}){
  const [query,search]=useState("");
  const items=available && [...available.values()].filter(row=>
    row.title.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()));
  return <div className={css.linkPicker}>
    <p>Link the original in General. Its contents and permissions stay with it.</p>
    <div className={css.tools}>
      {Object.entries(catalogs).map(([key,title])=>
        <button type="button" key={key} aria-pressed={kind===key}
          onClick={()=>{choose(key);search("");}}>{title}</button>)}
    </div>
    {!available ? <div className={css.tools}>
      <span role="status">{available===false?"List unavailable.":"Checking access…"}</span>
      {available===false && <button type="button" onClick={retry}>Check again</button>}
    </div> :
      <>
        <label className={css.search}><input type="search" aria-label="Find original" placeholder="Find original"
          value={query} onChange={event=>search(event.target.value)}/></label>
        <div className={css.excerptList}>
          {!items.length && <p>No matching items.</p>}
          {items.map(row=><div key={row.key} className={css.linkRow}>
            <span><bdi>{row.title}</bdi></span>
            {rows.some(r=>r.kind===kind && r.sourceId===row.id) ? <span>Linked</span> :
              <SaveCopy label="Link" read={()=>({kind,sourceId:row.id})}/>}
          </div>)}
        </div>
      </>}
  </div>;
}

export function SavedItems({restore,disabled}){
  const [open,toggle]=useState(false), [rows,list]=useState([]), [item,show]=useState(null);
  const [filter,select]=useState(""), [more,extend]=useState(false), [pending,confirm]=useState(false);
  const [busy,work]=useState(false), [error,warn]=useState("");
  const request=useRef(0);
  const [picker,choose]=useState("");
  const needs=kind=>open && (picker===kind || rows.some(r=>r.kind===kind));
  const links={
    lessons:useCatalog("lessons",needs("lessons"),rows,item),
    notes:useCatalog("notes",needs("notes"),rows,item),
    skills:useCatalog("skills",needs("skills"),rows,item),
    sessions:useCatalog("sessions",needs("sessions"),rows,item),
  };
  async function act(action,ref={}){
    const ticket=++request.current;
    work(true);confirm(false);warn("");
    try{
      const data=await gatewayPost(savedPath+action,ref);
      if(ticket!==request.current)return;
      if(action==="open")show(data);
      else if(action==="remove"){
        window.dispatchEvent(new CustomEvent("camus:removed-skill-copy",{detail:ref.id}));
        show(null);list(previous=>previous.filter(r=>r.id!==ref.id));
      }
      else{
        show(null);extend(data.length===20);
        list(previous=>ref.before?[...previous,...data]:data);
      }
    }catch(e){
      if(ticket===request.current)warn(e.status?e.message:"Couldn’t open your saved items. Try refreshing.");
    }finally{if(ticket===request.current)work(false);}
  }
  useEffect(()=>{
    if(!open)return;
    const refresh=()=>act("list");
    refresh();
    window.addEventListener("camus:saved-skill-copy",refresh);
    return ()=>{request.current++;window.removeEventListener("camus:saved-skill-copy",refresh);};
  },[open]);
  const [query,search]=useState("");
  const generated=kind=>kind==="file" || kind==="page";
  function title(row){
    if(row.kind==="card")return "Review card · "+(row.channel==="partner"?"Partner":answerLabels[row.channel]);
    if(row.kind==="trial")return "Full trial · "+(row.engine==="tutor"?"Chat":"Classroom");
    if(row.kind==="version")return row.handle;
    if(generated(row.kind))return (row.label?row.label+" · ":"")+savedLabels[row.kind];
    if(Object.hasOwn(catalogs,row.kind))return links[row.kind].data?.get?.(row.sourceId)?.title || catalogs[row.kind];
    return answerLabels[row.channel] || savedLabels[row.kind];
  }
  async function earlier(){
    if(!rows.length)return act("list");
    const ticket=++request.current;
    let before=rows.at(-1).id;
    work(true);warn("");confirm(false);
    try{
      while(ticket===request.current){
        const data=await gatewayPost(savedPath+"list",{before});
        if(ticket!==request.current)return;
        if(data.length && data.at(-1).id===before)throw Error();
        list(previous=>[...previous,...data]);
        extend(data.length===20);
        if(data.length<20)return;
        before=data.at(-1).id;
      }
    }catch{if(ticket===request.current)warn("History changed. Refresh to try again.");}
    finally{if(ticket===request.current)work(false);}
  }
  const filtered=rows.filter(r=>item?.id===r.id || (filter==="generated" ? generated(r.kind) :
    !filter || (filter==="version")===(r.kind==="version")) &&
    title(r)?.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()));
  return <details className={css.excerpt+" "+css.saved} open={open}
    onToggle={e=>{if(e.target===e.currentTarget){
      toggle(e.currentTarget.open);
      if(!e.currentTarget.open){choose("");search("");show(null);list([]);warn("");confirm(false);extend(false);work(false);}
    }}}>
    <summary>Saved versions and outputs</summary>
    {open && <section aria-label="Saved items">
      <div className={css.tools}>
        {[["","All saved"],["version","Versions"],["output","Outputs"],["generated","Files & pages"]].map(([key,title])=>
          <button type="button" key={key} aria-pressed={filter===key} disabled={busy}
            onClick={()=>{choose("");search("");select(key);show(null);confirm(false);}}>{title}</button>)}
        <button type="button" aria-expanded={!!picker} disabled={busy}
          onClick={()=>{choose(picker?"":"lessons");select("");search("");confirm(false);show(null);}}>
          {picker?"Close picker":"Link original"}</button>
        <button type="button" aria-label="Refresh saved items" disabled={busy} onClick={()=>act("list")}><RefreshCw size={16}/></button>
      </div>
      {!picker && <label className={css.search}><input type="search"
        aria-label={filter==="generated"?"Find saved links":"Search saved history"}
        placeholder={filter==="generated"?"Find by label":"Find a label, source or type"} value={query}
        onChange={event=>{search(event.target.value);show(null);confirm(false);}}/></label>}
      {more && <div className={css.tools}>
        <button type="button" disabled={busy} onClick={earlier}>Load all earlier items</button>
      </div>}
      {picker && <LinkPicker kind={picker} choose={choose} available={links[picker].data} retry={links[picker].retry} rows={rows}/>}
      {busy && <p role="status">Updating saved items…</p>}
      {error && <p role="alert">{error}</p>}
      {!busy && !error && !filtered.length && <p>{more?"No matches here. Load earlier items to continue.":
        filter==="generated"?"Select an assistant reply with a file or HTML page under From a chat, then link it here.":
        "Save a draft version, trial answer or selected chat replies to find them here."}</p>}
      {filtered.map(row=>{
        const {id,revision,kind,handle,savedAt,sourceId}=row;
        const artifact=generated(kind);
        const linked=artifact || Object.hasOwn(catalogs,kind);
        const original=linked && links[kind]?.data?.get?.(sourceId);
        const active=item?.id===id, version=kind==="version";
        return <div key={id} className={css.savedRow}>
          <button type="button" aria-expanded={active} disabled={busy} onClick={()=>{
            confirm(false);if(active)show(null);else act("open",{id,revision});
          }}>
            <strong><bdi>{title(row)}</bdi></strong>
            <time dateTime={savedAt}>{new Date(savedAt).toLocaleString()}</time>
          </button>
          {active && <>
            {version && <p dir="auto">{item.description}</p>}
            {kind==="trial" && <>
              <p><bdi>{item.provider} · {item.model}</bdi></p>
              <details><summary>Trial instructions</summary><pre dir="auto" tabIndex={0}>{item.instructions}</pre></details>
              <strong dir="auto">{item.question}</strong>
            </>}
            {kind==="card" ? <><InteractivePage item={item} card source={item.text}/><details><summary>Answer text</summary><pre dir="auto" tabIndex={0}>{item.text}</pre></details></> : artifact ? <ArtifactViewer item={item}/> : linked ? (original ? <a href={original.href}>Open original · {original.kind}</a> :
              <div className={css.tools}>
                <span role="status">{links[kind].data===null?"Checking access…":"Original unavailable. Your link is still saved."}</span>
                {links[kind].data!==null && <button type="button" disabled={busy} onClick={links[kind].retry}>Check again</button>}
              </div>) :
              <pre dir="auto" tabIndex={0}>{version?item.instructions:item.text}</pre>}
            <div className={css.tools}>
              {version && <button type="button" disabled={busy || disabled} onClick={()=>{
                restore({handle:handle.slice(3),description:item.description,instructions:item.instructions});
                toggle(false);
              }}>Use as draft</button>}
              {!linked && <button type="button" onClick={()=>version?saveMarkdown(item):downloadText(item.text,"camus-"+kind+".txt")}>
                {version?"Download SKILL.md":"Download text"}</button>}
              {kind==="trial" && <button type="button" onClick={()=>downloadText(
                [item.engine,item.provider,item.model,item.instructions,item.question,item.text].join("\n\n"),"camus-trial.txt")}>Download full trial</button>}
              {pending ? <>
                <span>{linked?"Remove just this link?":"Remove just this saved copy?"}</span>
                <button type="button" onClick={()=>confirm(false)}>Keep</button>
                <button type="button" disabled={busy} onClick={()=>act("remove",{id,revision})}>{linked?"Remove link":"Remove copy"}</button>
              </> : <button type="button" disabled={busy} onClick={()=>confirm(true)}>Remove</button>}
            </div>
          </>}
        </div>;
      })}
      {more && <div className={css.tools}><button type="button" disabled={busy}
        onClick={()=>act("list",rows.length?{before:rows.at(-1).id}:{})}>Earlier items</button></div>}
    </section>}
  </details>;
}
