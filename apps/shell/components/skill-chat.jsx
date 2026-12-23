"use client";
import {useEffect,useRef,useState} from "react";
import {useRouter} from "next/navigation";
import {SkillAccess} from "./skill-access.jsx";
import {gatewayGet,gatewayPost} from "../lib/gateway.mjs";

// Compatibility address only. DeepTutor owns every message and chat control.
export function SkillChat({tutorUrl}){
 const router=useRouter();
 const navigate=href=>{if(document.documentElement.dataset.mergeContinuous==="true"&&new URL(href,location.href).origin===location.origin)router.replace(href);else location.replace(href);};
 const [saved,remember]=useState(null),[conversation,retain]=useState(null);
 const once=useRef(false),[error,setError]=useState("");
 async function open(){
  setError("");retain(null);
  const query=new URLSearchParams(location.search);let id=query.get("id");
  if(!id && query.get("start")!=="socratic"){navigate(tutorUrl);return;}
  try{
   if(!id){const created=await gatewayPost("/skill-chats/socratic");id=created.chatId;history.replaceState(null,"","/skill-chat?id="+encodeURIComponent(id));}
   const result=await gatewayPost("/skill-chats/open-native",{chatId:id});
   history.replaceState(null,"","/skill-chat?id="+encodeURIComponent(result.chatId));
   navigate(result.href);
  }catch(e){
   if(id && e.status===409 && document.documentElement.dataset.mergeContinuous==="true"){
    // Only offer the native conversation already associated with this saved chat.
    const list=await gatewayGet("/skill-chats").catch(()=>null);
    const sid=list?.chats.find(row=>row.chatId===id)?.nativeSessionId;
    if(sid && /^[A-Za-z0-9_-]{1,160}$/.test(sid))retain("/chat/"+sid+"?dt_workspace=");
   }
   remember(id);setError(e.message);
  }
 }
 useEffect(()=>{if(!once.current){once.current=true;void open();}},[]);
 return <section className="glass-card chat-handoff" aria-live="polite">
  <h1>{error?"Chat could not open":"Opening your chat"}</h1>
  <p>{error||"Your conversation and its skills will open together."}</p>
  {error && <SkillAccess key={saved||"general"} inline={!!saved} chatId={saved} expanded={error.includes("blocked")}/>}
  {conversation&&<button className="secondary-action" onClick={()=>navigate(conversation)}>View saved conversation</button>}
  {error&&<button className="secondary-action" onClick={open}>Try again</button>}
  <a className="text-link" href={tutorUrl}>Open Chat</a>
 </section>;
}
