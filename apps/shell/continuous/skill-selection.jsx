"use client";
import {useLayoutEffect,useRef,useState} from "react";
import {gatewayPost} from "../lib/gateway.mjs";
import {activeWorkspaceId} from "./tutor-workspace-scope";

// Shared by the native Chat multi-select and Classroom slash menu. Keep the
// native callbacks and drafts. Removing a selection never requires a request.
export function useSkillSelection(engine, context, onPick) {
  const request=useRef(null);
  const latest=useRef(onPick);
  const [notice,show]=useState(null);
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
        engine, workspace, id:option.id, layer:option.source, confirm
      },false,controller.signal);
      if(!current())return;
      if(result.id!==option.id)throw Error();
      if(result.confirm){
        const independent=result.review==="independent";
        show(<>{option.name}{independent ? " is a separate copy. " : " changed. "}<button type="button" style={{textDecoration:"underline"}}
          onClick={()=>choose(option,result.confirm)}>{independent ? "Use this copy" : "Use this edit"} · {result.versionRef.slice(7,19)}</button></>);
        return;
      }
      show(null);
      if(engine==="tutor")latest.current(option,result);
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
  return {choose,notice:notice ? <div role="status" style={{fontSize:13,padding:"6px 12px",overflowWrap:"anywhere"}}>{notice}</div> : null};
}
