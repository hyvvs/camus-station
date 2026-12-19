// Exercise actual native document/portable downloads from an owned saved course.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),{createRequire}=require('node:module');
const root=path.resolve(__dirname,'../../..'),JSZip=createRequire(path.join(root,'upstream/openmaic/package.json'))('jszip');
module.exports.exerciseOtherExportFormats=async({page,out,id,capture})=>{
 const words=require('../../../upstream/openmaic/lib/i18n/locales/en-US.json').export,records=[];
 const api=(route,method='GET',body)=>page.evaluate(async({route,method,body})=>{const r=await fetch(route,{method,headers:body?{'Content-Type':'application/json'}:{},body:body?JSON.stringify(body):undefined});if(!r.ok)throw Error('Owned export fixture HTTP '+r.status);return r.json();},{route,method,body});
 const originalId=id,source=await api('/api/stages/'+originalId),speech='DeepTutor, OpenMAIC and Dito are literal names in these learner notes.';
 const made=await api('/api/stages','POST',{name:'Camus export formats'});id=made.stage.id;
 const course={...source,stage:made.stage,scenes:source.scenes.map((scene,index)=>({...scene,id:id+'-scene-'+index,stageId:id,actions:index===2?[{id:id+'-speech',type:'speech',text:speech}]:[]}))};
 // A fresh course is saved before its first native page load. Existing native
 // editor caches are preserved; an out-of-band PUT is not a cache refresh API.
 const navigate=async href=>{await page.evaluate(href=>{const a=document.createElement('a');a.href=href;document.body.appendChild(a);a.click();a.remove();},href);await page.locator('.workspace-opening').waitFor({state:'hidden',timeout:30000});await page.waitForTimeout(1000);};
 try{
 await api('/api/stages/'+id,'PUT',course);assert.deepEqual((await api('/api/stages/'+id)).scenes,course.scenes);
 await page.setViewportSize({width:1440,height:900});await navigate('/classroom/'+id);
 const trigger=page.getByRole('button',{name:require('../../../upstream/openmaic/lib/i18n/locales/en-US.json').settings.skills.download,exact:true});
 const starts=value=>new RegExp('^'+value.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'));
 const download=async(key,parent,child,extension)=>{
  // Keep the pointer outside Radix's hover menus while exercising its native
  // keyboard path. Opening the next export waits for the previous busy state.
  await page.mouse.move(0,0);await trigger.focus();await page.keyboard.press('Enter');
  const top=page.getByRole('menu').first().getByRole('menuitem',{name:starts(parent)});await top.waitFor();
  let chosen=top;if(child){await top.focus();await page.keyboard.press('ArrowRight');chosen=page.getByRole('menuitem',{name:starts(child)});await chosen.waitFor();}
  await chosen.focus();await page.getByRole('menu').last().evaluate(e=>Promise.all(e.getAnimations({subtree:true}).filter(a=>a.effect?.getTiming().iterations!==Infinity).map(a=>a.finished.catch(()=>{}))));
  await capture('native-export-'+key+'-menu');assert.ok(await chosen.isVisible(),'Export menu closed before selection');
  const pending=page.waitForEvent('download',{timeout:60000});await page.keyboard.press('Enter');const file=await pending;assert.equal(await file.failure(),null);assert.ok(file.suggestedFilename().endsWith(extension),key+' extension');
  await page.waitForFunction(()=>document.querySelectorAll('[role=menu]').length===0);
  await page.waitForFunction(label=>[...document.querySelectorAll('button')].some(e=>e.getAttribute('aria-label')===label&&!e.disabled),require('../../../upstream/openmaic/lib/i18n/locales/en-US.json').settings.skills.download);
  const dest=path.join(out,'native-export-'+key+'.private'+extension);await file.saveAs(dest);const bytes=fs.readFileSync(dest);assert.ok(bytes.length>100,key+' empty');const row={key,fileName:file.suggestedFilename(),bytes:bytes.length,sha256:crypto.createHash('sha256').update(bytes).digest('hex')};records.push(row);return {bytes,row};
 };
 const zip=async bytes=>JSZip.loadAsync(bytes),xmlText=xml=>xml.replace(/<[^>]+>/g,'').replaceAll('&amp;','&').replaceAll('&lt;','<').replaceAll('&gt;','>');
 const inspectPptx=async(bytes,expected)=>{const archive=await zip(bytes),slides=Object.keys(archive.files).filter(n=>/^ppt\/slides\/slide\d+\.xml$/.test(n));assert.equal(slides.length,expected);assert.ok(archive.file('[Content_Types].xml'));const notes=Object.keys(archive.files).filter(n=>/^ppt\/notesSlides\/notesSlide\d+\.xml$/.test(n));if(expected===3){const text=(await Promise.all(notes.map(n=>archive.file(n).async('string')))).map(xmlText).join(' ');assert.ok(text.includes(speech),'Original narration absent from placeholder deck');}return {slides:slides.length,notes:notes.length};};
 for(const placeholders of [true,false]){const {bytes,row}=await download('pptx-'+(placeholders?'placeholders':'slides'),words.pptx,placeholders?words.withPlaceholders:words.slidesOnly,'.pptx');Object.assign(row,await inspectPptx(bytes,placeholders?3:1));}
 for(const placeholders of [true,false]){const {bytes,row}=await download('resource-'+(placeholders?'placeholders':'slides'),words.resourcePack,placeholders?words.packWithPlaceholders:words.packSlidesOnly,'.zip');const archive=await zip(bytes),names=Object.keys(archive.files);const pptx=names.find(n=>n.endsWith('.pptx'));assert.ok(pptx);Object.assign(row,await inspectPptx(await archive.file(pptx).async('nodebuffer'),placeholders?3:1));const html=names.filter(n=>n.endsWith('.html'));assert.equal(html.length,1);assert.ok((await archive.file(html[0]).async('string')).includes(speech));row.interactivePages=html.length;}
 const portable=await download('classroom',words.classroomZip,null,'.zip'),archive=await zip(portable.bytes),manifest=JSON.parse(await archive.file('manifest.json').async('string'));assert.equal(manifest.scenes.length,3);assert.equal(manifest.formatVersion,1);assert.deepEqual(manifest.scenes.map(({type,title,order})=>({type,title,order})),course.scenes.map(({type,title,order})=>({type,title,order})));assert.ok(manifest.scenes.every(s=>!('id' in s)),'Native portable schema changed');assert.ok(JSON.stringify(manifest).includes(speech));assert.equal(manifest.stage.name,course.stage.name);portable.row.nativeSceneOrderAndContentPreserved=true;
 const md=await download('script-md',words.script,words.scriptMd,'.md');assert.ok(md.bytes.toString('utf8').includes(speech));assert.ok(md.bytes.toString('utf8').includes(course.stage.name));
 const docx=await download('script-docx',words.script,words.scriptDocx,'.docx'),document=await zip(docx.bytes);assert.ok(document.file('[Content_Types].xml'));const body=xmlText(await document.file('word/document.xml').async('string'));assert.ok(body.includes(speech)&&body.includes(course.stage.name));
 fs.writeFileSync(path.join(out,'native-export-formats.private.json'),JSON.stringify({downloads:records,pptxPlaceholderCountsVerified:true,resourceHtmlAndNativeManifestVerified:true,markdownAndDocxNarrationVerified:true,realModelCalls:false,limits:'Saved slide/choice/interactive fixture only. No Office rendering, media/narrated HTML/video/PBL/import/cold recovery acceptance.'},null,2));
 console.log('PASS seven actual native document/portable downloads: both PPTX and pack modes, native course ZIP, Markdown and DOCX narration');
 }finally{await navigate('/classroom/'+originalId);await api('/api/stages/'+id,'DELETE');}
};
