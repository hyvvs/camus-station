// Real native downloads from a disposable, restored Classroom. Inspect bytes
// before teardown. Never reuse an owner browser or an external provider.
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const locale = require('../../upstream/openmaic/lib/i18n/locales/en-US.json');
const words = locale.export;
const label = locale.settings.skills.download;
const phrases = ['Optical instruments telescope', 'Modern observatories telescope'];

async function download(page, parent, child, extension) {
  const starts = s => new RegExp('^'+s.replace(/[.*+?^$|()[\]{}\\]/g, '\\$&'));
  await page.mouse.move(0,0);
  await page.getByRole('button',{name:label,exact:true}).focus();
  await page.keyboard.press('Enter');
  let chosen = page.getByRole('menu').first().getByRole('menuitem',{name:starts(parent)});
  await chosen.focus();
  if (child) {
    await page.keyboard.press('ArrowRight');
    chosen = page.getByRole('menuitem',{name:starts(child)});
    await chosen.focus();
  }
  await page.getByRole('menu').last().evaluate(e => Promise.all(e.getAnimations({subtree:true})
    .filter(a=>a.effect?.getTiming().iterations!==Infinity).map(a=>a.finished.catch(()=>{}))));
  const [file] = await Promise.all([page.waitForEvent('download'),page.keyboard.press('Enter')]);
  assert.equal(await file.failure(),null);
  assert(file.suggestedFilename().endsWith(extension));
  await page.waitForFunction(()=>!document.querySelector('[role=menu]'));
  await page.waitForFunction(name=>[...document.querySelectorAll('button')]
    .some(e=>e.getAttribute('aria-label')===name && !e.disabled),label);
  return fs.readFile(await file.path());
}

const references = s => [...s.matchAll(/Camus ref ([a-f0-9]{24})/g)].map(m=>m[1]);
const xml = async (archive,name) => (await archive.file(name).async('string')).replace(/<[^>]+>/g,'');

exports.exportsAfterEdit = async (page,ids) => {
  const md = String(await download(page,words.script,words.scriptMd,'.md'));
  assert.deepEqual(references(md),ids.slice(0,1));
  assert(md.includes(phrases[0]) && !md.includes(phrases[1]));
};

function archives(classroomRoot) {
  return require(require.resolve('jszip',{paths:[
    path.resolve(__dirname,'../../upstream/openmaic'),
    path.resolve(classroomRoot)
  ]}));
}

// Learner copies are not new provenance claims. Check the existing Word
// converter and both card scopes keep codes the learner explicitly copied.
exports.checkNoteCopies = async (page, classroomRoot, bulk, codes) => {
  const transfers = await page.evaluate(async ({bulk,codes})=>{
    const {csrfToken} = await (await fetch('/gateway/auth/csrf')).json();
    async function documents(route,body) {
      const response = await fetch('/native/tutor/api/documents'+route,{
        method:body?'POST':'GET',headers:{'X-CSRF-Token':csrfToken,'Content-Type':'application/json'},
        body:body?JSON.stringify(body):undefined});
      if(!response.ok) throw Error('Note transfer '+route+' '+response.status);
      return response;
    }
    const word = await documents('/export/docx',{title:'Cited sources',content:bulk});
    const singles = [];
    for (const [i,code] of codes.entries()) {
      const cards = [{front:'Source '+i,back:'Camus ref '+code}];
      const note = await (await documents('',{title:'Reference '+i,blocks:[{
        id:'source-'+i,type:'learning',props:{kind:'flashcards',data:JSON.stringify({cards})}
      }]})).json();
      singles.push(await (await documents('/'+note.id+'/flashcards/export')).text());
    }
    return {word:Array.from(new Uint8Array(await word.arrayBuffer())),singles,
      all:await (await documents('/flashcards/export')).text()};
  },{bulk,codes});
  const body = await xml(await archives(classroomRoot).loadAsync(Buffer.from(transfers.word)),'word/document.xml');
  assert.match(transfers.all,/#separator:tab/);
  for (const [i,code] of codes.entries()) {
    assert(body.includes(code) && body.includes(phrases[i]));
    assert.deepEqual(references(transfers.singles[i]),[code]);
    assert(transfers.all.includes('Camus ref '+code));
  }
};

exports.checkExports = async (page, classroomRoot, expected=phrases, timing='') => {
  const JSZip = archives(classroomRoot);
  const archive = async (...args) => JSZip.loadAsync(await download(page,...args));
  const response = page.waitForResponse(r=>r.url().endsWith('/citation/bundle'));
  const [mdBytes,count] = await Promise.all([
    download(page,words.script,words.scriptMd,'.md'),
    response.then(r=>r.json()).then(data=>data.sources.length)
  ]);
  assert.equal(count,expected.length);
  const md = String(mdBytes);
  const ids = references(md);
  assert.equal(ids.length,expected.length);
  assert.equal(new Set(ids).size,ids.length);
  function checkTime(value) {
    if(timing) assert(value.includes(timing) && !value.includes('Opening remarks'));
  }
  const doc = await archive(words.script,words.scriptDocx,'.docx');
  const body = await xml(doc,'word/document.xml');
  assert.deepEqual(references(body),ids);
  for (const [i,reference] of ids.entries()) {
    for (const content of [md,body]) {
      assert(content.includes(expected[i]) && content.indexOf(expected[i]) < content.indexOf(reference));
      checkTime(content);
      assert(content.includes('Edition ') && content.includes('Character '));
    }
    const result = await page.evaluate(async reference=>{
      const {csrfToken} = await (await fetch('/gateway/auth/csrf')).json();
      const response = await fetch('/gateway/study-context/materials/citation/export',{
        method:'POST',headers:{'X-CSRF-Token':csrfToken,'Content-Type':'application/json'},
        body:JSON.stringify({target:{reference}})});
      return (await response.json()).text;
    },reference);
    checkTime(result);
    assert(result.includes(expected[i]) && result.includes(reference));
  }

  for (const placeholders of [false,true]) {
    const slides = await archive(words.pptx,placeholders?words.withPlaceholders:words.slidesOnly,'.pptx');
    const pack = await archive(words.resourcePack,placeholders?words.packWithPlaceholders:words.packSlidesOnly,'.zip');
    const deck = Object.keys(pack.files).find(name=>name.endsWith('.pptx'));
    for (const pptx of [slides,await JSZip.loadAsync(await pack.file(deck).async('nodebuffer'))]) {
      const count = pptx.file(/^ppt\/slides\/slide\d+\.xml$/).length;
      assert.equal(count,expected.length+Number(placeholders));
      for (let n=1;n<=count;n++) {
        const notes = await xml(pptx,'ppt/notesSlides/notesSlide'+n+'.xml');
        if(n<=ids.length) checkTime(notes);
        assert.deepEqual(references(notes),ids.slice(n-1,n));
      }
    }
  }
  const portable = await archive(words.classroomZip,null,'.zip');
  const manifest = JSON.parse(await portable.file('manifest.json').async('string'));
  assert.equal(manifest.formatVersion,1);
  assert.deepEqual(manifest.scenes.map(s=>s.type),[...expected.map(()=>'slide'),'quiz']);
  assert(manifest.scenes.every(s=>!('id' in s)));
  const codes=await portable.file('Camus references.txt').async('string');
  checkTime(codes);
  assert.deepEqual(references(codes),ids);
  const html = String(await download(page,words.html,words.htmlSilent,'.html'));
  const manifestText = await page.evaluate(source=>{
    const doc = new DOMParser().parseFromString(source,'text/html');
    if (!doc.querySelector('meta[http-equiv="Content-Security-Policy"]')) throw Error('Missing HTML policy');
    return doc.getElementById('openmaic-classroom').textContent;
  },html);
  const offline = JSON.parse(manifestText);
  assert.equal(offline.scenes.length,expected.length+1);
  assert.deepEqual(references(JSON.stringify(offline)),ids);
  for (const [i,phrase] of expected.entries()) {
    const content = JSON.stringify(offline.scenes[i].content);
    checkTime(content);
    assert(content.includes(phrase) && content.includes(ids[i]));
  }
  const line = md.split('\n').find(row=>row.startsWith('Camus ref '+ids.at(-1)));
  assert.match(line,/Edition [a-f0-9]{64}/);
  return {ids,line};
};
