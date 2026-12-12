// Account-wide resume metadata; per-tab native URLs and running work keep scope.
const copy=value=>JSON.parse(JSON.stringify(value));
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
export function contextScope(selection){
 if(selection===null)return null;
 const ref=selection?.reference;
 if(ref?.engine!=='tutor'||!['workspace','conversation'].includes(ref.kind)||typeof ref.id!=='string'||(ref.kind==='conversation'&&!ref.id))throw new Error('This saved context cannot be opened here.');
 const value=selection?.workspace||ref;
 if(value?.engine!=='tutor'||value.kind!=='workspace'||typeof value.id!=='string')throw new Error('This saved context cannot be opened here.');
 return value.id;
}
export function nativePointer(pathname,workspace){
 const scope={engine:'tutor',kind:'workspace',id:workspace};
 const match=pathname.match(/^\/chat\/([^/]+)$/);
 return match?{reference:{engine:'tutor',kind:'conversation',id:decodeURIComponent(match[1])},workspace:scope}:{reference:scope,workspace:null};
}
export function resumeContextChat(snapshot,workspace){
 const selection=snapshot?.selection;
 if(!selection||contextScope(selection)!==workspace||selection.reference?.kind!=='conversation')return null;
 return '/chat/'+encodeURIComponent(selection.reference.id)+'?dt_workspace='+encodeURIComponent(workspace);
}
function snapshot(value){
 if(!value||!Number.isInteger(value.revision)||value.revision<0||!Object.hasOwn(value,'selection'))throw new Error('The saved context response was incomplete.');
 contextScope(value.selection);return copy(value);
}
function pointer(selection){return selection?{reference:selection.reference,workspace:selection.workspace}:null;}
export class SharedContext {
 constructor(get,post,onState=()=>{}){this.get=get;this.post=post;this.onState=onState;this.current=null;this.desired=null;this.intent=0;this.tail=Promise.resolve();this.error='';}
 async load(){
  await this.tail;const observed=this.intent;
  try{const value=snapshot(await this.get('/study-context'));if(observed===this.intent){this.current=value;this.error='';this.onState('');}return this.current;}
  catch(error){if(observed===this.intent){this.error=error.message||'Study context could not sync.';this.onState(this.error);}return null;}
 }
 select(value){
  const desired=copy(value),intent=++this.intent;this.desired=desired;
  const run=async()=>{
   if(intent!==this.intent)return false;
   if(!this.current)return false; // Failed reads never become revision zero or General.
   if(same(desired,pointer(this.current.selection))){this.error='';this.onState('');return true;}
   try{
    const value=snapshot(await this.post('/study-context/select',{revision:this.current.revision,...desired}));
    if(!same(pointer(value.selection),desired))throw new Error('The saved context did not match this view.');
    this.current=value;
    if(intent===this.intent){this.error='';this.onState('');}
    return true;
   }catch(error){
    if(intent===this.intent){
     this.error=error.message||'Study context could not sync.';
     // A rejected conversation reference must never replace a valid saved selection.
     const unavailable=desired?.reference?.kind==='conversation'&&[403,404].includes(error.status);
     this.onState(this.error,unavailable?copy(desired):null);
    }
    return false;
   }
  };
  this.tail=this.tail.then(run,run);return this.tail;
 }
 async retry(){if(!await this.load())return false;return this.desired?this.select(this.desired):true;}
}
