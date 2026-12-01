"use client";
import {useEffect,useState} from "react";
import {gatewayGet,gatewayPost} from "../lib/gateway.mjs";

export function NativeChatSkills({sessionId,shell,onNavigate}){
 const [chat,setChat]=useState(null),[chats,setChats]=useState([]),[busy,setBusy]=useState(false),[error,setError]=useState(""),[loading,setLoading]=useState(true);
 useEffect(()=>{let live=true;Promise.all([gatewayGet("/skill-chats"),sessionId?gatewayGet("/skill-chats/native/"+encodeURIComponent(sessionId)):Promise.resolve({chat:null})]).then(([list,state])=>{if(live){setChats(list.chats);setChat(state.chat);setLoading(false);}}).catch(()=>{if(live){setError("Skill controls could not load. Reload this page to retry.");setLoading(false);}});return()=>{live=false;};},[sessionId]);
 async function change(action){
  setBusy(true);setError("");
  try{
   if(!chat){const value=await gatewayPost("/skill-chats/open-native",{start:true,nativeSessionId:sessionId});if(onNavigate)onNavigate(value.href);else location.assign(value.href);return;}
   const value=await gatewayPost("/skill-chats/"+chat.chatId+"/binding",{revision:chat.revision,action});setChat(value);
  }catch(e){setError(e.message);try{if(sessionId)setChat((await gatewayGet("/skill-chats/native/"+encodeURIComponent(sessionId))).chat);}catch{}}
  finally{setBusy(false);}
 }
 const binding=chat?.bindings?.find(b=>b.skillId==="socratic-tutor");
 return <div className="native-chat-skills" aria-label="Conversation skills" data-camus-chat-skills>
  <div className="native-skill-state">{binding?<><strong>Socratic tutor</strong><span>{binding.status==="active"?"Kept active":"Paused"}</span></>:<span>Conversation skills</span>}</div>
  <div className="native-skill-actions">
   {binding?<><button disabled={busy||loading} onClick={()=>change(binding.status==="active"?"pause":"resume")}>{binding.status==="active"?"Pause skill":"Resume skill"}</button><button disabled={busy||loading} onClick={()=>change("end")}>End skill</button></>:sessionId?<button disabled={busy||loading} onClick={()=>change("attach")}>Keep Socratic tutor active</button>:<a href={shell+"/skill-chat?start=socratic"}>Start Socratic chat</a>}
   <details><summary>Skill conversations{chats.length?" ("+chats.length+")":""}</summary><div className="native-skill-history">
    {chats.length?chats.map((row,i)=><a key={row.chatId} href={shell+"/skill-chat?id="+encodeURIComponent(row.chatId)}>Socratic tutor {i+1}<small>{row.nativeSessionId?"Open conversation":"Ready to begin"}</small></a>):<p>No skill conversations yet</p>}
   </div></details>
  </div>
  {error&&<p className="native-skill-error" role="alert">{error}</p>}
 </div>;
}
