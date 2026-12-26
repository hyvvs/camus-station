"use client";
import {watchWorkspace} from "../lib/skill-history.mjs";
import {createContext,useContext,useLayoutEffect,useRef,useState} from "react";
import {gatewayGet,gatewayPost} from "../lib/gateway.mjs";
import {PickerCommands} from "./hub-proposal.jsx";
import {isPackageId,packageHandles,packageLabel,removePackageHandles,unavailablePackages} from "./skill-choices.mjs";
import {courseDestination,deliveryQueue,recoverMaterials,recoverReferences} from "./classroom-choices.mjs";
import css from "./hub-proposal.module.css";
import {activeWorkspaceId} from "./tutor-workspace-scope";

// Only unresolved requests have a control. Checking one is read-only and
// cannot replace whatever the learner is now writing in this composer.
export function DeliveryNotice({sessionId,stageId,open,text,replace,picks,materials,native,snapshot,clearForRestore,applyRefs,courses,slides}){
  const workspace=activeWorkspaceId();
  const url=stageId ? courseDestination(stageId) : "/api/agent/sessions"+(sessionId?"/"+encodeURIComponent(sessionId)+"/messages":"");
  const [delivery,set]=useState(null), [busy,working]=useState(false);
  const latest=useRef(null),revision=useRef(0);
  // A new edit can return to the same words while the network is busy.
  useLayoutEffect(()=>{revision.current++;},[url,text,courses,slides,materials.busy,materials.materials]);
  useLayoutEffect(()=>{
    latest.current={text,materials,delivery,native,clearForRestore,applyRefs,picks,replace};
    return ()=>{latest.current=null;};
  });
  useLayoutEffect(()=>{
    let generation=0;
    const update=async event=>{
      if(event?.type==="storage" && event.key && !event.key.startsWith("camus.delivery."))return;
      const n=++generation;
      try{
        const pending=read=>{
          try{return Object.keys(read()).some(k=>k.startsWith("camus.delivery."));}catch{return false;}
        };
        if(!pending(()=>localStorage) && !pending(()=>sessionStorage)){
          set(null);return;
        }
        const {draftContext:scope}=await gatewayGet("/skill-library/draft-context");
        const queue=await deliveryQueue(scope,workspace,url);
        const row=queue?.newest();
        if(n===generation)set(old=>!row ? null : old?.row.attempt===row.attempt ? old :
          {scope,queue,row,workspace,url});
      }catch{if(n===generation)set(null);}
    };
    void update();
    const events=["storage","camus:delivery","online","focus"];
    events.forEach(name=>window.addEventListener(name,update));
    return ()=>{generation++;events.forEach(name=>window.removeEventListener(name,update));};
  },[workspace,url]);
  if(!delivery || delivery.workspace!==workspace || delivery.url!==url)return null;
  const {queue,row,scope,id,message,restore}=delivery;
  const current=()=>latest.current?.delivery===delivery && activeWorkspaceId()===workspace &&
    queue.get(row.key)?.attempt===row.attempt;
  const forget=()=>{queue.done(row.key,row.attempt);};
  async function check(){
    const atStart=revision.current;
    const empty=()=>current() && atStart===revision.current && latest.current.clearForRestore() &&
      !latest.current.materials.busy && !latest.current.materials.materials.length;
    working(true);
    try{
      if((await gatewayGet("/skill-library/draft-context")).draftContext!==scope || !current())return;
      const res=await fetch("/api/agent/sessions",{headers:{"X-Camus-Delivery":row.attempt},cache:"no-store"});
      if(!res.ok)throw Error();
      const result=await res.json();
      if(!current())return;
      if(result.state==="accepted" && result.id && (!sessionId || result.id===sessionId)){
        if(id===result.id && open && empty()){forget();open(id);return;}
        set({...delivery,id:result.id,message:"Delivered."});
      }else if(result.state==="missing" || result.state==="retryable"){
        const draft=await queue.draft(row);
        if(!current())return;
        if(!draft || !empty()){
          set({...delivery,message:"No receipt yet. Check the original draft."});return;
        }
        if(!restore){set({...delivery,restore:true,message:"No receipt. Your draft is available."});return;}
        const files=await recoverMaterials(draft.materialIds,fetch,delivery.omitMissing);
        if(!empty())return;
        const references=delivery.omitRefs ? {courses:[],elements:[],mentions:[]} :
          await recoverReferences(draft,snapshot,fetch,queue.revision(row));
        if((await gatewayGet("/skill-library/draft-context")).draftContext!==scope)return;
        if(!empty())return;
        const choices=(draft.camusSkillChoices??[]).map(({id,versionRef})=>({
          id,camusVersion:versionRef,name:isPackageId(id)?id:latest.current.native.find(skill=>skill.id===id)?.name
        }));
        const words=(draft.prompt??draft.text).split(/\s+/);
        if(choices.some(choice=>!choice.name || !words.includes("/"+choice.name))){
          set({...delivery,message:"Check the original skill selection before restoring."});return;
        }
        for(const file of files){
          const outcome=latest.current.materials.addExisting(file);
          if(outcome!=="staged" && outcome!=="already")throw Error();
        }
        latest.current.applyRefs(references);
        for(const choice of choices)latest.current.picks.remember(choice);
        latest.current.replace(draft.prompt??draft.text);
        const missing=files.length<(draft.materialIds?.length??0);
        const message=delivery.omitRefs ?
          (missing?"Review files and reselect references before sending.":"Reselect course or slide references before sending.") :
          (missing?"Draft restored. Reattach missing files before sending.":"Draft restored. Review before sending.");
        set({...delivery,restore:false,restored:true,message});
      }else set({...delivery,message:"Check the conversation before sending again."});
    }catch(error){
      if(current())set(error?.code==="reference" ? {...delivery,omitRefs:true,message:error.message} :
        error?.code==="pending" ? {...delivery,message:error.message} :
        error?.code==="missing-file" ? {...delivery,omitMissing:true,message:error.message} :
        {...delivery,message:"Couldn’t check delivery. Try again."});
    }finally{if(latest.current)working(false);}
  }
  const action=delivery.restored && text ? null : id ? (open && clearForRestore() && !materials.materials.length ? "Open conversation" : null) :
    restore && clearForRestore() && !materials.materials.length ?
      (delivery.omitRefs ? (delivery.omitMissing ? "Restore without references or missing files" : "Restore without references") :
        delivery.omitMissing ? "Restore without missing files" : "Restore draft") : "Check delivery";
  return <div role="status" data-camus-delivery="" className={css.access}>
    <span>{message||"Delivery unconfirmed."}</span>
    {action && <button type="button" disabled={busy} onClick={check}>{action}</button>}
    <button type="button" disabled={busy} onClick={forget}>Dismiss</button>
  </div>;
}

// The menu and all Classroom chips share one in-memory catalog. Never add
// owner-specific package titles to the native remembered-skills cache.
const checking=Object.freeze([]);
const offline=Object.freeze([]);
export const ClassroomGuidance=createContext(checking);
export const useClassroomGuidance=()=>useContext(ClassroomGuidance);

export function usePackageCatalog(engine) {
  const [guidance,setGuidance]=useState(checking);
  const workspace=activeWorkspaceId();
  useLayoutEffect(()=>{
    if(!engine || workspace!==""){setGuidance([]);return;}
    setGuidance(checking);
    return watchWorkspace(async signal=>{
      const rows=await gatewayGet("/skill-library/guidance/"+engine+"/actions",signal);
      if(!signal.aborted)setGuidance(rows.map(row=>({
        ...row,name:engine==="tutor"?row.title:row.id,source:engine==="tutor"?"account":"user",
        description:"Camus · "+(row.description || "Reviewed instructions"),camusPackage:true,hasConstraints:false
      })));
    },()=>setGuidance(offline),{shared:true,skills:true});
  },[engine,workspace]);
  return engine && workspace==="" ? guidance : [];
}

// Advisory preflight only. The native workers still check the real grant.
// A hidden tab or network failure is not proof of withdrawal.
function draftState(ids,rows,native,remove){
  const missing=unavailablePackages(ids,rows,native);
  const blocked=missing.length>0;
  const label=id=>rows.find(row=>row.id===id)?.title || packageLabel(id);
  const notice=blocked && <div role="status" data-camus-draft-access="" className={css.access}>
    <span>{rows===checking ? "Checking skill access…" : rows===offline ? "Can’t check skill access. Reconnect to send." :
      missing.length===1 ? label(missing[0])+" is unavailable." : missing.length+" skills are unavailable."}</span>
    {rows!==checking && remove && <button type="button" onClick={()=>remove(missing)}>
      {missing.length===1?"Remove from draft":"Remove unavailable skills"}
    </button>}
  </div>;
  return {blocked,label,notice};
}

export function useChatDraftSkills(selection,native,onChange){
  const ids=selection?.skills || [];
  const rows=usePackageCatalog(ids.some(isPackageId) ? "tutor" : null);
  return draftState(ids,rows,native,onChange && (missing=>onChange({...selection,
    skills:ids.filter(id=>!missing.includes(id))})));
}

export function useClassroomDraftSkills(text,native,edit){
  const rows=useClassroomGuidance();
  return draftState(packageHandles(text),rows,native,
    missing=>edit(removePackageHandles(text,missing)));
}

// Shared by the native Chat multi-select and Classroom slash menu. Keep the
// native callbacks and drafts. Removing a selection never requires a request.
export function useSkillSelection(engine, context, onPick) {
  const request=useRef(null);
  const latest=useRef(onPick);
  const [notice,show]=useState(null);
  const classroom=useClassroomGuidance();
  const tutor=usePackageCatalog(engine==="tutor" ? engine : null);
  const guidance=engine==="classroom" ? classroom : tutor;
  useLayoutEffect(()=>{latest.current=onPick;});
  useLayoutEffect(()=>{
    show(null);
    return ()=>{request.current?.abort();request.current=null;};
  },[context,engine]);
  async function choose(option,confirm=null){
    if(request.current)return;
    const controller=new AbortController();
    request.current=controller;
    const here=location.href;
    const scope=()=>engine==="tutor" ? activeWorkspaceId() : "";
    const workspace=scope();
    const current=()=>request.current===controller && location.href===here && workspace===scope();
    const timer=setTimeout(()=>{if(current())show("Checking skill…");},400);
    try {
      const result=await gatewayPost("/skill-library/select",{
        engine, workspace, id:option.id, layer:option.camusPackage?"package":option.source, confirm
      },false,controller.signal);
      if(!current())return;
      if(result.id!==option.id || (option.camusPackage && result.versionRef!==option.versionRef))throw Error();
      if(result.confirm){
        const independent=result.review==="independent";
        show(<>{option.name}{independent ? " is a separate copy. " : " changed. "}<button type="button" style={{textDecoration:"underline"}}
          onClick={()=>choose(option,result.confirm)}>{independent ? "Use this copy" : "Use this edit"} · {result.versionRef.slice(7,19)}</button></>);
        return;
      }
      show(null);
      if(engine==="tutor")latest.current(option.camusPackage?{...option,source:"package"}:option,result);
      else latest.current(result.versionRef ? {...option,camusVersion:result.versionRef} : option);
    } catch(e) {
      if(current()){
        show(e.status===409 ? "This skill changed. Reopen the picker to check availability." :
          "Couldn’t verify this skill. Try again.");
        window.dispatchEvent(new Event("camus:skills-changed"));
      }
    } finally {
      clearTimeout(timer);
      if(request.current===controller)request.current=null;
    }
  }
  const extend=(options,selected=[])=>{
    const merged=[...options];
    const missing=id=>!merged.some(row=>row.id===id || row.name===id);
    for(const row of guidance)if(missing(row.id))merged.push(row);
    for(const id of selected)if(isPackageId(id) && missing(id)){
      merged.push({id,name:"Unavailable · "+id.slice(3,-21),description:"Deselect and review in Skills",source:"account"});
    }
    return merged;
  };
  function commands(visible,filter,selected=[],close){
    const choices=visible.filter(row=>row.camusPackage && row.launcher?.commands?.length && !selected.includes(row.id));
    return <PickerCommands key={filter} engine={engine} filter={filter} choices={choices} onAdd={(row,decision,text)=>{
      if(engine==="tutor"){latest.current(row,decision);close?.();}
      else latest.current({...row,camusVersion:decision.versionRef,camusTopic:text});
    }}/>;
  }
  return {choose,extend,commands,notice:notice ? <div role="status" style={{fontSize:13,padding:"6px 12px",overflowWrap:"anywhere"}}>{notice}</div> : null};
}
