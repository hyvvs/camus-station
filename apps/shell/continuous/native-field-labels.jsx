"use client";
import {useEffect} from 'react';
// Wire existing explicit native labels before visibility/animation changes.
// An initially hidden or fading form still needs its labels when it opens.
// Never infer names from learner content.
export function NativeFieldLabels({engine}){
 useEffect(()=>{
  if(engine==='shell')return;let frame=0,sequence=0;
  const scan=()=>{frame=0;for(const label of document.querySelectorAll('#merge-native-content label,[role="dialog"] label')){
   if(label.closest('[contenteditable],pre,code,[data-chat-message-role]')||label.control||!label.textContent.trim())continue;
   if(label.htmlFor&&!label.dataset.camusFieldLabel)continue;
   const parent=label.parentElement,fields=[...parent.querySelectorAll('input:not([type="hidden"]),select,textarea,[role="combobox"],[role="switch"]')].filter(e=>e.getAttribute('aria-hidden')!=='true'&&!e.hidden);
   if(fields.length!==1||parent.querySelectorAll(':scope > label').length!==1)continue;const field=fields[0];
   if(field.getAttribute('aria-label')||field.getAttribute('aria-labelledby')||field.labels?.length)continue;
   if(!field.id){let id;do{id='camus-field-'+(++sequence);}while(document.getElementById(id));field.id=id;}
   label.htmlFor=field.id;label.dataset.camusFieldLabel='true';
  }

  };
  const schedule=()=>{if(!frame)frame=requestAnimationFrame(scan);};
  const observer=new MutationObserver(schedule);observer.observe(document.body,{subtree:true,childList:true,attributes:true,attributeFilter:['id','for','hidden','style','data-state']});scan();
  return()=>{observer.disconnect();cancelAnimationFrame(frame);};
 },[engine]);return null;
}
