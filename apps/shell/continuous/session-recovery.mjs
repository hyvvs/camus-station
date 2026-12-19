// One verified personal-workspace renewal, shared by simultaneous native reads.
// A restarting service can briefly return 502/503/504 after its first ready read.
export function workspaceRecovery(openWorkspace,notify=()=>{},wait=ms=>new Promise(resolve=>setTimeout(resolve,ms))) {
 let pending=null;
 return ()=>{
  if(!pending)pending=(async()=>{
   notify('restoring');
   const delays=[200,500,1000];
   for(let attempt=0;;attempt++){
    try{const ready=await openWorkspace(true);notify(ready?'restored':'unavailable');return ready===true;}
    catch(error){
     if(![502,503,504].includes(error?.status)||attempt>=delays.length){notify('unavailable');return false;}
     await wait(delays[attempt]);
    }
   }
  })().finally(()=>{pending=null;});
  return pending;
 };
}
