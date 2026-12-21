"use client";
import { useEffect, useRef, useState } from "react";
import { Check, Plus, Plug, X, ExternalLink } from "lucide-react";
import { gatewayGet, gatewayPost, chatgptCallbackFailure } from "../lib/gateway.mjs";

import {SkillAccess} from "./skill-access.jsx";
import { CapabilityReadiness } from "./capability-readiness.jsx";

const empty = {name:"",kind:"openai-compatible",endpoint:"",models:"",apiKey:"",capabilities:["chat"]};
const labels={chat:"Chat",reasoning:"Reasoning",vision:"Image understanding",embedding:"Embeddings",search:"Search",speech:"Speech",transcription:"Transcription",image:"Image generation",video:"Video generation"};
const engineLabels={tutor:"Chat",classroom:"Classroom"};
function ModelTargets({id,values,onChange,busy}){
 return <fieldset className="connection-model-targets" disabled={busy}><legend>Use in</legend>{Object.entries(engineLabels).map(([engine,label])=><label key={engine}><input type="checkbox" checked={values.includes(engine)} onChange={event=>onChange(id,engine,event.target.checked)}/>{label}</label>)}</fieldset>;
}

export function Connections({tutorSettings,classroomSettings,settingsLinks}) {
 const [data,setData]=useState(null),[error,setError]=useState(""),[notice,setNotice]=useState(""),[busy,setBusy]=useState(false);
 const [attempt,setAttempt]=useState(null),[draft,setDraft]=useState(null),[editing,setEditing]=useState(null);
 const [catalogs,setCatalogs]=useState({}),[selection,setSelection]=useState({}),[preview,setPreview]=useState(null);
 const [targets,setTargets]=useState({});
 const popup=useRef(null),dialog=useRef(null),restoreFocus=useRef(null);
 async function refresh(){setData(await gatewayGet("/connections"));window.dispatchEvent(new Event("camus:connections-changed"));}
 useEffect(()=>{let stopped=false;const load=()=>{if(document.visibilityState!=="hidden")gatewayGet("/connections").then(value=>{if(!stopped){setData(value);window.dispatchEvent(new Event("camus:connections-changed"));}}).catch(e=>{if(!stopped)setError(e.message);});};load();window.addEventListener("focus",load);document.addEventListener("visibilitychange",load);return()=>{stopped=true;window.removeEventListener("focus",load);document.removeEventListener("visibilitychange",load);};},[]);
 useEffect(()=>{const failure=chatgptCallbackFailure(new URLSearchParams(location.search));if(failure)setError(failure);},[]);
 async function run(fn){setBusy(true);setError("");setNotice("");try{await fn();}catch(e){setError(e.message);}finally{setBusy(false);}}
 useEffect(()=>{if(!attempt)return;let stopped=false;
  const timer=setInterval(async()=>{try{const status=await gatewayGet("/chatgpt/status/"+attempt);if(stopped)return;
   if(status.phase==="connected"){setAttempt(null);setNotice(status.message);await refresh();}
   else if(["failed","expired","cancelled"].includes(status.phase)){setAttempt(null);setError(status.message);}
  }catch{if(!stopped){setAttempt(null);setError("The sign-in connection was interrupted. Try again.");}}},1000);
  return()=>{stopped=true;clearInterval(timer);};
 },[attempt]);
 useEffect(()=>{if(preview && dialog.current){dialog.current.showModal();}},[preview]);
 function closePreview(){dialog.current?.close();setPreview(null);setTimeout(()=>restoreFocus.current?.focus(),0);}
 async function connect(account){
  popup.current=window.open("about:blank","_blank");if(popup.current)popup.current.opener=null;
  await run(async()=>{try{const result=await gatewayPost("/chatgpt/start",account?{account}:{});
   if(new URL(result.authorizeUrl).origin!=="https://auth.openai.com")throw new Error("The sign-in destination was invalid.");
   if(!popup.current){await gatewayPost("/chatgpt/cancel",{attempt:result.attempt});throw new Error("Allow this app to open the sign-in tab, then try again.");}
   setAttempt(result.attempt);popup.current.location.href=result.authorizeUrl;
  }catch(e){popup.current?.close();throw e;}});
 }
 async function cancel(){await run(async()=>{await gatewayPost("/chatgpt/cancel",{attempt});setAttempt(null);popup.current?.close();});}
 function edit(provider){setEditing(provider||null);setDraft(provider?{...provider,models:provider.models.join("\n"),apiKey:""}:{...empty,capabilities:["chat"]});}
 async function save(event){event.preventDefault();await run(async()=>{
  const value={name:draft.name,kind:draft.kind,endpoint:draft.endpoint,models:draft.models.split(/[,\n]/).map(s=>s.trim()).filter(Boolean),capabilities:draft.capabilities,revision:editing?.revision||0,...(editing?{id:editing.id}:{}),...(!editing||draft.apiKey||draft.clearKey?{apiKey:draft.apiKey}:{})};
  const saved=await gatewayPost("/connections/providers",value);setSelection(previous=>({...previous,[saved.id]:saved.models.includes(previous[saved.id])?previous[saved.id]:""}));setDraft(null);setEditing(null);await refresh();setNotice("Connection saved");
 });}
 async function models(account){await run(async()=>{const result=await gatewayGet("/chatgpt/models/"+account.id);setCatalogs(c=>({...c,[account.id]:result.models}));setSelection(s=>({...s,[account.id]:result.models.find(m=>m.id===(s[account.id]||(data.learning?.connection===account.id?data.learning.model:"")))?.id||result.models[0]?.id||""}));});}
 const targetsFor=id=>targets[id]||["tutor","classroom"];
 function chooseTarget(id,engine,checked){setTargets(previous=>({...previous,[id]:Object.keys(engineLabels).filter(value=>value===engine?checked:(previous[id]||["tutor","classroom"]).includes(value))}));}
 async function review(connection,kind="account"){restoreFocus.current=document.activeElement;await run(async()=>setPreview(await gatewayPost("/connections/preview",{[kind]:connection.id,model:selection[connection.id],targets:targetsFor(connection.id)})));}
 async function apply(){await run(async()=>{const result=await gatewayPost("/connections/activate",{review:preview.review});closePreview();setNotice(result.message);await refresh();});}
 return <div className="connections-panel" data-connections-ready={data?"true":"false"}>
  {error && <p className="connection-message chat-error" role="alert">{error}{!data && <> <a href="/sign-in">Sign in</a></>}</p>}
  {notice && <p className="connection-message" role="status"><Check size={16}/>{notice}</p>}
  {!data && !error && <p className="muted" role="status">Loading connections...</p>}
  {data && <>
   {!!data.changes?.length && <section className="connection-section"><h2>Learning defaults</h2><div className="connection-cards">{data.changes.map(change=><article className="connection-card" data-learning-review={change.id} key={change.id}><h3>{change.model}</h3><p className="muted">{change.canRestore===false?"Replaced by a newer learning choice":change.phase==="applied"?"Previously applied to "+change.targets.map(id=>engineLabels[id]).join(" and "):"This change needs attention. Review native controls or restore the previous defaults."}</p><button className="secondary-action" disabled={busy||change.canRestore===false} onClick={()=>run(async()=>{const result=await gatewayPost("/connections/restore",{review:change.id});setNotice(result.message);await refresh();})}>Restore previous defaults</button></article>)}</div></section>}
   <section className="connection-section"><div className="appearance-section-heading"><div><h2>ChatGPT</h2><p className="muted">Use your ChatGPT plan for supported AI requests</p></div>
    <button className="primary-action" disabled={busy||!!attempt} onClick={()=>connect()}>{attempt?"Waiting for sign-in...":"Continue with ChatGPT"}</button></div>
    <p className="connection-disclosure muted">You approve this app in OpenAI's sign-in page. Your ChatGPT conversations stay private. Plan limits apply; images, speech and other capabilities can use separate providers.</p>
    {attempt && <div className="connection-message" role="status">Finish sign-in in the opened tab.<button className="text-button" onClick={cancel} disabled={busy}>Cancel</button></div>}
    <div className="connection-cards">{data.chatgptAccounts.map(account=><article className="connection-card" key={account.id}>
     <div className="connection-card-heading"><Plug size={18}/><h3>{account.label}</h3><span className="connection-status">{account.connected?(account.planUsage?(account.active?"Connected / selected":"Connected"):"Plan access needed"):"Reconnect required"}</span></div>
     {account.connected && account.planUsage && <>
      {!catalogs[account.id]?<button className="secondary-action" disabled={busy} onClick={()=>models(account)}>Choose a model</button>:<div className="connection-model-choice"><label className="form-field">Learning model<select aria-label="Learning model" value={selection[account.id]||""} onChange={e=>setSelection(s=>({...s,[account.id]:e.target.value}))}>{catalogs[account.id].map(model=><option key={model.id} value={model.id}>{model.name}</option>)}</select></label><ModelTargets id={account.id} values={targetsFor(account.id)} onChange={chooseTarget} busy={busy}/><button className="primary-action" disabled={busy||!selection[account.id]||!targetsFor(account.id).length} onClick={()=>review(account)}>Use for learning</button></div>}
     </>}
     <div className="appearance-actions"><button className="text-button" disabled={busy||!!attempt} onClick={()=>connect(account.id)}>Reconnect</button>{account.connected && <button className="text-button" disabled={busy} onClick={()=>run(async()=>{const result=await gatewayPost("/chatgpt/disconnect",{account:account.id});setNotice(result.message);setCatalogs(c=>{const next={...c};delete next[account.id];return next;});await refresh();})}>Disconnect</button>}<a className="text-button" href="https://chatgpt.com/settings/usage" target="_blank" rel="noreferrer noopener">Usage and limits <ExternalLink size={13}/></a></div>
    </article>)}</div>
   </section>
   <section className="connection-section"><div className="appearance-section-heading"><div><h2>Other providers</h2><p className="muted">API keys, OpenRouter and local models</p></div><button className="secondary-action" disabled={busy} onClick={()=>edit()}><Plus size={15}/>Add provider</button></div>
    <div className="connection-cards">{data.providers.map(provider=><article className="connection-card" key={provider.id}><h3>{provider.name}</h3><p className="muted">{provider.models.length} {provider.models.length===1?"model":"models"}{provider.hasKey?" - key saved":""}</p><p className="connection-capabilities">{provider.capabilities.map(id=>labels[id]).join(" / ")}</p>{provider.capabilities.includes("chat") && provider.models.length>0 && <div className="connection-model-choice"><label className="form-field">Learning model<select aria-label="Learning model" value={selection[provider.id]||""} onChange={e=>setSelection(s=>({...s,[provider.id]:e.target.value}))}><option value="" disabled>Choose a model</option>{provider.models.map(model=><option key={model} value={model}>{model}</option>)}</select></label><ModelTargets id={provider.id} values={targetsFor(provider.id)} onChange={chooseTarget} busy={busy}/><button className="primary-action" disabled={busy||!selection[provider.id]||!targetsFor(provider.id).length} onClick={()=>review(provider,"provider")}>Use for learning</button></div>}<div className="appearance-actions"><button className="text-button" onClick={()=>edit(provider)} disabled={busy}>Edit</button><button className="text-button" disabled={busy} onClick={()=>{if(window.confirm("Remove this saved connection?"))run(async()=>{await gatewayPost("/connections/providers/delete",{id:provider.id,revision:provider.revision});await refresh();});}}>Remove</button></div></article>)}</div>
    {!data.providers.length && !draft && <p className="muted">Add a provider for the capabilities you want to use.</p>}
    {draft && <form className="connection-card provider-form" onSubmit={save}><div className="appearance-section-heading"><h3>{editing?"Edit provider":"Add provider"}</h3><button className="icon-button" type="button" aria-label="Cancel provider editing" disabled={busy} onClick={()=>setDraft(null)}><X size={17}/></button></div>
     <fieldset disabled={busy}><label className="form-field">Name<input required maxLength={100} value={draft.name} onChange={e=>setDraft({...draft,name:e.target.value})}/></label>
      <label className="form-field">Provider type<select aria-label="Provider type" value={draft.kind} onChange={e=>setDraft({...draft,kind:e.target.value})}><option value="openai-compatible">OpenAI-compatible API</option><option value="openrouter">OpenRouter</option><option value="ollama">Ollama / local model</option></select></label>
      <label className="form-field">API endpoint<input required type="url" value={draft.endpoint} placeholder={draft.kind==="ollama"?"http://host.docker.internal:11434/v1":"https://api.example.com/v1"} onChange={e=>setDraft({...draft,endpoint:e.target.value})}/></label>
      <label className="form-field">API key{editing?.hasKey && <small className="muted">{editing.endpoint!==draft.endpoint.trim().replace(/\/+$/,"")||editing.kind!==draft.kind?"Enter a key for the new endpoint or remove the saved key.":"Leave blank to keep the saved key"}</small>}<input type="password" autoComplete="new-password" value={draft.apiKey} onChange={e=>setDraft({...draft,apiKey:e.target.value,clearKey:false})}/></label>{editing?.hasKey&&<label className="form-field"><span><input type="checkbox" checked={!!draft.clearKey} onChange={e=>setDraft({...draft,apiKey:"",clearKey:e.target.checked})}/> Remove the saved key on save</span></label>}
      <label className="form-field">Model IDs<textarea rows={3} value={draft.models} placeholder="One model per line" onChange={e=>setDraft({...draft,models:e.target.value})}/></label>
      <fieldset className="connection-capability-options"><legend>Capabilities</legend><p className="muted">Mark what this provider supports. Assign saved models below. Other services use their own settings.</p>{data.capabilities.map(id=><label key={id}><input type="checkbox" checked={draft.capabilities.includes(id)} onChange={e=>setDraft({...draft,capabilities:e.target.checked?[...draft.capabilities,id]:draft.capabilities.filter(value=>value!==id)})}/>{labels[id]}</label>)}</fieldset>
      <div className="appearance-actions"><button className="primary-action" type="submit">Save provider</button><button className="secondary-action" type="button" onClick={()=>setDraft(null)}>Cancel</button></div>
     </fieldset></form>}
   </section>
   <CapabilityReadiness settingsLinks={settingsLinks}/>
   <section className="connection-section connection-native-options"><h2>Advanced model controls</h2><p className="muted">Individual models, task roles and existing provider options remain available.</p><div className="appearance-actions"><a className="secondary-action" href={tutorSettings}>Provider profiles</a><a className="secondary-action" href={classroomSettings}>Classroom model roles</a></div></section>
  </>}
  {settingsLinks?.["skill-permissions"] && <SkillAccess/>}
  {preview && <dialog className="desktop-dialog glass connection-review" ref={dialog} onCancel={e=>{e.preventDefault();if(!busy)closePreview();}}><div className="dialog-heading"><h2>Use this learning model</h2><button className="icon-button" aria-label="Close model review" disabled={busy} onClick={closePreview}><X size={18}/></button></div><p>{preview.summary}</p>{error && <p className="connection-message chat-error" role="alert">{error}</p>}<ul>{preview.changes.map(change=><li key={change}>{change}</li>)}</ul><p className="muted">Existing providers and individual task choices are kept. You can restore the previous defaults.</p><div className="appearance-actions"><button className="primary-action" disabled={busy} onClick={apply}>{busy?"Applying...":"Apply model"}</button><button className="secondary-action" disabled={busy} onClick={closePreview}>Cancel</button></div></dialog>}
 </div>;
}
