"use client";
import {useEffect} from 'react';
// The original mobile classroom owns its internal layout. Supply the actual
// visible workspace height so its keyboard/rotation logic runs below Camus chrome.
export function NativeViewport({engine}){
 useEffect(()=>{
  if(engine!=='classroom')return;
  const root=document.documentElement,previous=root.style.getPropertyValue('--camus-viewport-height');let frame=0;
  const paint=()=>{frame=0;root.style.setProperty('--camus-viewport-height',(window.visualViewport?.height||innerHeight)+'px');};
  const schedule=()=>{if(!frame)frame=requestAnimationFrame(paint);};
  window.addEventListener('resize',schedule);window.visualViewport?.addEventListener('resize',schedule);paint();
  return()=>{cancelAnimationFrame(frame);window.removeEventListener('resize',schedule);window.visualViewport?.removeEventListener('resize',schedule);if(previous)root.style.setProperty('--camus-viewport-height',previous);else root.style.removeProperty('--camus-viewport-height');};
 },[engine]);return null;
}
