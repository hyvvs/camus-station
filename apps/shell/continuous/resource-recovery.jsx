"use client";
import Link from 'next/link';
import {useState} from 'react';

// Only mounted by a route's own failed read. Never fetch, infer access or
// choose another item here. Each caller retains its own scoped destination.
export function ResourceRecovery({title,detail,href,label,children,retry,retryLabel='Try again'}) {
 const [busy,setBusy]=useState(false);
 const [failed,setFailed]=useState(false);
 async function repeat(){
  if(busy)return;
  setBusy(true);setFailed(false);
  try{await retry();}catch{setFailed(true);}finally{setBusy(false);}
 }
 return <div className="camus-recovery">
  <div>
   <div role="alert">
    <h2>{title}</h2>
    <p>{failed?'Still unable to open this item. Check your connection and try again.':detail}</p>
   </div>
   <nav aria-label="Recovery">
    <Link href={href} replace>{label}</Link>
    {retry&&<button type="button" disabled={busy} onClick={repeat}>{busy?'Trying again…':retryLabel}</button>}
    {children}
   </nav>
  </div>
 </div>;
}
