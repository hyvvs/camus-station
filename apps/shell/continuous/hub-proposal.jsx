"use client";
import {createContext,useContext,useLayoutEffect,useRef,useState} from "react";
import {gatewayPost} from "../lib/gateway.mjs";
import {activeWorkspaceId} from "./tutor-workspace-scope";
import {useTopicWriter} from "./chat-extensions.jsx";
import css from "./hub-proposal.module.css";

export const HubContext=createContext(null);

// This is an invitation in the current tab, never an authorization. The
// native picker still owns the draft and the worker still verifies the pin.
export function HubProposal({engine,options,selected=[],onAdd}){
  const intent=useContext(HubContext);
  const writeTopic=useTopicWriter();
  const [topic,edit]=useState("");
  const [busy,working]=useState(false),[error,warn]=useState("");
  const request=useRef(null),apply=useRef(null);
  const pick=intent?.engine===engine ? intent : null;
  const match=pick && (pick.layer==="package" ? {...pick,source:"package",name:engine==="tutor"?pick.name:pick.id} : engine==="tutor" ? options?.find(item=>item.id===pick.id && item.source===pick.layer) : pick);
  const existing=pick && selected.includes(engine==="tutor"?pick.id:"/"+match.name);
  useLayoutEffect(()=>{
    apply.current=match && !existing ? (decision,text)=>{
      if(text && engine==="tutor")writeTopic(text);
      onAdd(match,decision,text);
    } : null;
  });
  useLayoutEffect(()=>{
    warn("");working(false);edit("");
    return ()=>{request.current?.abort();request.current=null;};
  },[pick]);
  if(!pick)return null;
  async function add(){
    if(request.current || !apply.current)return;
    const text=topic.trim();
    if(/(^|\s)[/@]\S/u.test(text)){
      warn("Add commands and mentions directly in the draft.");
      return;
    }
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
    {!existing && <input aria-label="Study topic" placeholder="Add a topic or question (optional)"
      dir="auto" maxLength={1500} disabled={busy} value={topic}
      onChange={event=>{edit(event.target.value);warn("");}}
      onKeyDown={event=>{event.stopPropagation();if(event.key==="Enter")event.preventDefault();}}/>}
    <div>
      {!existing && <button type="button" onClick={add} disabled={busy || !match}>{busy?"Checking…":"Add to draft"}</button>}
      <button type="button" onClick={pick.dismiss}>Dismiss</button>
    </div>
    {error && <span role="alert">{error}</span>}
  </div>;
}
