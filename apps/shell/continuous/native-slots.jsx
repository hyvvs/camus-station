"use client";
import {useEffect,useLayoutEffect,useState} from 'react';
import {createPortal} from 'react-dom';
import {SettingsNavigation} from '../components/settings-navigation.jsx';
import {AppearancePanel} from '../components/appearance.jsx';
import {BrandSignature} from '../components/brand.jsx';
import {SETTINGS_ROUTES} from '../lib/settings.mjs';

function SettingsSlot({slot}){
 const engine=slot.dataset.settingsEngine,section=slot.dataset.settingsActive;
 let available=[],nativeSearch={};try{available=JSON.parse(slot.dataset.settingsAvailable||'[]');nativeSearch=JSON.parse(slot.dataset.settingsSearch||'{}');}catch{}
 useLayoutEffect(()=>{slot.dataset.camusMounted='true';return()=>{delete slot.dataset.camusMounted;};},[slot]);
 return <SettingsNavigation config={{continuousFrontend:true}} engine={engine} active={SETTINGS_ROUTES.find(row=>row.engine===engine&&row.section===section)?.id} available={available} nativeSearch={nativeSearch} notice={slot.dataset.settingsBusy==='true'?'Saving changes…':undefined} onNavigate={(row,href)=>{
  const event=new CustomEvent('camus:settings-navigate',{cancelable:true,detail:{engine:row.engine,section:row.section,href}});
  if(!window.dispatchEvent(event)){if(engine==='classroom'&&row.engine==='classroom')history.pushState(history.state,'',location.pathname+location.search+'#settings/'+row.section);return false;}
 }}/>
}
const slotKeys=new WeakMap();let nextSlotKey=0;
export function NativeSlots({engine,onSettingsChange}){
 const [slots,setSlots]=useState([]);
 useEffect(()=>{
  let frame=0,pending=null,opened=false,hadSettings=false;
  const native=document.getElementById('merge-native-content');
  function readIntent(){
   if(engine!=='classroom')return;
   const section=location.hash==='#models'?'providers':location.hash.startsWith('#settings/')?location.hash.slice(10):null;
   pending=SETTINGS_ROUTES.some(row=>row.engine==='classroom'&&row.section===section)?section:null;opened=false;
   if(!pending&&hadSettings)window.dispatchEvent(new CustomEvent('camus:settings-navigate',{detail:{engine:'classroom',close:true}}));
   schedule();
  }
  function scan(){
   frame=0;
   const classroom=engine==='classroom'?document.querySelector('[data-merge-slot="settings-navigation"][data-settings-engine="classroom"]'):null;
   onSettingsChange(!!classroom);
   if(native)native.inert=!!classroom&&!native.contains(classroom);
   if(pending&&engine==='classroom'){
    if(!classroom){const gear=document.querySelector('.home-desktop-settings button');if(gear&&!opened){opened=true;gear.click();}}
    else if(classroom.dataset.settingsBusy!=='true'){
     const event=new CustomEvent('camus:settings-navigate',{cancelable:true,detail:{engine:'classroom',section:pending}});
     if(!window.dispatchEvent(event)){history.replaceState(history.state,'',location.pathname+location.search+'#settings/'+pending);pending=null;}
    }
   }
   if(!classroom&&hadSettings&&!pending){hadSettings=false;if(location.hash.startsWith('#settings/'))history.replaceState(history.state,'',location.pathname+location.search);}
   if(classroom)hadSettings=true;
   const next=[...document.querySelectorAll('[data-merge-slot]')].filter(slot=>
    ['appearance','brand','settings-navigation'].includes(slot.dataset.mergeSlot)&&!slot.closest('[hidden],[style*="display: none"]')&&
    (slot.dataset.mergeSlot!=='settings-navigation'||slot.dataset.settingsEngine===engine)
   ).map(slot=>{
    if(!slotKeys.has(slot))slotKeys.set(slot,++nextSlotKey);
    return {slot,key:slotKeys.get(slot),signature:[slot.dataset.mergeSlot,slot.dataset.settingsEngine,slot.dataset.settingsActive,slot.dataset.settingsAvailable,slot.dataset.settingsSearch,slot.dataset.settingsBusy].join('|')};
   });
   setSlots(old=>old.length===next.length&&old.every((item,i)=>item.slot===next[i].slot&&item.signature===next[i].signature)?old:next);
  }
  function schedule(){if(!frame)frame=requestAnimationFrame(scan);}
  const observer=new MutationObserver(schedule);observer.observe(document.body,{childList:true,subtree:true,attributes:true,attributeFilter:['data-settings-active','data-settings-available','data-settings-search','data-settings-busy','hidden']});
  readIntent();scan();window.addEventListener('hashchange',readIntent);window.addEventListener('popstate',readIntent);
  return()=>{observer.disconnect();cancelAnimationFrame(frame);window.removeEventListener('hashchange',readIntent);window.removeEventListener('popstate',readIntent);if(native)native.inert=false;onSettingsChange(false);};
 },[engine,onSettingsChange]);
 return slots.map(({slot,key})=>createPortal(slot.dataset.mergeSlot==='settings-navigation'?<SettingsSlot slot={slot}/>:slot.dataset.mergeSlot==='appearance'?<AppearancePanel/>:<BrandSignature home="/"/>,slot,key));
}
