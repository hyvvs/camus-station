"use client";
import {useCallback,useLayoutEffect,useRef,useState} from 'react';
import PickerShell from '@tutor/components/common/PickerShell';

// Keep the native operation and wording; change only its confirmation surface.
export function useWorkbenchConfirmation(scope){
 const [request,setRequest]=useState(null),pending=useRef(null);
 const finish=useCallback(value=>{const resolve=pending.current;pending.current=null;setRequest(null);resolve?.(value);},[]);
 useLayoutEffect(()=>()=>{const resolve=pending.current;pending.current=null;resolve?.(false);setRequest(null);},[scope]);
 const open=useCallback(value=>{if(pending.current)return Promise.resolve(false);return new Promise(resolve=>{pending.current=resolve;setRequest(value);});},[]);
 const ask=useCallback(value=>open({...value,notice:false}),[open]);
 const notify=useCallback(value=>open({...value,notice:true}),[open]);
 const dialog=<PickerShell open={!!request} onClose={()=>finish(false)} ariaLabel={request?.title} className="camus-workbench-confirm p-3">
  {request&&<div data-camus-workbench-confirm="" className="w-full max-w-sm rounded-2xl border border-[var(--border)] p-5 shadow-xl">
   <h2 className="mb-3 text-base font-semibold">{request.title}</h2>
   <p role={request.notice?'alert':undefined} className="text-sm leading-relaxed text-[var(--muted-foreground)]">{request.message}</p>
   <div className="mt-5 flex flex-wrap justify-end gap-2">
    {!request.notice&&<button type="button" className="rounded-lg border border-[var(--border)] px-3 py-2 text-sm" onClick={()=>finish(false)}>{request.cancelLabel}</button>}
    <button type="button" className="rounded-lg bg-[var(--primary)] px-3 py-2 text-sm text-[var(--primary-foreground)]" onClick={()=>finish(true)}>{request.confirmLabel}</button>
   </div>
  </div>}
 </PickerShell>;
 return {ask,notify,dialog};
}
