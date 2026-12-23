"use client";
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

// The desktop popover and narrow toolbar use different portal targets. Keep
// edits with this tab's invitation so a remount cannot drop a question or
// carry it to the next offer. Selection and in-flight requests stay local.
export function HubProvider({offer,children}){
  const [form,setForm]=useState(null);
  useLayoutEffect(()=>{setForm(null);},[offer]);
  const draft=form?.offer===offer ? form : null;
  function change(patch){
    setForm(previous=>({...(previous?.offer===offer ? previous : {}),offer,...patch}));
  }
  return <HubContext.Provider value={offer?{offer,draft,change}:null}>
    {children}
  </HubContext.Provider>;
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
export function HubProposal({engine,options,selected=[],onAdd,available}){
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
  const match=pick && (pick.layer==="package" ? {...pick,source:"package",name:engine==="tutor"?pick.name:pick.id} : engine==="tutor" ? options?.find(item=>item.id===pick.id && item.source===pick.layer) : pick);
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
  if(!pick)return null;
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
      pick.dismiss();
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
      <button type="button" onClick={pick.dismiss}>Dismiss</button>
    </div>
    {error && <span role="alert">{error}</span>}
  </div>;
}
