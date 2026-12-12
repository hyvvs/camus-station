(async()=>{
 if(window.__camusPlatformStarted)return;window.__camusPlatformStarted=true;
 const checks=[],delay=ms=>new Promise(r=>setTimeout(r,ms));
 const until=async(fn,label)=>{const end=Date.now()+15000;while(Date.now()<end){if(fn())return;await delay(50);}throw Error(label);};
 const assert=(ok,label)=>{if(!ok)throw Error(label);checks.push(label);document.title="CAMUS_NATIVE_STAGE_"+checks.length;};
 const finish=value=>{location.href=location.origin+'/__camus_desktop_diagnostic__/complete?result='+encodeURIComponent(JSON.stringify({...value,checks,fixture:'native-platform-apis',realModelOrLoginCalls:false,ownerDesktopInput:false}));};
 try{
  await until(()=>document.querySelector('[data-native-platform-fixture]'),'Native platform fixture did not load');
  assert(true,'Bundled startup connects to loopback workspace');
  const r=await fetch('/image.png'),bytes=new Uint8Array(await r.arrayBuffer()),dt=new DataTransfer();dt.items.add(new File([bytes],'native-platform.png',{type:'image/png'}));const input=document.querySelector('input');input.files=dt.files;assert(input.files[0].size===bytes.length,'Native file input retains original bytes');
  const bitmap=new Image();bitmap.src=URL.createObjectURL(input.files[0]);await bitmap.decode();assert(bitmap.naturalWidth===1&&bitmap.naturalHeight===1,'Native image decoding works');URL.revokeObjectURL(bitmap.src);
  const uploaded=await(await fetch('/upload',{method:'POST',body:input.files[0]})).json();assert(uploaded.originalBytes===true,'Native file upload delivers original bytes');
  let denied=false;try{await window.__TAURI_INTERNALS__.invoke('connect_runtime');}catch{denied=true;}assert(denied,'Remote content cannot invoke startup commands');
  denied=false;try{await window.__TAURI_INTERNALS__.invoke('setup_runtime');}catch{denied=true;}assert(denied,'Remote content cannot provision or select a service bundle');
  let sandboxDenied=false;window.addEventListener('message',e=>{if(e.origin==='null'&&e.data==='CAMUS_SANDBOX_DENIED')sandboxDenied=true;});const frame=document.createElement('iframe');frame.src='/opaque.html';document.body.append(frame);await until(()=>sandboxDenied,'Opaque content could access its parent or did not run');assert(true,'Opaque generated content cannot read the workspace');
  const a=document.createElement('a');a.href='/download';a.download='desktop-download.txt';document.body.append(a);a.click();await until(()=>window.__camusNativeDownload,'Native download failed');checks.push('Actual native download preserves bytes');
  location.href='https://example.test/native-platform-diagnostic';await delay(200);finish({ok:true});
 }catch(error){finish({ok:false,error:String(error.message)});}
})()
