// Classroom can keep three live HTTP responses per open course. Leave room
// for the actual document, attachment and navigation requests on HTTP/1.
// Locks contain no account, workspace, course or conversation information.
const slots=Array.from({length:4},(_,i)=>"camus.classroom.stream."+i);

export async function withClassroomStream(signal,connect,reconnect,locks=globalThis.navigator?.locks){
  if(signal.aborted)return;
  if(!locks?.request || !locks.query)return connect();

  // Take the first available slot. Cancel the remaining waits, including
  // when a composer, course or tab closes before it gets a connection.
  const wait=new AbortController();
  const cancel=()=>wait.abort();
  // pagehide follows navigation commit. Release reads before that request
  // queues behind the old document. If the user stays, reconnect normally.
  const leaving=()=>{if(!signal.aborted)reconnect();};
  signal.addEventListener("abort",cancel,{once:true});
  globalThis.addEventListener?.("beforeunload",leaving,{once:true});
  let started=false;
  async function take(name){
    let acquired=false;
    try{
      await locks.request(name,{signal:wait.signal},async()=>{
        if(signal.aborted || started)return;
        acquired=started=true;
        cancel();
        let finished=false;
        const timer=setInterval(async()=>{
          // Only yield under contention. Use the existing native reconnect
          // so session cursors, manifest refresh and owner sync all survive.
          const state=await locks.query().catch(()=>null);
          if(!finished && !signal.aborted && state?.pending.some(lock=>lock.name===name)){
            finished=true;
            reconnect();
          }
        },6000);
        try{await connect();}
        finally{finished=true;clearInterval(timer);}
      });
    }catch(error){
      if(acquired || !wait.signal.aborted)throw error;
    }
  }
  try{
    await Promise.all(slots.map(take));
  }catch(error){
    if(started)throw error;
    // Private browsing policies can expose the API but deny a request.
    cancel();
    if(!signal.aborted){started=true;await connect();}
  }finally{
    signal.removeEventListener("abort",cancel);
    globalThis.removeEventListener?.("beforeunload",leaving);
  }
}
