"use client";
import {watchWorkspace} from "../lib/skill-history.mjs";
import {createContext,useContext,useLayoutEffect,useRef,useState} from "react";
import {gatewayGet,gatewayPost} from "../lib/gateway.mjs";
import {PickerCommands} from "./hub-proposal.jsx";
import {isPackageId,packageHandles,packageLabel,removePackageHandles,unavailablePackages} from "./skill-choices.mjs";
import css from "./hub-proposal.module.css";
import {activeWorkspaceId} from "./tutor-workspace-scope";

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
