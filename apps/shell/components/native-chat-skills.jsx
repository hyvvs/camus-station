"use client";
import {Shapes,Pause,Play,X} from "lucide-react";
import {useEffect,useState,useRef,useLayoutEffect} from "react";
import offerStyle from "../continuous/hub-proposal.module.css";
import {SkillAccess} from "./skill-access.jsx";
import {gatewayGet,gatewayPost} from "../lib/gateway.mjs";

export function NativeChatSkills({sessionId,shell,onNavigate,compact=false,routeKey,setSkillSlot}){
 const menuRef=useRef(null);
 const pickerRef=useRef(null),badgeRef=useRef(null),offerRef=useRef(null);
 const [expanded,setExpanded]=useState(false);
 useLayoutEffect(()=>{
  if(!compact||!setSkillSlot)return;
  const slot={route:routeKey,body:pickerRef.current,badge:badgeRef.current,offer:offerRef.current,open:expanded,
   close:()=>{if(menuRef.current)menuRef.current.open=false;}};
  setSkillSlot(slot);
  return ()=>setSkillSlot(current=>current===slot?null:current);
 },[compact,setSkillSlot,expanded,routeKey]);
 function navigateOptions(event){
  const key=event.key;
  if(!['ArrowDown','ArrowUp','Home','End'].includes(key))return;
  if(event.target.matches('input,textarea')&&['Home','End'].includes(key))return;
  const options=Array.from(event.currentTarget.querySelectorAll('[role="option"]:not([disabled])'));
  if(!options.length)return;
  event.preventDefault();event.stopPropagation();
  const i=options.indexOf(document.activeElement);
  const next=key==='Home'?0:key==='End'?options.length-1:key==='ArrowDown'?(i+1)%options.length:i<=0?options.length-1:i-1;
  options[next].focus();
 }
 const [attempt,setAttempt]=useState(0);
 const [chat,setChat]=useState(null),[chats,setChats]=useState([]),[busy,setBusy]=useState(false),[error,setError]=useState(""),[loading,setLoading]=useState(true);
 useEffect(()=>{let live=true;setLoading(true);setError("");Promise.all([gatewayGet("/skill-chats"),sessionId?gatewayGet("/skill-chats/native/"+encodeURIComponent(sessionId)):Promise.resolve({chat:null})]).then(([list,state])=>{if(live){setChats(list.chats);setChat(state.chat);setLoading(false);}}).catch(()=>{if(live){setError("Skill controls could not load.");setLoading(false);}});return()=>{live=false;};},[sessionId,attempt]);
 useEffect(()=>{
  const refresh=()=>{if(!document.hidden && sessionId)setAttempt(n=>n+1);};
  document.addEventListener("visibilitychange",refresh);
  window.addEventListener("camus:skills-refresh",refresh);
  return ()=>{
    document.removeEventListener("visibilitychange",refresh);
    window.removeEventListener("camus:skills-refresh",refresh);
  };
 },[sessionId]);
 useEffect(()=>{
  if(!compact)return;
  const close=event=>{const menu=menuRef.current;if(!menu?.open)return;
   if(event.type==='keydown'){if(event.key!=='Escape')return;event.preventDefault();event.stopPropagation();menu.open=false;menu.querySelector('summary')?.focus();}
   else if(!menu.contains(event.target))menu.open=false;
  };
  document.addEventListener('keydown',close,true);document.addEventListener('pointerdown',close,true);document.addEventListener('focusin',close);
  return()=>{document.removeEventListener('keydown',close,true);document.removeEventListener('pointerdown',close,true);document.removeEventListener('focusin',close);};
 },[compact]);
 async function change(action){
  setBusy(true);setError("");
  try{
   if(!chat){const value=await gatewayPost("/skill-chats/open-native",{start:true,nativeSessionId:sessionId});if(sessionId)setChat((await gatewayGet("/skill-chats/native/"+encodeURIComponent(sessionId))).chat);if(onNavigate)onNavigate(value.href);else location.assign(value.href);return;}
   const value=await gatewayPost("/skill-chats/"+chat.chatId+"/binding",{revision:chat.revision,action});setChat(action==="pause" && chat.blocked ? {...value,blocked:true} : value);
  }catch(e){setError(e.message);try{if(sessionId)setChat((await gatewayGet("/skill-chats/native/"+encodeURIComponent(sessionId))).chat);}catch{}}
  finally{setBusy(false);}
 }
 const binding=chat?.bindings?.find(b=>b.skillId==="socratic-tutor");
 const status=chat?.blocked?"Blocked":binding?.status==="active"?"Active":"Paused";
 function saved(review){
  setError("");
  setChat(current=>current?.chatId===chat.chatId ? {...current,blocked:review.packages.some(r=>r.status==="denied")} : current);
 }
 if(compact)return <div className="camus-chat-skills-compact" data-camus-chat-skills aria-label="Conversation skills">
  <div ref={offerRef} className={"camus-skill-popover "+offerStyle.slot} hidden={expanded}/>
  <details className="camus-skill-menu" ref={menuRef} onToggle={event=>{if(event.target===event.currentTarget)setExpanded(event.currentTarget.open);}}>
   <summary aria-label="Conversation skills"><Shapes size={15} strokeWidth={1.8}/><span>{binding?'Socratic tutor':'Skills'}</span>{binding&&<small>{status}</small>}<span className="camus-skill-count" ref={badgeRef}/></summary>
   <div className="camus-skill-popover">
    <strong>{binding?'Socratic tutor · '+status:'Conversation skills'}</strong>
    {!binding&&(sessionId?<button disabled={busy||loading} onClick={()=>change('attach')}>Keep Socratic tutor active</button>:<a href={shell+'/skill-chat?start=socratic'}>Start Socratic chat</a>)}
    <a href={shell+'/skills'}>Skills library</a>
    {binding && expanded && <SkillAccess key={chat.chatId} inline chatId={chat.chatId} revision={chat.revision} onSaved={saved}/>}
    {!binding && error && <a href={shell+'/skills#skill-permissions'}>Review skill permissions</a>}
    <details><summary>Saved skill chats{chats.length?' ('+chats.length+')':''}</summary><div className="camus-skill-saved">
     {chats.length?chats.map((row,i)=><a key={row.chatId} href={shell+'/skill-chat?id='+encodeURIComponent(row.chatId)}>Socratic tutor {i+1}<small>{row.nativeSessionId?'Open conversation':'Ready to begin'}</small></a>):<p>No saved skill chats</p>}
    </div></details>
    <div className="camus-native-picker" ref={pickerRef} onKeyDown={navigateOptions}/>
   </div>
  </details>
  {binding&&<><button className="camus-skill-icon" aria-label={binding.status==='active'?'Pause skill':'Resume skill'} title={binding.status==='active'?'Pause skill':'Resume skill'} disabled={busy||loading} onClick={()=>change(binding.status==='active'?'pause':'resume')}>{binding.status==='active'?<Pause size={15}/>:<Play size={15}/>}</button><button className="camus-skill-icon" aria-label="End skill" title="End skill" disabled={busy||loading} onClick={()=>change('end')}><X size={15}/></button></>}
  {error&&<p className="camus-skill-inline-error" role="alert">{error} <a href={shell+"/skills#skill-permissions"}>Review access</a> <button type="button" disabled={loading} onClick={()=>setAttempt(n=>n+1)}>Retry skill controls</button></p>}
 </div>;
 return <div className="native-chat-skills" aria-label="Conversation skills" data-camus-chat-skills>
  <div className="native-skill-state">{binding?<><strong>Socratic tutor</strong><span>{status==="Active"?"Kept active":status}</span></>:<span>Conversation skills</span>}</div>
  <div className="native-skill-actions">
   {binding?<><button disabled={busy||loading} onClick={()=>change(binding.status==="active"?"pause":"resume")}>{binding.status==="active"?"Pause skill":"Resume skill"}</button><button disabled={busy||loading} onClick={()=>change("end")}>End skill</button></>:sessionId?<button disabled={busy||loading} onClick={()=>change("attach")}>Keep Socratic tutor active</button>:<a href={shell+"/skill-chat?start=socratic"}>Start Socratic chat</a>}
   <details><summary>Skill conversations{chats.length?" ("+chats.length+")":""}</summary><div className="native-skill-history">
    {chats.length?chats.map((row,i)=><a key={row.chatId} href={shell+"/skill-chat?id="+encodeURIComponent(row.chatId)}>Socratic tutor {i+1}<small>{row.nativeSessionId?"Open conversation":"Ready to begin"}</small></a>):<p>No skill conversations yet</p>}
   </div></details>
  </div>
  {binding && <SkillAccess key={chat.chatId} inline chatId={chat.chatId} revision={chat.revision} onSaved={saved}/>}
  {error&&<p className="native-skill-error" role="alert">{error}</p>}
 </div>;
}
