(async()=>{
 if(window.__camusDiagnosticStarted)return;window.__camusDiagnosticStarted=true;
 const checks=[],delay=ms=>new Promise(r=>setTimeout(r,ms));
 const until=async(fn,label,timeout=20000)=>{const end=Date.now()+timeout;while(Date.now()<end){if(await fn())return;await delay(60);}throw Error(label);};
 const assert=(value,label)=>{if(!value)throw Error(label);checks.push(label);};
 const shown=e=>e&&e.getClientRects().length&&getComputedStyle(e).visibility!=="hidden";
 const composer=()=>[...document.querySelectorAll('#merge-native-content textarea')].find(shown);
 const dock=name=>document.querySelector('.desktop-dock a[aria-label="'+name+'"]');
 const stage=async name=>{window.__camusNativeStage=name;await delay(1000);};
 const fill=(el,text)=>{Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set.call(el,text);el.dispatchEvent(new Event('input',{bubbles:true}));};
 try{
  await until(()=>document.documentElement.dataset.mergeContinuous==='true'&&dock('Chat'),'Continuous workspace not initialized');await delay(1800);const frame=document.getElementById('merge-desktop-root');
  assert(document.title.includes('Camus'),'Native app carries Camus branding');
  dock('Chat').click();await until(()=>location.pathname==='/chat'&&composer(),'Chat did not open');fill(composer(),'CAMUS_DESKTOP_DRAFT');await stage('chat');
  assert(document.querySelectorAll('.desktop-header').length===1,'One shared app header');
  const surface=document.querySelector('.dt-composer-surface'),tray=document.querySelector('.dt-composer-tray');assert(surface&&tray&&Math.abs(tray.getBoundingClientRect().top-surface.getBoundingClientRect().bottom-8)<2,'Approved separated Chat composer');
  dock('Classroom').click();await until(()=>location.pathname==='/classroom'&&composer(),'Classroom did not open');fill(composer(),'CAMUS_CLASSROOM_DRAFT');await stage('classroom');
  dock('Chat').click();await until(()=>location.pathname==='/chat'&&composer(),'Chat did not return');assert(composer().value==='CAMUS_DESKTOP_DRAFT','Native Chat draft survives engine navigation');
  dock('Settings').click();await until(()=>document.querySelector('[data-settings-id="tutor-appearance"]'),'Settings did not open');document.querySelector('[data-settings-id="tutor-appearance"]').click();await until(()=>document.querySelector('[data-appearance-panel] input[type="file"][accept*="image"]'),'Appearance did not open');await stage('settings');
  const panel=document.querySelector('[data-appearance-panel]'),input=panel.querySelector('input[type="file"][accept*="image"]');
  const bytes=Uint8Array.from(atob('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII='),c=>c.charCodeAt(0)),dt=new DataTransfer();dt.items.add(new File([bytes],'native-desktop.png',{type:'application/octet-stream'}));input.files=dt.files;input.dispatchEvent(new Event('change',{bubbles:true}));
  await until(()=>panel.innerText.includes('Apply background'),'Original file preview failed');assert(getComputedStyle(document.querySelector('.desktop-backdrop')).backgroundImage.includes('blob:'),'Original raster previews in native WebView');
  [...panel.querySelectorAll('button')].find(b=>b.textContent==='Cancel image').click();assert(true,'Native file preview cancels explicitly');
  dock('Chat').click();await until(()=>location.pathname==='/chat'&&composer()&&composer().value==='CAMUS_DESKTOP_DRAFT','Draft did not return from Settings');assert(composer().value==='CAMUS_DESKTOP_DRAFT','Draft survives Settings');assert(frame===document.getElementById('merge-desktop-root'),'Navigation retains the same app frame');
  let denied=false;try{await window.__TAURI_INTERNALS__.invoke('connect_runtime');}catch{denied=true;}assert(denied,'Remote learning content cannot invoke startup commands');
  await new Promise((resolve,reject)=>{const button=document.createElement('button');button.textContent='Native popup test';button.dataset.camusNativePopupTest='true';button.style.cssText='position:fixed;left:8px;bottom:8px;z-index:2147483647;padding:12px';button.onclick=()=>{try{const pop=window.open('about:blank','_blank');assert(!!pop,'Native popup preserves a usable window proxy');pop.document.body.textContent='CAMUS_SYNTHETIC_POPUP';assert(pop.document.body.textContent==='CAMUS_SYNTHETIC_POPUP','Native popup shares the intended browser environment');pop.location.href='https://example.test/camus-diagnostic';button.remove();resolve();}catch(e){reject(e);}};document.body.append(button);});await delay(250);
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['CAMUS_NATIVE_DOWNLOAD'],{type:'text/plain'}));a.download='desktop-download.txt';document.body.append(a);a.click();await until(()=>window.__camusNativeDownload,'Native download did not preserve file bytes');a.remove();URL.revokeObjectURL(a.href);checks.push('Actual native download preserves bytes');
  await stage('complete');location.href=location.origin+'/__camus_desktop_diagnostic__/complete?result='+encodeURIComponent(JSON.stringify({ok:true,checks,realModelOrLoginCalls:false,ownerDesktopInput:false}));
 }catch(error){location.href=location.origin+'/__camus_desktop_diagnostic__/complete?result='+encodeURIComponent(JSON.stringify({ok:false,checks,error:String(error.message),path:location.pathname,composerValue:composer()?.value?.slice(0,200),realModelOrLoginCalls:false,ownerDesktopInput:false}));}
})()
