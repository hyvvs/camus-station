"use client";
import {createContext,useContext,useLayoutEffect,useRef,useState} from "react";
import {gatewayGet,gatewayPost} from "../lib/gateway.mjs";
import {PickerCommands} from "./hub-proposal.jsx";
import {activeWorkspaceId} from "./tutor-workspace-scope";

// The menu and all Classroom chips share one in-memory catalog. Never add
// owner-specific package titles to the native remembered-skills cache.
export const ClassroomGuidance=createContext([]);
export const useClassroomGuidance=()=>useContext(ClassroomGuidance);

export function usePackageCatalog(engine) {
  const [guidance,setGuidance]=useState([]);
  const workspace=activeWorkspaceId();
  useLayoutEffect(()=>{
    let generation=0;
    setGuidance([]);
    if(!engine || workspace!=="")return;
    async function read(){
      const ticket=++generation;
      try {
        const rows=await gatewayGet("/skill-library/guidance/"+engine+"/actions");
        if(ticket===generation && Array.isArray(rows))setGuidance(rows.map(row=>({
          ...row,name:engine==="tutor"?row.title:row.id,source:engine==="tutor"?"account":"user",
          description:"Camus · "+(row.description || "Reviewed instructions"),camusPackage:true,hasConstraints:false
        })));
      } catch {if(ticket===generation)setGuidance([]);}
    }
    void read();
    const events=["camus:skills-changed","camus:skills-refresh","focus","online"];
    events.forEach(key=>window.addEventListener(key,read));
    return ()=>{generation++;events.forEach(key=>window.removeEventListener(key,read));};
  },[engine,workspace]);
  return guidance;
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
    for(const id of selected)if(/^cs-[a-z0-9-]{1,28}-[0-9a-f]{20}$/.test(id) && missing(id)){
      merged.push({id,name:"Unavailable · "+id.slice(3,-21),description:"Deselect and review in Skills",source:"account"});
    }
    return merged;
  };
  function commands(visible,filter,selected=[],close){
    const choices=visible.filter(row=>row.camusPackage && row.launcher?.commands?.length && !selected.includes(row.id));
    if(!choices.length)return null;
    return <PickerCommands key={filter} engine={engine} filter={filter} choices={choices} onAdd={(row,decision,text)=>{
      if(engine==="tutor"){latest.current(row,decision);close?.();}
      else latest.current({...row,camusVersion:decision.versionRef,camusTopic:text});
    }}/>;
  }
  return {choose,extend,commands,notice:notice ? <div role="status" style={{fontSize:13,padding:"6px 12px",overflowWrap:"anywhere"}}>{notice}</div> : null};
}
