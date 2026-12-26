"use client";
import {useSyncExternalStore} from "react";

// A device-local presentation preference. Never rewrite a workspace's
// background, custom palette or revision when switching interfaces.
const key="camus.interface.v1";
let fallback;
export function design(){
  if(typeof window==="undefined")return "research";
  if(fallback)return fallback;
  try{return localStorage.getItem(key)==="classic"?"classic":"research";}catch{return "research";}
}
export function chooseDesign(value){
  if(value!=="research" && value!=="classic")return;
  try{localStorage.setItem(key,value);fallback=null;}catch{fallback=value;}
  window.dispatchEvent(new Event("camus:design"));
}
function watch(update){
  const sync=e=>{if(e.key===key || e.key===null){fallback=null;update();}};
  window.addEventListener("storage",sync);
  window.addEventListener("camus:design",update);
  return ()=>{window.removeEventListener("storage",sync);window.removeEventListener("camus:design",update);};
}
export function useDesign(){return useSyncExternalStore(watch,design,()=>"research");}
