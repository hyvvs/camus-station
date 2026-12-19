import test from 'node:test';
import {readFileSync} from 'node:fs';
import {createRequire} from 'node:module';
import adapt from '../continuous/export-sources-loader.cjs';
import assert from 'node:assert/strict';
import {archiveReferences, citedScripts, nativeEvidence, offlineScenes} from '../continuous/export-sources.mjs';

const native = new URL('../../../upstream/openmaic/lib/export/',import.meta.url);
const ts = createRequire(new URL('../../../upstream/deeptutor/web/package.json',import.meta.url))('typescript');
for (const name of ['script','pptx','classroom','html']) {
  test('Native '+name+' adapter accepts only the reviewed exporter',()=>{
    const resourcePath = 'use-export-'+name+'.ts';
    const original = readFileSync(new URL(resourcePath,native),'utf8');
    assert.throws(()=>adapt.call({resourcePath},original+'\n// drift'),/Review native export/);
    const changed = adapt.call({resourcePath},original);
    const output = ts.transpileModule(changed,{
      fileName:resourcePath,reportDiagnostics:true,compilerOptions:{target:ts.ScriptTarget.ES2022},
    });
    assert.deepEqual(output.diagnostics,[]);
    if (name==='script') {
      // The native Markdown action has a synchronous download contract.
      assert.match(changed,/if \(reading\) \{\s+const refs = await nativeEvidence/);
      assert.match(changed,/const isAsync = reading \|\| format === 'docx'/);
    }
  });
}

const scene = (id, order) => ({
  type:'slide',id,order,title:'Lesson '+order, actions:[],
  content:{type:'slide',canvas:{elements:[{id:'passage-'+order},{id:'citation-'+order}]}}
});
const ordinary={type:'slide',id:'intro',order:0};
const script={sceneId:'intro',text:'Keep my original speech'};
const item=descriptor=>({...descriptor,reference:'a'.repeat(24),unit:8,character:25,ocr:true,
  edition:'e'.repeat(64),excerpt:'Some <html> [link](https://example.com)'});

test('Plain native exports need no gateway or added placeholders',async()=>{
  let called=false;
  const scripts=[script];
  const refs=await nativeEvidence('abc',[ordinary],{warning:assert.fail},()=>{called=true});
  assert.equal(called,false);
  assert.equal(citedScripts([ordinary],scripts,refs,'md'),scripts);
  assert.equal(archiveReferences([ordinary],refs),'');
});

test('Verified silent slides keep their position and cannot turn quoted text into Markdown links',async()=>{
  const slides=[scene('b',2),ordinary,scene('a',1)];
  const warnings=[];
  const refs=await nativeEvidence('abc',slides,{warning:s=>warnings.push(s)},async (path,body)=>{
    assert.equal(path,'/study-context/materials/citation/bundle');
    assert.equal(body.stage,'abc');
    assert.deepEqual(body.scenes.map(s=>s.id),['b','a']);
    assert.match(body.scenes[0].stamp,/^[a-f0-9]{64}$/);
    return {sources:[item(body.scenes[1]),item({...body.scenes[0],stamp:'stale'})]};
  });
  assert.equal(warnings.length,1);
  assert.deepEqual([...refs.keys()],['a']);
  const scripts=citedScripts(slides,[script],refs,'md');
  assert.equal(scripts[0],script);
  assert.doesNotMatch(scripts[1].text,/<html>|\[link\]/);
  assert.match(scripts[1].text,/Character 25 · OCR · Edition/);
  const doc=citedScripts(slides,[script],refs,'docx');
  assert.match(doc[1].text,/<html>/);
  assert.match(archiveReferences(slides,refs),/^Scene 3 · Camus ref/);
  const original={sceneId:'a',text:'Teacher narration'};
  const narrated=citedScripts(slides,[original],refs,'docx');
  assert.match(narrated[0].text,/^Teacher narration\n\nCamus ref/);
});

test('Media ranges follow references in scripts, archives and offline lessons',async()=>{
  const slides=[scene('a',1)];
  Object.assign(slides[0].content.canvas.elements[1],{type:'text',content:'Original'});
  const timing='Subtitles · 1:02:03.125 to 1:02:05';
  const collect=value=>nativeEvidence('abc',slides,{warning:assert.fail},async (_,body)=>({
    sources:[{...item(body.scenes[0]),timing:value}],
  }));
  const refs=await collect(timing);
  for(const format of ['md','docx']) assert(citedScripts(slides,[],refs,format)[0].text.includes(timing));
  assert(archiveReferences(slides,refs).includes(timing));
  const html=evidence=>offlineScenes(slides,evidence)[0].content.canvas.elements[1].content;
  assert(html(refs).includes(timing));
  assert(!html(await collect(timing+'<img>')).includes('<img>'));
});

test('Offline copies add only validated codes without changing a saved slide or quiz',async()=>{
  const slides=[scene('a',1),{id:'q',type:'quiz',content:{type:'quiz'}}];
  Object.assign(slides[0].content.canvas.elements[1],{type:'text',content:'Original',height:45});
  const before=structuredClone(slides);
  const refs=await nativeEvidence('abc',slides,{warning:assert.fail},async (_,body)=>({
    sources:[item(body.scenes[0])],
  }));
  const copy=offlineScenes(slides,refs);
  assert.deepEqual(slides,before);
  assert.equal(copy[1],slides[1]);
  assert.match(copy[0].content.canvas.elements[1].content,/^Original.*Camus ref a{24}/);
  assert.doesNotMatch(JSON.stringify(copy),/example\.com/);
});

test('Concurrent edits, duplicate IDs and connection failures preserve native content only',async()=>{
  let warnings=0;
  const toast={warning:()=>warnings++};
  for (const kind of ['duplicate','edit','offline']) {
    const slide=scene('first',1);
    const slides=kind==='duplicate'?[slide,slide]:[slide];
    const refs=await nativeEvidence('abc',slides,toast,async (_,body)=>{
      if(kind==='offline')throw Error('offline');
      slide.title='changed';
      return {sources:[item(body.scenes[0])]};
    });
    assert.equal(refs.size,0);
  }
  assert.equal(warnings,3);
});
