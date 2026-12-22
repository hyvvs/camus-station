"use client";
import {useEffect,useRef,useState} from "react";
import {gatewayPost} from "../lib/gateway.mjs";
import css from "./skill-import.module.css";

const post=(action,body,signal)=>gatewayPost("/skill-library/local-trials/"+action,body,false,signal);
const kinds={tutor:"Chat trial",classroom:"Classroom trial",replies:"Saved reply",trial:"Trial answer",
  partner:"Partner answer",card:"Review card"};
function release(token){
  if(token)void post("cancel",{token}).catch(()=>{});
}

export default function LocalSkillTrial({entry,selection,enabled}){
  const [text,write]=useState(""),[selected,choose]=useState("");
  const [rows,list]=useState([]),[cursor,more]=useState(null);
  const [review,show]=useState(null),[output,display]=useState(null);
  const [stage,set]=useState("edit"),[error,warn]=useState("");
  const active=useRef({}), box=useRef(null);
  function close(){
    const old=active.current;
    active.current={};
    old.controller?.abort();
    release(old.token);
  }
  function reset(){
    close();show(null);display(null);warn("");set("edit");
  }
  useEffect(()=>{
    const panel=box.current.closest("details");
    const onToggle=()=>{if(!panel.open)reset();};
    panel.addEventListener("toggle",onToggle);
    window.addEventListener("pagehide",close);
    return ()=>{close();panel.removeEventListener("toggle",onToggle);window.removeEventListener("pagehide",close);};
  },[]);
  const working=["listing","reviewing","running","saving"].includes(stage);
  function begin(next){
    const value={controller:new AbortController(),token:review?.token};
    active.current=value;
    set(next);warn("");
    return value;
  }
  function fail(job,e){
    if(active.current!==job)return;
    const saving=stage==="result";
    close();show(null);set(saving?"unsaved":"edit");
    warn(saving?"Couldn’t confirm saving. Check your saved replies before trying again.":
      e.status?e.message:"Trial interrupted. Review the input before trying again.");
  }
  async function load(){
    const job=begin("listing");
    try{
      const data=await gatewayPost("/skill-library/saved/list",cursor?{before:cursor}:{},false,job.controller.signal);
      if(job!==active.current)return;
      list(old=>[...old,...data.filter(r=>Object.hasOwn(kinds,r.kind))]);
      more(data.length===20?data.at(-1).id:"");set("edit");
    }catch(e){fail(job,e);}
  }
  async function prepare(){
    const job=begin("reviewing");
    const saved=rows.find(row=>row.id===selected);
    try{
      const proposal=await post("review",{selection,text,saved:saved?{id:saved.id,revision:saved.revision}:null},
        job.controller.signal);
      if(active.current!==job){release(proposal.token);return;}
      job.token=proposal.token;show(proposal);set("ready");
    }catch(e){fail(job,e);}
  }
  async function confirm(action){
    const job=begin(action==="run"?"running":"saving");
    try{
      const result=await post(action,{token:review.token,confirmed:true},job.controller.signal);
      if(job!==active.current)return;
      if(action==="run"){display(result.text);set("result");}
      else{
        active.current={};set("saved");show(null);
        window.dispatchEvent(new Event("camus:saved-skill-copy"));
      }
    }catch(e){fail(job,e);}
  }
  const input=["edit","listing","reviewing"].includes(stage);
  return <section ref={box} aria-label="Local skill trial" className={css.trial}>
    <strong>Local trial · <bdi>{entry}</bdi></strong>
    {!enabled ? <p>Enable this version in General, then review the installed files again.</p>:<>
      {input && <>
        <p>Runs once, offline. The script can read and repeat any text you choose. Leave out sensitive information.</p>
        <label>Text for this run
          <textarea disabled={working} value={text} dir="auto" rows={3} maxLength={131072}
            onChange={event=>write(event.target.value)}/>
        </label>
        {rows.length>0 && <label>Saved text
          <select disabled={working} value={selected} onChange={event=>choose(event.target.value)}>
            <option value="">None</option>
            {rows.map((row,i)=><option key={row.id} value={row.id}>
              {i+1} · {kinds[row.kind]} · {new Date(row.savedAt).toLocaleString()}
            </option>)}
          </select>
        </label>}
        {cursor!=="" && <button type="button" disabled={working} onClick={load}>
          {cursor?"Earlier results":"Choose a saved result"}</button>}
        {cursor==="" && !rows.length && <p>No saved text results.</p>}
        <button type="button" disabled={working || (!text.trim() && !selected)} onClick={prepare}>Review input</button>
      </>}
      {review && !output && <>
        <p>Only this text goes to <bdi>{review.entry}</bdi>. No network, accounts or workspace files. The trial stops after 10 seconds.</p>
        <code>Version · {review.version}</code>
        {review.text && <pre dir="auto">{review.text}</pre>}
        {review.saved!==null && <><strong>Selected result</strong><pre dir="auto">{review.saved}</pre></>}
        {stage==="ready" && <button type="button" onClick={()=>confirm("run")}>Run once</button>}
        {stage==="running" && <p role="status">Running in isolation…</p>}
        <button type="button" onClick={reset}>{stage==="running"?"Cancel trial":"Edit input"}</button>
      </>}
      {output && <>
        <strong>Result</strong>
        <pre dir="auto" tabIndex={0}>{output}</pre>
        {stage==="result" && <button type="button" onClick={()=>confirm("save")}>Save private reply</button>}
        {stage==="saved" && <p role="status">Saved in Skills.</p>}
        <button type="button" disabled={working} onClick={()=>{reset();write("");choose("");list([]);more(null);}}>New trial</button>
      </>}
      {error && <p role="alert">{error}</p>}
    </>}
  </section>;
}
