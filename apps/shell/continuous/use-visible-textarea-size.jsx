"use client";
import {useLayoutEffect} from "react";

// A retained native page can run its layout effect while hidden by Activity.
// Fit only at a real width, and refit when that original field is revealed.
export function useVisibleTextareaSize(ref,value,maxHeight=Infinity){
 useLayoutEffect(()=>{
  const field=ref.current;if(!field)return;
  let frame=0,stopped=false,width=-1;
  const fit=()=>{if(stopped||!field.isConnected||!field.getClientRects().length||field.clientWidth<1)return;field.style.height="0px";field.style.height=Math.min(maxHeight,Math.max(parseFloat(getComputedStyle(field).lineHeight)||0,field.scrollHeight))+"px";};
  const queue=()=>{cancelAnimationFrame(frame);frame=requestAnimationFrame(fit);};
  const sizes=new ResizeObserver(entries=>{const next=entries[0]?.contentRect.width;if(next!==width){width=next;queue();}});
  sizes.observe(field);fit();window.addEventListener("resize",queue);document.fonts?.ready.then(()=>{if(!stopped)queue();});
  return()=>{stopped=true;sizes.disconnect();cancelAnimationFrame(frame);window.removeEventListener("resize",queue);};
 },[ref,value,maxHeight]);
}
