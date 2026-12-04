"use client";
import { useEffect, useRef, useState } from "react";
import { gatewayGet } from "../lib/gateway.mjs";
import { readinessLabels, readinessRows, roleName } from "../lib/capability-readiness.mjs";

export function CapabilityReadiness({settingsLinks}){
 const [report,setReport]=useState(null),[error,setError]=useState(""),[loading,setLoading]=useState(false);
 const alive=useRef(true),pending=useRef(false);
 async function load(){
  if(pending.current)return;pending.current=true;setLoading(true);
  try{const value=await gatewayGet("/connections/readiness");if(alive.current){setReport(value);setError("");}}
  catch{if(alive.current){setReport(null);setError("Capability settings could not be checked. Try again.");}}
  finally{pending.current=false;if(alive.current)setLoading(false);}
 }
 useEffect(()=>{alive.current=true;load();window.addEventListener("camus:connections-changed",load);return()=>{alive.current=false;window.removeEventListener("camus:connections-changed",load);};},[]);
 function cell(value,label){
  if(!value)return <span className="muted" aria-label={`${label}: no separate setting`}>—</span>;
  const text=readinessLabels[value.status] || "Unavailable",href=settingsLinks[value.setting];
  const detail=value.configOnly?"Deployment setting":value.locked?"Fixed by your administrator":value.inheritedFrom?`Follows ${roleName(value.inheritedFrom)}`:value.source==="learning_default"?"Uses your learning model":value.source==="saved_connection"?"Uses a saved connection":"";
  return <span className="capability-status" data-capability-status={value.status}>{href?<a href={href} aria-label={`${label}: ${text}. Open settings`}>{text}</a>:text}{detail && <small className="muted">{detail}</small>}{value.taskOverrides>0 && <small className="muted">{value.taskOverrides} task {value.taskOverrides===1?"override":"overrides"}</small>}</span>;
 }
 const classroom=report?.engines?.find(e=>e.engine==="classroom");
 return <section className="connection-section capability-readiness" aria-labelledby="capability-readiness-heading" data-readiness-ready={report?"true":"false"}>
  <div className="appearance-section-heading"><div><h2 id="capability-readiness-heading">Learning capabilities</h2><p className="muted">Current choices across your learning tools. Optional services can stay off.</p></div><button className="text-button" disabled={loading} onClick={load}>{loading?"Checking…":"Refresh"}</button></div>
  {error && <p className="connection-message chat-error" role="alert">{error}</p>}
  {!report && !error && <p className="muted" role="status">Checking capability settings…</p>}
  {report && <><div className="capability-table" role="table" aria-label="Learning capability settings">
   <div className="capability-row capability-head" role="row"><span role="columnheader">Capability</span><span role="columnheader">Chat &amp; study</span><span role="columnheader">Classroom</span></div>
   {readinessRows(report).map(row=><div className="capability-row" role="row" key={row.label}><span role="rowheader">{row.label}</span><span role="cell">{cell(row.tutor,row.label+", Chat and study")}</span><span role="cell">{cell(row.classroom,row.label+", Classroom")}</span></div>)}
  </div><p className="muted capability-note">Configured means the saved settings are in place. Availability is checked when you use a service. Browser speech depends on your browser.</p>
  {classroom?.status==="available" && <details className="capability-role-details"><summary>Individual lesson and tool roles</summary><div className="capability-role-list">{classroom.rows.map(row=><div className="capability-role-row" key={row.id}><span>{roleName(row.id)}</span>{cell(row,roleName(row.id))}</div>)}</div></details>}</>}
 </section>;
}
