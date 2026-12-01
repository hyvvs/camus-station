"use client";
import {useEffect,useLayoutEffect,useState} from 'react';

// A nonmatching media query fetches each original sheet without applying it.
// Styles switch with the native pane; the inactive engine cannot restyle it.
export function NativeStyles({engine,onReady}) {
 const [attempt,setAttempt]=useState(0),[failure,setFailure]=useState(false);
 useLayoutEffect(()=>{
  document.documentElement.dataset.mergeNative=engine;
  for(const name of ['tutor','classroom']) {
   const link=document.querySelector('[data-native-style="'+name+'"]');
   if(link)link.media=name===engine?'all':'not all';
  }
 },[engine,attempt]);
 useEffect(()=>{
  let alive=true;
  setFailure(false);onReady(engine==='shell'?engine:null);
  if(engine==='shell')return;
  const link=document.querySelector('[data-native-style="'+engine+'"]');
  const loaded=()=>{if(alive)onReady(engine);};
  const failed=()=>{if(alive)setFailure(true);};
  if(!link){failed();return;}
  if(link.sheet)loaded();
  else {link.addEventListener('load',loaded);link.addEventListener('error',failed);}
  return()=>{alive=false;link.removeEventListener('load',loaded);link.removeEventListener('error',failed);};
 },[engine,attempt,onReady]);
 return failure?<div className="surface-error" role="alert"><p>This page’s styles could not load.</p><button onClick={()=>{
  const link=document.querySelector('[data-native-style="'+engine+'"]');
  if(link){const url=new URL(link.href);url.searchParams.set('retry',Date.now().toString());link.href=url.href;}
  setAttempt(n=>n+1);
 }}>Try again</button></div>:null;
}
