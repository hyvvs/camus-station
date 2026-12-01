// One verified personal-workspace renewal, shared by simultaneous native reads.
export function workspaceRecovery(openWorkspace,notify=()=>{}) {
 let pending=null;
 return ()=>{
  if(!pending)pending=(async()=>{
   notify('restoring');
   try{const ready=await openWorkspace(true);notify(ready?'restored':'unavailable');return ready===true;}
   catch{notify('unavailable');return false;}
  })().finally(()=>{pending=null;});
  return pending;
 };
}
