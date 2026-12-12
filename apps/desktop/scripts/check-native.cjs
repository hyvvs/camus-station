// Launches only our hidden app, private profile and disposable fixture.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),net=require('node:net'),crypto=require('node:crypto'),{spawn}=require('node:child_process'),{createRequire}=require('node:module');
const root=path.resolve(__dirname,'../../..'),{chromium}=createRequire(path.join(root,'upstream/deeptutor/web/package.json'))('playwright');
const pause=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{
 const binary=path.resolve(process.env.CAMUS_DESKTOP_BINARY||path.join(root,'.phase0-artifacts/desktop-target/release/camus-station.exe'));
 assert.ok(binary.startsWith(path.join(root,'.phase0-artifacts')+path.sep));assert.ok(fs.statSync(binary).isFile());
 const destination=path.resolve(process.env.COMBINED_ARTIFACTS||path.join(root,'.phase0-artifacts'));
 assert.ok(destination===path.join(root,'.phase0-artifacts')||destination.startsWith(path.join(root,'.phase0-artifacts')+path.sep));
 const dir=path.join(destination,'camus-desktop-smoke-'+crypto.randomBytes(5).toString('hex'));fs.mkdirSync(dir);const label=path.basename(dir);
 const reserve=net.createServer();await new Promise(r=>reserve.listen(0,'127.0.0.1',r));const port=reserve.address().port;await new Promise(r=>reserve.close(r));
 const child=spawn(binary,['--isolated-diagnostic','--startup-failure-once','--diagnostic-dir',dir,'--debug-port',String(port)],{windowsHide:true,stdio:['ignore','pipe','pipe']});let stdout='',stderr='';child.stdout.on('data',x=>stdout+=x);child.stderr.on('data',x=>stderr+=x);const exited=new Promise((resolve,reject)=>{child.once('error',reject);child.once('exit',code=>resolve(code));});
 const sized=new WeakSet();let browser=null;const deadline=Date.now()+150000;
 try{
  while(Date.now()<deadline&&!fs.existsSync(path.join(dir,'report.json'))){
   if(!browser){try{browser=await chromium.connectOverCDP('http://127.0.0.1:'+port,{timeout:1000});}catch{await pause(150);continue;}}
   const pages=browser.contexts().flatMap(c=>c.pages());
   for(const page of pages){
    const owned=await page.evaluate(()=>window.__camusDiagnosticInstance).catch(()=>null);if(owned!==label)continue;
    if(!sized.has(page)){await page.setViewportSize({width:1440,height:900});const size=await page.evaluate(()=>({width:innerWidth,height:innerHeight}));assert.deepEqual(size,{width:1440,height:900});sized.add(page);}
    const popup=page.locator('[data-camus-native-popup-test]');if(await popup.count())await popup.click({force:true,timeout:1000}).catch(()=>{});
    const stage=await page.evaluate(()=>window.__camusNativeStage||'startup').catch(()=>null);
    if(stage&&/^(startup|startup-error|chat|classroom|settings|complete)$/.test(stage)&&!fs.existsSync(path.join(dir,stage+'.png'))){await page.screenshot({path:path.join(dir,stage+'.png'),animations:'disabled',scale:'css'}).catch(()=>{});}
   }
   await pause(100);
  }
  assert.ok(fs.existsSync(path.join(dir,'report.json')),'The hidden native app did not complete its isolated diagnostic');
  const report=JSON.parse(fs.readFileSync(path.join(dir,'report.json'),'utf8'));assert.equal(report.ok,true,report.error||'Native diagnostic failed');assert.equal(await exited,0);assert.ok(report.checks.length>=10);console.log('PASS hidden native WebView: '+report.checks.length+' checks; actual popup, byte-preserving download, file preview, Chat/Classroom/Settings and retained drafts; '+path.relative(root,dir));
 }catch(error){
  fs.writeFileSync(path.join(dir,'process.private.log'),stdout+'\n'+stderr);throw error;
 }finally{if(child.exitCode===null)child.kill();if(browser)await browser.close().catch(()=>{});}
})().catch(error=>{console.error(error.message);process.exitCode=1;});
