"use client";
import {createPortal} from "react-dom";
import {drafts,keepDraft,forgetDraft,resolveDraft} from "../lib/skill-recovery.mjs";
import {watchWorkspace} from "../lib/skill-history.mjs";
import {createContext,useContext,useLayoutEffect,useRef,useState} from "react";
import {CommandOptions,StudyOptions} from "../components/study-options.jsx";
import {plainReply} from "../lib/study-page.mjs";
import {commandPrompt,pickerActions,studyPrompt} from "../lib/skill-launch.mjs";
import {gatewayGet,gatewayPost} from "../lib/gateway.mjs";
import {activeWorkspaceId} from "./tutor-workspace-scope";
import {useMainComposer,useTopicWriter} from "./chat-extensions.jsx";
import css from "./hub-proposal.module.css";

const HubContext=createContext(null);

function useShelf(path){
  const [shelf,set]=useState(null);
  useLayoutEffect(()=>{
    set(null);
    if(!path)return;
    const controller=new AbortController();
    const {signal}=controller;
    async function open(){
      try{
        const {draftContext:scope}=await gatewayGet("/skill-library/draft-context",signal);
        if(!signal.aborted && scope && location.pathname===path && activeWorkspaceId()==="")
          set({scope,path,items:drafts(scope,path)});
      }catch{
        if(signal.aborted)return;
        set({path,failed:true});
        window.addEventListener("online",open,{once:true,signal});
      }
    }
    void open();
    return ()=>controller.abort();
  },[path]);
  return shelf?.path===path ? shelf : null;
}

// Keep forms above the portal so a toolbar remount never drops edits.
// Nested picker forms share only the route and owner of the outer provider.
export function HubProvider({offer:incoming,children,path=null}){
  const parent=useContext(HubContext);
  const own=useShelf(path);
  const shelf=parent?.shelf || own;
  const [resumed,resume]=useState(null), [form,setForm]=useState(null);
  const [recovery,notice]=useState(null);
  const [failure,failed]=useState(false), [removed,hide]=useState([]);
  const offer=incoming || (resumed?.shelf===shelf ? resumed : null);
  const draft=form?.offer===offer ? form : offer?.saved;
  useLayoutEffect(()=>{resume(null);notice(null);hide([]);},[incoming,path]);
  useLayoutEffect(()=>{setForm(null);failed(false);},[offer]);
  function change(patch){
    const record=draft?.record || Array.from(crypto.getRandomValues(new Uint32Array(4))).join("-");
    setForm(previous=>({...(previous?.offer===offer ? previous : offer.saved),record,offer,...patch}));
  }
  useLayoutEffect(()=>{
    if(!shelf?.scope || !offer || offer.reply || form?.offer!==offer)return;
    if(location.pathname!==shelf.path || activeWorkspaceId()!=="")return;
    try{keepDraft(shelf.scope,shelf.path,offer,form.record,form);failed(false);}
    catch{failed(true);}
  },[shelf,offer,form]);
  function discard(record){
    if(record && shelf?.scope){
      try{forgetDraft(shelf.scope,record);}
      catch{failed(true);return false;}
      hide(ids=>[...ids,record]);
    }
    return true;
  }
  function dismiss(){
    discard(draft?.record);
    if(incoming)incoming.dismiss();
    else resume(null);
  }
  const items=shelf?.items?.filter(item=>!removed.includes(item.record)) || [];
  return <HubContext.Provider value={{offer,draft,change,dismiss,shelf,items,discard,resume,recovery,notice,failure:failure || shelf?.failed}}>
    {children}
  </HubContext.Provider>;
}

function Recovery({hub,tray}){
  const {shelf,items,discard,resume,recovery,notice}=hub;
  const [busy,working]=useState(false);
  const item=items.find(v=>v.record===recovery?.record) || items[0];
  const error=recovery?.record===item.record ? recovery.error : "";
  const warn=error=>notice({record:item.record,error});
  const ticket=useRef(null);
  useLayoutEffect(()=>{
    working(false);
    return ()=>ticket.current?.abort();
  },[item,shelf]);
  async function restore(){
    const controller=new AbortController();
    ticket.current=controller;
    const {signal}=controller;
    const {id,engine,layer,path,versionRef}=item;
    working(true);warn("");
    try{
      const catalog=await gatewayGet("/skill-library?dt_workspace=",signal);
      const actions=layer==="package" ? await gatewayGet("/skill-library/guidance/"+engine+"/actions",signal) : [];
      const target=resolveDraft(item,shelf.scope,catalog,actions);
      if(!target)throw Error();
      if(engine==="classroom" && !(await gatewayGet("/engines/classroom/availability",signal)).agentRuntime)throw Error();
      const decision=await gatewayPost("/skill-library/select",{engine,id,layer,workspace:"",confirm:null},false,signal);
      if(signal.aborted)return;
      if(location.pathname!==path || activeWorkspaceId()!=="" || decision.confirm ||
         decision.id!==id || decision.versionRef!==versionRef ||
         decision.review!==(layer==="package"?"package-instructions":"personal-instructions"))throw Error();
      resume({...target,path,shelf,saved:item});
      tray?.close();
    }catch{
      if(!signal.aborted)warn("Can’t verify this version and access. Copy your text or try again.");
    }finally{if(!signal.aborted)working(false);}
  }
  // Keep the composer and its conversation unobstructed until Skills opens.
  if(tray && !tray.open)return createPortal(<small title="Unfinished skill draft">Draft</small>,tray.badge);
  return <div className={css.offer} data-camus-recovery="">
    {items.length===1 && <span>Unfinished · {item.command?"/"+item.command+" · ":""}{item.versionRef.slice(7,19)}</span>}
    {items.length>1 && <select aria-label="Unfinished skill drafts" disabled={busy} value={items.indexOf(item)}
      onChange={event=>notice({record:items[Number(event.target.value)].record})}>
      {items.map((v,i)=><option key={v.record} value={i}>{i+1} · {v.topic.slice(0,32) || v.command || v.id} · {v.versionRef.slice(7,19)}</option>)}
    </select>}
    <div>
      <button type="button" disabled={busy} onClick={restore}>{busy?"Checking…":"Resume skill draft"}</button>
      <button type="button" disabled={busy} onClick={()=>{if(!discard(item.record))warn("Couldn’t remove this tab’s copy.");}}>Discard</button>
    </div>
    {error && <><span role="alert">{error}</span>
      <output dir="auto" className={css.preview}>{[item.topic,...Object.values(item.values),...Object.values(item.fields)].filter(Boolean).join("\n")}</output></>}
  </div>;
}

// Resolve duplicate command names within the explicitly chosen skill. Keep
// this form local to the picker, including its draft and pending version check.
export function PickerCommands({engine,choices,filter,onAdd}){
  const primary=useMainComposer();
  const [selection,select]=useState(null);
  if(engine==="tutor" && !primary)return null;
  // Keep the reviewed command and its fields when the live picker refreshes.
  // Never transplant the form onto a replacement with the same name.
  const pick=selection?.row;
  const available=pick && choices.some(row=>row.id===pick.id && row.versionRef===pick.versionRef);
  const hits=pickerActions(choices,filter);
  const needle=filter.trim().toLocaleLowerCase();
  const packages=choices.filter(row=>row.title.toLocaleLowerCase().includes(needle));
  if(!pick && !hits.length && !packages.length)return null;
  return <div data-camus-commands="" className={css.commands}>
    {pick ? <PickerOffer available={available} key={pick.versionRef} engine={engine} row={pick} command={selection.command}
      onAdd={onAdd} dismiss={()=>select(null)}/> :
      <details open={hits.length>0}>
        <summary>Skill commands</summary>
        {hits.length ? hits.map(({row,action})=><button type="button" key={row.id+"/"+action.name}
          onClick={()=>select({row,command:action.name})}>
          /{action.name} · <bdi>{row.title}</bdi>
        </button>) : packages.map(row=><button type="button" key={row.id} onClick={()=>select({row})}>
          <bdi>{row.title}</bdi> · {row.launcher.commands.map(c=>"/"+c.name).join(" · ")}
        </button>)}
      </details>}
  </div>;
}

function PickerOffer({engine,row,command,onAdd,dismiss,available}){
  const [offer]=useState(()=>({...row,engine,command,name:row.title,layer:"package",dismiss}));
  return <HubProvider offer={offer}>
    <HubProposal engine={engine} onAdd={onAdd} available={available}/>
  </HubProvider>;
}

// This is an invitation in the current tab, never an authorization. The
// native picker still owns the draft and the worker still verifies the pin.
export function HubProposal({engine,options,selected=[],onAdd,available,tray}){
  const hub=useContext(HubContext), intent=hub?.offer;
  const writeTopic=useTopicWriter();
  const {topic="",fields={},expanded=false}=hub?.draft || {};
  const {command=intent?.command || "",values={}}=hub?.draft || {};
  const specific=intent?.launcher ? commandPrompt(topic,intent.launcher,command,values) : null;
  const prompt=specific || studyPrompt(topic,fields);
  const [busy,working]=useState(false),[error,warn]=useState("");
  const request=useRef(null),apply=useRef(null);
  const pick=intent?.engine===engine ? intent : null;
  const [unavailable,mark]=useState(null);
  const stale=available===false || (!!pick && pick===unavailable);
  const match=pick && (pick.layer==="package" ? {...pick,source:"package",name:engine==="tutor"?pick.name:pick.id} : engine==="tutor" ? options?.find(item=>item.id===pick.id && item.source===pick.layer) : {...pick,name:pick.handle || pick.name});
  // Classroom writes a slash handle, which can differ from a personal skill's ID.
  const existing=pick && selected.includes(engine==="tutor"?pick.id:"/"+match.name);
  useLayoutEffect(()=>{
    // Direct commands already use the live picker catalog. Invitations from
    // Skills need an independent check, including personal copies.
    if(!pick || pick.reply || available!==undefined || existing)return;
    return watchWorkspace(async signal=>{
      const current=pick.layer==="package" ?
        (await gatewayGet("/skill-library/guidance/"+engine+"/actions",signal)).find(row=>row.id===pick.id) :
        await gatewayPost("/skill-library/select",{engine,id:pick.id,layer:pick.layer,workspace:"",confirm:null},false,signal);
      if(!signal.aborted)mark(current?.versionRef===pick.versionRef && !current.confirm ? null : pick);
    },()=>mark(pick),{shared:true,skills:true,initial:false});
  },[pick,engine,available,existing]);
  useLayoutEffect(()=>{
    apply.current=match && !existing && !stale ? (decision,text)=>{
      if(text && engine==="tutor")writeTopic(text);
      onAdd(match,decision,text);
    } : null;
  });
  useLayoutEffect(()=>{
    warn("");working(false);
    return ()=>{request.current?.abort();request.current=null;};
  },[pick]);
  if(!pick)return !intent && hub?.items[0]?.engine===engine ? <Recovery hub={hub} tray={tray}/> : null;
  if(tray?.open)return null;
  if(pick.reply)return <div className={css.offer} data-camus-page-reply="">
    <strong>Page reply</strong>
    <output dir="auto" className={css.preview}>{pick.reply}</output>
    <div>
      <button type="button" onClick={()=>{
        try{
          if(engine!=="tutor" || location.pathname!==pick.path || activeWorkspaceId()!=="" || !plainReply(pick.reply))throw Error();
          writeTopic(pick.reply);
          pick.dismiss();
        }catch{warn("Check the conversation and draft, then try again.");}
      }}>Add reply to draft</button>
      <button type="button" onClick={pick.dismiss}>Dismiss</button>
    </div>
    {error && <span role="alert">{error}</span>}
  </div>;
  async function add(){
    if(request.current || !apply.current)return;
    const {text}=prompt;
    if(prompt.error){warn(prompt.error);return;}
    const controller=new AbortController();
    request.current=controller;
    working(true);warn("");
    const start=location.href;
    try{
      const data=await gatewayPost("/skill-library/select",{
        engine,id:pick.id,layer:pick.layer,workspace:"",confirm:null
      },false,controller.signal);
      if(controller.signal.aborted)return;
      if(start!==location.href || activeWorkspaceId()!=="" || !apply.current ||
         data.review!==(pick.layer==="package"?"package-instructions":"personal-instructions") || data.confirm ||
         data.versionRef!==pick.versionRef || data.id!==pick.id)throw Error();
      apply.current(data,text);
      hub.dismiss();
    }catch{
      if(!controller.signal.aborted)warn("The skill or draft changed. Reopen Skills to choose again.");
    }finally{
      if(request.current===controller){request.current=null;working(false);}
    }
  }
  return <div className={css.offer} data-camus-skill-offer={engine}>
    <strong>{pick.name}</strong>
    <span>{existing?"Already in this draft":!match?"Waiting for this skill…":"Version "+pick.versionRef.slice(7,19)}</span>
    {stale && !existing && <span role="status">This skill changed or is unavailable. Your draft is kept here.</span>}
    {!existing && <input aria-label="Study topic" placeholder="Add a topic or question (optional)"
      dir="auto" maxLength={1500} disabled={busy} value={topic}
      onChange={event=>{hub.change({topic:event.target.value});warn("");}}
      onKeyDown={event=>{event.stopPropagation();if(event.key==="Enter")event.preventDefault();}}/>}
    {!existing && pick.launcher && <CommandOptions launcher={pick.launcher} help={specific?.help} topic={topic} command={command} values={values} busy={busy}
      change={patch=>{hub.change(patch);warn("");}}/>}
    {!existing && specific?.text && <output aria-label="Draft preview" dir="auto" className={css.preview}>{specific.text}</output>}
    {!existing && !specific && <StudyOptions fields={fields} prompt={prompt} busy={busy}
      expanded={expanded} expand={value=>hub.change({expanded:value})}
      change={value=>{hub.change({fields:value});warn("");}}/>}
    <div>
      {!existing && <button type="button" onClick={add} disabled={busy || stale || !match || !!specific?.help}>{busy?"Checking…":"Add to draft"}</button>}
      <button type="button" onClick={hub.dismiss}>Dismiss</button>
    </div>
    {hub.failure && <span role="status">Can’t save edits in this tab. Keep this form open.</span>}
    {error && <span role="alert">{error}</span>}
  </div>;
}
