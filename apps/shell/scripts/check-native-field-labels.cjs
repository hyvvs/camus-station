// Real Chromium semantics check: forms must be labelled before they become visible.
const assert=require('node:assert/strict'),path=require('node:path'),{createRequire}=require('node:module');
const root=path.resolve(__dirname,'../../..'),shell=createRequire(path.join(root,'apps/shell/package.json'));
const {chromium}=createRequire(path.join(root,'upstream/deeptutor/web/package.json'))('playwright');
(async()=>{
 const result=await shell('esbuild').build({stdin:{contents:"import {createRoot} from 'react-dom/client';import {NativeFieldLabels} from './continuous/native-field-labels.jsx';createRoot(document.getElementById('labels-root')).render(<NativeFieldLabels engine='tutor'/>);",resolveDir:path.join(root,'apps/shell'),loader:'jsx'},bundle:true,write:false,format:'iife',platform:'browser',jsx:'automatic',logLevel:'silent'});
 const browser=await chromium.launch({channel:'chrome',headless:true});
 try{
  const page=await browser.newPage();await page.route('**/*',r=>r.abort());
  await page.setContent('<div id="merge-native-content"><div id="fading" style="opacity:0"><div><label>Folder name</label><input value="Existing draft"></div></div><div id="closed" hidden><label>Language</label><input value="English"></div><div id="inherited" aria-hidden="true"><label>Media model</label><select aria-hidden="true" hidden><option>Mirror</option></select><button role="combobox">Selected model</button></div><div><label>Native title</label><input id="native-name" aria-label="Original accessible name" value="Keep value"></div><div contenteditable="true"><label>Learner label</label><input id="learner-input"></div></div><div id="labels-root"></div>');
  await page.addScriptTag({content:result.outputFiles[0].text});
  await page.waitForFunction(()=>['fading','closed','inherited'].every(id=>!!document.querySelector('#'+id+' label').control));
  assert.equal(await page.locator('#fading input').inputValue(),'Existing draft');
  assert.equal(await page.locator('#closed input').inputValue(),'English');
  assert.equal(await page.locator('#inherited label').evaluate(e=>e.control.getAttribute('role')),'combobox');
  assert.equal(await page.locator('#native-name').getAttribute('aria-label'),'Original accessible name');
  assert.equal(await page.locator('#learner-input').evaluate(e=>e.labels.length),0);
  await page.locator('#fading').evaluate(e=>e.style.opacity='1');await page.locator('#fading label').click();
  assert.equal(await page.getByRole('textbox',{name:'Folder name',exact:true}).evaluate(e=>document.activeElement===e),true);
  console.log('PASS real Chromium: labels exist before fade/hidden forms open; hidden select mirror excluded; native names/values and learner content preserved; label click focuses original input');
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
