"use client";
import {useEffect} from 'react';
// Complete interaction gaps in original custom modals. Native Radix/settings,
// modeless viewers and browser dialogs keep their own existing behavior.
export function NativeModalInteractions({engine}){
 useEffect(()=>{
  if(engine==='shell')return;
  let current=null,previous=null,frame=0,lastOutside=document.activeElement;
  const visible=e=>e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})&&!e.closest('[inert],[hidden]');
  const dialogs=()=>[...document.querySelectorAll('[role="dialog"][aria-modal="true"]:not([data-state]):not([data-camus-settings]):not(dialog)')].filter(visible);
  const focusable=d=>[...d.querySelectorAll('input:not([type="hidden"]),textarea,select,button,a[href],[tabindex]')].filter(e=>visible(e)&&!e.disabled&&e.tabIndex>=0);
  const scan=()=>{frame=0;const next=dialogs().at(-1)||null;if(next===current)return;const old=current;current=next;
   if(next){previous=lastOutside?.isConnected?lastOutside:document.activeElement;document.documentElement.dataset.camusModal='true';if(!next.contains(document.activeElement))focusable(next)[0]?.focus({preventScroll:true});}
   else{delete document.documentElement.dataset.camusModal;if(previous?.isConnected&&(document.activeElement===document.body||old?.contains(document.activeElement)||!document.activeElement?.isConnected))previous.focus({preventScroll:true});previous=null;}
  };
  const schedule=()=>{if(!frame)frame=requestAnimationFrame(scan);};
  const focused=e=>{if(!current?.contains(e.target))lastOutside=e.target;};
  const keys=e=>{
   if(e.defaultPrevented||!current||!visible(current))return;
   if(e.key==='Escape'){
    const modal=current;queueMicrotask(()=>{if(!modal.isConnected||!visible(modal))return;const close=modal.querySelector('[data-camus-dismiss]:not(:disabled)')||[...modal.querySelectorAll('button')].find(b=>!b.disabled&&/^(Cancel|Close|Not now)$/.test(b.getAttribute('aria-label')||b.textContent.trim()));if(close)close.click();});
   }else if(e.key==='Tab'){
    const nodes=focusable(current),first=nodes[0],last=nodes.at(-1);if(!first)return;
    if(e.shiftKey&&(document.activeElement===first||!current.contains(document.activeElement))){e.preventDefault();last.focus();}
    else if(!e.shiftKey&&(document.activeElement===last||!current.contains(document.activeElement))){e.preventDefault();first.focus();}
   }
  };
  const observer=new MutationObserver(schedule);observer.observe(document.body,{subtree:true,childList:true,attributes:true,attributeFilter:['hidden','aria-hidden','style']});
  document.addEventListener('keydown',keys);document.addEventListener('focusin',focused);scan();
  return()=>{observer.disconnect();cancelAnimationFrame(frame);document.removeEventListener('keydown',keys);document.removeEventListener('focusin',focused);delete document.documentElement.dataset.camusModal;};
 },[engine]);return null;
}
