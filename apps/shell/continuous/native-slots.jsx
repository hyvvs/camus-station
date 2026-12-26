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
 return <SettingsNavigation config={{continuousFrontend:true}} engine={engine} active={SETTINGS_ROUTES.find(row=>row.engine===engine&&row.section===section)?.id} available={available} nativeSearch={nativeSearch} notice={slot.dataset.camusUnavailable?<span data-camus-runtime-prerequisite>This section requires the Classroom workbench and agent runtime. <a href="/settings/status">View runtime status</a></span>:slot.dataset.settingsBusy==='true'?'Saving changes…':undefined} onNavigate={(row,href)=>{
  const event=new CustomEvent('camus:settings-navigate',{cancelable:true,detail:{engine:row.engine,section:row.section,href}});
  if(!window.dispatchEvent(event)){if(engine==='classroom'&&row.engine==='classroom')history.pushState(history.state,'',location.pathname+location.search+'#settings/'+row.section);return false;}
 }}/>
}
const slotKeys=new WeakMap();let nextSlotKey=0;
export function NativeSlots({engine,onSettingsChange}){
 const [slots,setSlots]=useState([]);
 const [heading,setHeading]=useState(null);
 useEffect(()=>{
  let frame=0,pending=null,opened=false,hadSettings=false,closeRequested=false;
  const native=document.getElementById('merge-native-content');
  function readIntent(event){
   if(engine!=='classroom')return;
   const intended=event?.detail?.href?new URL(event.detail.href,location.href):new URL(location.href);
   if(!/^\/(?:classroom(?:\/|$)|workspace$|workbench\/|project-workspace\/|pbl-v3$)/.test(intended.pathname))return;
   const hash=intended.hash;
   const section=hash==='#models'?'providers':hash.startsWith('#settings/')?hash.slice(10):null;
   pending=SETTINGS_ROUTES.some(row=>row.engine==='classroom'&&row.section===section)?section:null;opened=false;
   closeRequested=!pending&&!!document.querySelector('[data-merge-slot="settings-navigation"][data-settings-engine="classroom"]');
   schedule();
  }
  function scan(){
   frame=0;
   const classroom=engine==='classroom'?document.querySelector('[data-merge-slot="settings-navigation"][data-settings-engine="classroom"]'):null;
   if(closeRequested&&classroom&&classroom.dataset.settingsBusy!=='true'){const event=new CustomEvent('camus:settings-navigate',{cancelable:true,detail:{engine:'classroom',close:true}});if(!window.dispatchEvent(event))closeRequested=false;}
   onSettingsChange(!!classroom);
   if(engine==='classroom')setHeading(native?.querySelector('[data-testid="pro-workspace-hero-lockup"]'));
   if(native)native.inert=!!classroom&&!native.contains(classroom);
   if(pending&&engine==='classroom'){
    if(classroom){let available=[];try{available=JSON.parse(classroom.dataset.settingsAvailable||'[]');}catch{}if(!available.includes(pending)){classroom.dataset.camusUnavailable=pending;pending=null;}else delete classroom.dataset.camusUnavailable;}
   }
   if(pending&&engine==='classroom'){
    if(!classroom){
     if(!opened){
      const gear=document.querySelector('.home-desktop-settings button');
      if(gear){opened=true;gear.click();}
      else opened=!window.dispatchEvent(new CustomEvent('camus:open-workbench-settings',{cancelable:true}));
     }
    }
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
    return {slot,key:slotKeys.get(slot),signature:[slot.dataset.mergeSlot,slot.dataset.settingsEngine,slot.dataset.settingsActive,slot.dataset.settingsAvailable,slot.dataset.settingsSearch,slot.dataset.settingsBusy,slot.dataset.camusUnavailable].join('|')};
   });
   setSlots(old=>old.length===next.length&&old.every((item,i)=>item.slot===next[i].slot&&item.signature===next[i].signature)?old:next);
  }
  function schedule(){if(!frame)frame=requestAnimationFrame(scan);}
  const observer=new MutationObserver(schedule);observer.observe(document.body,{childList:true,subtree:true,attributes:true,attributeFilter:['data-settings-active','data-settings-available','data-settings-search','data-settings-busy','data-camus-unavailable','hidden']});
  window.addEventListener('camus:workbench-settings-ready',schedule);
  readIntent();scan();window.addEventListener('hashchange',readIntent);window.addEventListener('popstate',readIntent);window.addEventListener('camus:route-intent',readIntent);
  return()=>{window.removeEventListener('camus:workbench-settings-ready',schedule);observer.disconnect();cancelAnimationFrame(frame);window.removeEventListener('hashchange',readIntent);window.removeEventListener('popstate',readIntent);window.removeEventListener('camus:route-intent',readIntent);if(native)native.inert=false;onSettingsChange(false);};
 },[engine,onSettingsChange]);
 return <>{engine==='classroom'&&heading&&createPortal(<h1 className="station-lesson-heading">Create a lesson.</h1>,heading)}
  {slots.map(({slot,key})=>createPortal(slot.dataset.mergeSlot==='settings-navigation'?<SettingsSlot slot={slot}/>:slot.dataset.mergeSlot==='appearance'?<AppearancePanel/>:<BrandSignature home="/"/>,slot,key))}</>;
}
