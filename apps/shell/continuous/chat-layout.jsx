"use client";
import {useLayoutEffect} from 'react';
// Native headers move into PageChrome on wide layouts and remain inline on
// phones. Measure presentation only; native state/resize/close behavior stays native.
export function ChatLayout({enabled}){
 useLayoutEffect(()=>{
  if(!enabled)return;
  const root=document.getElementById('merge-native-content');if(!root)return;
  let frame=0;const tracked=new Set(),panels=new Map(),sizes=new ResizeObserver(schedule);let returnFocus=null;
  const focus=event=>{if(!event.target.closest?.('.dt-viewer-panel,[role="dialog"][style*="will-change"]'))returnFocus=event.target;};
  function measure(){
   frame=0;
   for(const panel of root.querySelectorAll('.dt-viewer-panel,.chat-preview-shell > [role="dialog"][aria-label][style*="will-change"]')){
    if(!panels.has(panel))panels.set(panel,panel.inert);
    const closed=panel.getAttribute('aria-hidden')==='true',restore=closed&&panel.contains(document.activeElement);
    if(panel.inert!==closed)panel.inert=closed;
    if(restore&&returnFocus?.isConnected)returnFocus.focus();
   }
   for(const shell of root.querySelectorAll('.chat-preview-shell')){
    const parent=shell.parentElement,head=shell.querySelector(':scope > .dt-chat-head');
    if(!parent||!head||!shell.checkVisibility())continue;
    if(!tracked.has(parent)){tracked.add(parent);sizes.observe(head);sizes.observe(parent);}
    const visible=head.textContent.trim()||head.querySelector('button,a,input');
    const height=visible?Math.max(0,head.getBoundingClientRect().bottom-parent.getBoundingClientRect().top):0;
    const value=height+'px';if(parent.style.getPropertyValue('--camus-inline-chat-head')!==value)parent.style.setProperty('--camus-inline-chat-head',value);
   }
  }
  function schedule(){if(!frame)frame=requestAnimationFrame(measure);}
  const changes=new MutationObserver(schedule);changes.observe(root,{childList:true,subtree:true,attributes:true,attributeFilter:["aria-hidden"]});
  measure();window.addEventListener('resize',schedule);root.addEventListener('focusin',focus);
  return()=>{changes.disconnect();sizes.disconnect();cancelAnimationFrame(frame);window.removeEventListener('resize',schedule);root.removeEventListener('focusin',focus);for(const [panel,inert] of panels)panel.inert=inert;for(const parent of tracked)parent.style.removeProperty('--camus-inline-chat-head');};
 },[enabled]);
 return null;
}
