"use client";
import {useLayoutEffect,useRef} from "react";

// Presentation only: original menu state, actions, permissions and keyboard
// handlers remain in the native component. A portal escapes clipped cards.
export function useContainedNativeMenu(open,anchorRef){
 const menuRef=useRef(null);
 useLayoutEffect(()=>{
  if(!open)return;
  const menu=menuRef.current,anchor=anchorRef.current;
  if(!menu||!anchor)return;
  let frame=0;
  const trigger=anchor.querySelector('button[aria-haspopup="menu"]');
  const place=()=>{
   if(!menu.isConnected||!anchor.isConnected)return;
   const frameBounds=document.getElementById("merge-native-content")?.getBoundingClientRect();
   const area=frameBounds?.width>80&&frameBounds.height>80?frameBounds:null;
   const bottomDock=document.querySelector("#merge-desktop-root .desktop-dock")?.getBoundingClientRect();
   const left=Math.max(12,area?.left+12||12),right=Math.min(innerWidth-12,area?.right-12||innerWidth-12);
   const top=Math.max(12,area?.top+12||12);
   let bottom=Math.min(innerHeight-12,area?.bottom-12||innerHeight-12);
   if(bottomDock&&bottomDock.width>bottomDock.height&&bottomDock.top>innerHeight/2)bottom=Math.min(bottom,bottomDock.top-12);
   Object.assign(menu.style,{position:"fixed",left:"0px",top:"0px",right:"auto",bottom:"auto",marginTop:"0px",maxWidth:Math.max(80,right-left)+"px",maxHeight:Math.max(40,bottom-top)+"px",overflowY:"auto",zIndex:"211"});
   const zero=menu.getBoundingClientRect(),at=anchor.getBoundingClientRect();
   let y=at.bottom+6;
   if(y+zero.height>bottom)y=at.top-zero.height-6;
   y=Math.max(top,Math.min(y,bottom-zero.height));
   const x=Math.max(left,Math.min(at.right-zero.width,right-zero.width));
   menu.style.left=(x-zero.left)+"px";menu.style.top=(y-zero.top)+"px";
  };
  const queue=()=>{cancelAnimationFrame(frame);frame=requestAnimationFrame(place);};
  place();
  if(document.activeElement===trigger||document.activeElement===document.body)menu.querySelector('[role="menuitem"]:not(:disabled)')?.focus({preventScroll:true});
  const observer=new ResizeObserver(queue);observer.observe(menu);observer.observe(anchor);
  window.addEventListener("resize",queue);window.addEventListener("scroll",queue,true);menu.addEventListener("animationend",queue);
  return()=>{if(anchor.isConnected&&(menu.contains(document.activeElement)||document.activeElement===document.body))trigger?.focus({preventScroll:true});cancelAnimationFrame(frame);observer.disconnect();window.removeEventListener("resize",queue);window.removeEventListener("scroll",queue,true);menu.removeEventListener("animationend",queue);};
 },[open,anchorRef]);
 return menuRef;
}
