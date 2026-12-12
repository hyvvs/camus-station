"use client";
import {useEffect,useRef,useState} from 'react';
import {setUnauthorizedRecovery} from '@tutor/shared/api/client';
import {getIdentityMode,workspaceReady} from '../lib/gateway.mjs';
import {workspaceRecovery} from './session-recovery.mjs';

export function SessionContinuity({contextError='',newChat,onRetryContext}){
 const [state,setState]=useState(''),recover=useRef(null);
 useEffect(()=>{
  let alive=true,installed=false;
  const restore=workspaceRecovery(workspaceReady,value=>{if(alive)setState(value);});recover.current=restore;
  void getIdentityMode().then(mode=>{if(alive&&mode==='local-workspace'){setUnauthorizedRecovery(restore);installed=true;}}).catch(()=>{});
  return()=>{alive=false;recover.current=null;if(installed)setUnauthorizedRecovery(undefined);};
 },[]);
 useEffect(()=>{if(state!=='restored')return;const timer=setTimeout(()=>setState(''),5000);return()=>clearTimeout(timer);},[state]);
 if(!state&&!contextError)return null;
 const contextOnly=!state&&!!contextError;
 return <aside data-camus-chat-sync={contextOnly&&newChat?true:undefined} className="workspace-recovery" role={state==='unavailable'||contextOnly?'alert':'status'}>
  <span>{contextOnly&&newChat?'This chat link is unavailable in this workspace.':contextOnly?'Your study context could not sync. Your current view is still open.':state==='restoring'?'Restoring your workspace connection…':state==='restored'?'Connected. If an action failed, you can try it again.':'Your learning engine is unavailable. Your current page is still open.'}</span>
  {contextOnly&&newChat&&<a href={newChat} className="secondary-action">New chat</a>}
  {(state==='unavailable'||contextOnly)&&<button type="button" className="secondary-action" onClick={()=>contextOnly?onRetryContext?.():recover.current?.()}>Try again</button>}
 </aside>;
}
