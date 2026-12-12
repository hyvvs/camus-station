"use client";
import {useEffect, useRef, useState} from "react";
import {ChevronDown, X} from "lucide-react";
import {gatewayGet, gatewayPost} from "../lib/gateway.mjs";
import {readinessLabels, readinessRows, roleName} from "../lib/capability-readiness.mjs";

const taskLabels = {
 session_title:"Conversation titles", chat_starters:"Chat starters", chat_ask_hint:"Chat suggestions",
 mastery_goal_name:"Study goal titles", mastery_ask_hint:"Study suggestions", reading_ask_hint:"Reading suggestions",
 reading_vocabulary:"Vocabulary", reading_translation:"Translation", reading_guidance:"Reading guidance", reading_quiz:"Reading quizzes",
};

function EditAssignment({edit, stale, onSave, onRefresh, onClose}) {
 const dialog=useRef(null);
 const [selected,select]=useState(edit.row.current||"");
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState("");
 const [conflict,setConflict]=useState(false);
 useEffect(()=>{
  const element=dialog.current;
  element.showModal();
  return ()=>element.close();
 },[]);
 async function save(){
  if(!selected || busy || stale || conflict || selected===edit.row.current)return;
  setBusy(true);setError("");
  try{
   const result=await gatewayPost("/connections/routing",{engine:edit.engine,id:edit.row.id,version:edit.version,choice:selected});
   onSave(edit,result);
  }catch(e){setError(e.message);setConflict(e.status===409||!e.status||e.status>=500);}
  finally{setBusy(false);}
 }
 return <dialog className="desktop-dialog glass connection-review routing-review" ref={dialog} aria-labelledby="assignment-title"
  onCancel={e=>{e.preventDefault();if(!busy)onClose();}}>
  <div className="dialog-heading"><h2 id="assignment-title">{edit.label}</h2><button className="icon-button" disabled={busy} aria-label="Close assignment" onClick={onClose}><X size={18}/></button></div>
  <p className="muted">Current choice · {edit.row.effective||edit.status}</p>
  <label className="form-field">Use for this role
   <select value={selected} onChange={e=>select(e.target.value)} disabled={busy||stale||conflict}>
    {!edit.row.current && <option value="" disabled>Choose an option</option>}
    {edit.row.choices.map(option=><option key={option.id} value={option.id}>{option.label}</option>)}
   </select>
  </label>
  {selected&&selected!==edit.row.current&&<p className="assignment-summary" aria-live="polite">New choice · {edit.row.choices.find(c=>c.id===selected)?.label}</p>}
  <p className="muted">{edit.row.warning || "Other roles keep their own choices. Roles that follow this one use its new setting."}</p>
  {(stale||error)&&<p role="alert" className="connection-message chat-error">{error||"Settings changed. Refresh and review your choice again."}</p>}
  <div className="appearance-actions">
   {stale||conflict?<button className="primary-action" disabled={busy} onClick={onRefresh}>Refresh settings</button>:
    <button className="primary-action" disabled={busy||!selected||selected===edit.row.current} onClick={save}>{busy?"Saving…":"Save assignment"}</button>}
   <button className="secondary-action" onClick={onClose} disabled={busy}>Cancel</button>
  </div>
 </dialog>;
}

export function CapabilityReadiness({settingsLinks}){
 const [report,setReport]=useState(null),[error,setError]=useState(""),[loading,setLoading]=useState(false);
 const [edit,setEdit]=useState(null),[notice,setNotice]=useState(null),[undoing,setUndoing]=useState(false);
 const request=useRef(0), trigger=useRef(null);
 async function load(){
  const id=++request.current;
  setLoading(true);
  try{
   const value=await gatewayGet("/connections/readiness");
   if(request.current===id){setReport(value);setError("");}
  } catch {
   if(request.current===id){setReport(null);setError("Capability settings could not be checked. Try again.");}
  } finally {if(request.current===id)setLoading(false);}
 }
 useEffect(()=>{
  load();window.addEventListener("camus:connections-changed",load);
  return ()=>{request.current++;window.removeEventListener("camus:connections-changed",load);};
 },[]);
 const engines=Object.fromEntries((report?.engines||[]).map(e=>[e.engine,e]));
 const tasks=engines.tutor?.routing?.rows.filter(r=>r.id.startsWith("task."))||[];
 function close(){setEdit(null);requestAnimationFrame(()=>trigger.current?.focus({preventScroll:true}));}
 function saved({engine,row,label},result){
  close();setNotice({...result,engine,id:row.id,label});load();
 }
 async function undo(){
  if(!notice?.undo||undoing)return;
  setUndoing(true);
  try{
   const {engine,id,version,undo}=notice;
   const result=await gatewayPost("/connections/routing",{engine,id,version,undo});
   setNotice({...result,label:notice.label});await load();
  } catch(e){setNotice(null);setError(e.message);}
  finally{setUndoing(false);}
 }
 function assignment(engine,row,label,status){
  if(!row)return null;
  const writable=row.choices.some(c=>c.id!==row.current);
  if(!writable)return row.effective?<small className="muted">{row.effective}</small>:null;
  return <button type="button" className="assignment-choice" aria-label={"Change "+label} aria-haspopup="dialog" disabled={loading||undoing}
   data-assignment={engine+"."+row.id} onClick={e=>{
    trigger.current=e.currentTarget;setEdit({engine,label,row,status,version:engines[engine].routing.version});
   }}><span>{row.effective||"Choose"}</span><ChevronDown size={13} aria-hidden="true"/></button>;
 }
 function cell(engine,value,label){
  if(!value)return <span className="muted" aria-label={label+": no separate setting"}>—</span>;
  const text=readinessLabels[value.status]||"Unavailable",href=settingsLinks[value.setting];
  const detail=value.configOnly?"Deployment setting":value.locked?"Fixed by your administrator":value.inheritedFrom?"Follows "+roleName(value.inheritedFrom):value.source==="learning_default"?"Uses your learning model":value.source==="saved_connection"?"Uses a saved connection":"";
  const row=engines[engine]?.routing?.rows.find(r=>r.id===value.id);
  return <span className="capability-status" data-capability-status={value.status}>
   {href?<a href={href} aria-label={label+": "+text+". Open settings"}>{text}</a>:text}
   {assignment(engine,row,label,text)}
   {detail&&(!row?.effective||value.locked||value.inheritedFrom||value.configOnly)&&<small className="muted">{detail}</small>}
   {value.taskOverrides>0&&<small className="muted">{value.taskOverrides} task {value.taskOverrides===1?"override":"overrides"}</small>}
  </span>;
 }
 const classroom=engines.classroom;
 return <section className="connection-section capability-readiness" aria-labelledby="capability-readiness-heading" data-readiness-ready={report?"true":"false"}>
  <div className="appearance-section-heading"><div><h2 id="capability-readiness-heading">Learning capabilities</h2><p className="muted">Choose an existing model or open a status link for advanced settings.</p></div><button className="text-button" disabled={loading||undoing} onClick={load}>{loading?"Checking…":"Refresh"}</button></div>
  {error&&<p className="connection-message chat-error" role="alert">{error}</p>}
  {notice&&<div className="connection-message assignment-notice" role="status">{notice.label} · {notice.message}
   {notice.undo&&engines[notice.engine]?.routing?.version===notice.version&&<button disabled={loading||undoing} className="text-button" onClick={undo}>Undo</button>}
  </div>}
  {!report&&!error&&<p className="muted" role="status">Checking capability settings…</p>}
  {report&&<><div className="capability-table" role="table" aria-label="Learning capability settings">
   <div className="capability-row capability-head" role="row"><span role="columnheader">Capability</span><span role="columnheader">Chat &amp; study</span><span role="columnheader">Classroom</span></div>
   {readinessRows(report).map(row=><div className="capability-row" role="row" key={row.label}><span role="rowheader">{row.label}</span><span role="cell">{cell("tutor",row.tutor,row.label+", Chat and study")}</span><span role="cell">{cell("classroom",row.classroom,row.label+", Classroom")}</span></div>)}
  </div><p className="muted capability-note">Configured means the setting is saved. Availability is checked when you use a service. Browser speech depends on your browser.</p>
  {!!tasks.length&&<details className="capability-role-details"><summary>Individual study tasks</summary><div className="capability-role-list">{tasks.map(row=>{
   const kind=row.id.slice(5),name=taskLabels[kind]||kind.replaceAll("_"," ");
   return <div key={row.id} className="capability-task-row"><span>{name}{row.choices.find(c=>c.id===row.current)?.label==="Follow background tasks"&&<small className="muted">Follows background tasks</small>}</span>
    {assignment("tutor",row,name,"Background tasks")}</div>;
  })}</div></details>}
  {classroom?.status==="available"&&<details className="capability-role-details"><summary>Individual lesson and tool roles</summary><div className="capability-role-list">{classroom.rows.map(row=><div className="capability-role-row" key={row.id}><span>{roleName(row.id)}</span>{cell("classroom",row,roleName(row.id))}</div>)}</div></details>}</>}
  {edit&&<EditAssignment edit={edit} stale={engines[edit.engine]?.routing?.version!==edit.version} onClose={close} onSave={saved} onRefresh={()=>{close();load();}}/>}
 </section>;
}
