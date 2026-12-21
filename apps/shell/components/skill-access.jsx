"use client";

import {useEffect, useRef, useState} from "react";
import {ShieldCheck} from "lucide-react";
import {gatewayPost} from "../lib/gateway.mjs";
import css from "./skill-access.module.css";

const labels = {
  network:"Access the network", exec:"Run commands in isolation",
  "workspace-read":"Read approved workspace files", "workspace-write":"Save workspace files",
  mcp:"Use connected tools"
};
const confirmation = {
  "trust-all":"Trust all reviewed skills in General, including future versions and scheduled runs? Explicit blocks still apply.",
  "always-allow":"Allow this version across General, including scheduled runs?",
  revoke:"Block this version in every chat and scheduled run in General? Saved work stays in place.",
  reset:"Remove the workspace decision? Starter and trust settings will apply again."
};

function status(row) {
  if (!row.enabled) return "Disabled";
  if (row.workspace===false) return "Blocked in General";
  if (row.chatChoice===false) return "Blocked here";
  if (row.status==="ask") return "Needs approval";
  if (row.workspace===true) return "Allowed in General";
  if (row.chatChoice===true) return "Allowed here";
  if (row.starter) return "Approved starter";
  return row.capabilities.length ? "Trusted" : "Instructions only";
}

export function SkillAccess({chatId=null, inline=false, expanded=false, onSaved, revision=""}) {
  const panel=useRef(null);
  const [open,setOpen]=useState(expanded),[attempt,reload]=useState(0);
  const [review,show]=useState(null),[pending,confirm]=useState(null);
  const [busy,working]=useState(false),[error,warn]=useState(""),[note,announce]=useState("");
  const generation=useRef(0);

  useEffect(()=>{
    if(inline) return;
    function anchor(){
      if(location.hash!=="#skill-permissions")return;
      setOpen(true);
      requestAnimationFrame(()=>panel.current?.scrollIntoView({block:"start"}));
    }
    anchor();
    window.addEventListener("hashchange",anchor);
    return ()=>window.removeEventListener("hashchange",anchor);
  },[inline]);

  useEffect(()=>{
    if(!open)return;
    const controller=new AbortController();
    async function read(event){
      if(document.hidden || event?.detail===panel.current)return;
      const ticket=++generation.current;
      confirm(null);warn("");show(null);
      try {
        const value=await gatewayPost("/skill-library/permissions/review",{chatId},false,controller.signal);
        if(ticket===generation.current)show(value);
      } catch {
        if(ticket===generation.current)warn("Couldn’t load skill permissions.");
      }
    }
    void read();
    const events=["camus:skills-refresh","camus:permissions-changed","pageshow","online"];
    events.forEach(event=>window.addEventListener(event,read));
    document.addEventListener("visibilitychange",read);
    return ()=>{
      generation.current++;controller.abort();
      events.forEach(event=>window.removeEventListener(event,read));
      document.removeEventListener("visibilitychange",read);
    };
  },[open,attempt,chatId,revision]);

  async function save(decision,skillId=null) {
    if(!review||busy)return;
    if(confirmation[decision] && (pending?.decision!==decision || pending?.skillId!==skillId)){
      confirm({decision,skillId});announce("");return;
    }
    const ticket=++generation.current;
    confirm(null);warn("");announce("");working(true);
    try {
      const updated=await gatewayPost("/skill-library/permissions/decide",{
        chatId,skillId,decision,review:review.review
      });
      if(ticket===generation.current){
        show(updated);announce("Permission saved.");onSaved?.(updated);
      }
      window.dispatchEvent(new Event("camus:skills-changed"));
      window.dispatchEvent(new CustomEvent("camus:permissions-changed",{detail:panel.current}));
    } catch (e) {
      if(ticket===generation.current){
        show(null);
        warn(e.status===409?"Access or the installed version changed. Review it again.":"Couldn’t confirm the change. Check the saved permissions.");
      }
    } finally {working(false);}
  }
  const action=(id,label,skillId=null)=><button type="button" disabled={busy}
    onClick={()=>save(id,skillId)}>{label}</button>;
  const ask=skillId=>pending && pending.skillId===skillId && <div className={css.confirm}>
    <p>{confirmation[pending.decision]}</p>
    <div className={css.actions}>
      <button type="button" onClick={()=>confirm(null)}>Cancel</button>
      {action(pending.decision,"Confirm",skillId)}
    </div>
  </div>;
  return <details ref={panel} id={inline?undefined:"skill-permissions"}
    className={css.access+" "+(inline?css.inline:"")} open={open}
    onToggle={event=>{
      if(event.target!==panel.current)return;
      setOpen(event.currentTarget.open);confirm(null);
      if(!event.currentTarget.open){show(null);announce("");}
    }}>
    <summary><ShieldCheck size={16}/>Skill permissions</summary>
    {open && <div className={css.content}>
      {error && <div role="alert">{error} <button type="button" onClick={()=>reload(v=>v+1)}>Refresh permissions</button></div>}
      {!error && !review && <p role="status">Checking access…</p>}
      {review && <>
        {!inline && <div className={css.setting}>
          <div><strong>{review.trustAll?"Trust all skills":"Ask once per skill"}</strong>
            <p>General workspace · Reviewed packages only. Personal instructions can’t grant tools or file access.</p></div>
          {review.trustAll?action("ask","Ask once per skill"):action("trust-all","Trust all skills")}
          {ask(null)}
        </div>}
        {review.packages.map(row=><div key={row.skillId} className={css.entry}>
          <div className={css.title}><strong dir="auto">{row.name}</strong><span>{status(row)}</span></div>
          <details className={css.version}>
            <summary>{chatId?"This chat":"General"} · Version {row.versionRef.split(":").at(-1).slice(0,12)}</summary>
            <code>{row.versionRef}</code>
          </details>
          <p>{chatId ? "Chat assistant · Allow applies only to this conversation." : "Chat assistant and scheduled reminders in General."}</p>
          <p>{row.capabilities.length ? row.capabilities.map(key=>labels[key]).join(" · ") :
            "Instructions only. No extra tool permissions."}</p>
          {row.enabled && <p>{row.scheduled==="denied" ? "Scheduled runs are blocked." : row.scheduled==="approved" ?
            "Scheduled runs are allowed." : "Scheduled runs need workspace approval."}</p>}
          <div className={css.actions}>
            {chatId && row.enabled && row.workspace!==false && row.status!=="approved" &&
              action("allow","Allow",row.skillId)}
            {row.enabled && row.workspace!==true && (!chatId || row.workspace!==false) && row.capabilities.length>0 &&
              action("always-allow","Always allow",row.skillId)}
            {chatId && row.enabled && row.workspace!==false && row.chatChoice!==false &&
              action("not-now",row.status==="ask"?"Not now":"Block in this chat",row.skillId)}
            {!chatId && row.workspace!==null &&
              action("reset",row.workspace===false?"Restore default access":"Use default access",row.skillId)}
            {!chatId && row.workspace!==false && action("revoke","Revoke access",row.skillId)}
            {chatId && row.workspace===false && <a href="/skills#skill-permissions">Review workspace access</a>}
          </div>
          {ask(row.skillId)}
        </div>)}
        {!review.packages.length && <p>{inline?"No matching reviewed version. Check Skills before launching.":
          "No packages with reviewed permissions in General yet."}</p>}
      </>}
      <span role="status">{note}</span>
    </div>}
  </details>;
}
