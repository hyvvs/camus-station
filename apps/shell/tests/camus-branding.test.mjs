import test from 'node:test';
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
import {readFile,readdir} from 'node:fs/promises';
const require=createRequire(import.meta.url),{brandMessages,brandText}=require('../continuous/brand-messages.cjs');
test('system labels rebrand before interpolation without changing lookup keys',()=>{
 const raw={'DeepTutor setting':'Configure DeepTutor for {{filename}}',nested:{brand:'OpenMAIC'},items:['DEEPTUTOR',17,null]};
 const result=brandMessages(raw);assert.equal(result['DeepTutor setting'],'Configure Camus Station for {{filename}}');assert.equal(result.nested.brand,'Camus Station');assert.deepEqual(result.items,['Camus Station',17,null]);assert.equal(raw.nested.brand,'OpenMAIC');assert.equal(brandText('Ask Dito'),'Ask Camus');assert.equal(brandText('Ask {{agentName}}').replace('{{agentName}}','Dito'),'Ask Dito');
 // Native interpolation happens later, preserving a learner's actual filename.
 assert.equal(result['DeepTutor setting'].replace('{{filename}}','DeepTutor notes.pdf'),'Configure Camus Station for DeepTutor notes.pdf');
});
test('technical destinations, inline code and native IDs retain their bytes',()=>{
 const source='DeepTutor documentation https://github.com/HKUDS/DeepTutor and `DeepTutorApp`';
 assert.equal(brandText(source),'Camus Station documentation https://github.com/HKUDS/DeepTutor and `DeepTutorApp`');
 assert.equal(brandText('DeepTutorApp and @openmaic/storage'),'DeepTutorApp and @openmaic/storage');
});
test('real English setup template rebrands while original native key remains',async()=>{
 const original=JSON.parse(await readFile(new URL('../../../upstream/deeptutor/web/locales/en/app.json',import.meta.url),'utf8'));
 const result=brandMessages(original);assert.match(original['settings.agentSetup.description'],/DeepTutor/);assert.match(result['settings.agentSetup.description'],/Camus Station/);assert.deepEqual(Object.keys(result),Object.keys(original));
});


test('native system copy inventory has no unreviewed or stale presentation literals',()=>{
 const result=require('../scripts/audit-native-branding.cjs').audit();assert.ok(result.replace>=40);assert.ok(result.translation>=70);assert.ok(result.preserve>=18);assert.equal(result.adaptedModules,1);
});

test('direct responder labels change while native responder IDs and user names retain bytes',async()=>{
 const {transform}=require('../continuous/brand-source.cjs'),manifest=require('../lib/native-branding.json');
 const filename=new URL('../../../upstream/deeptutor/web/components/chat/home/SideChatResponderMenu.tsx',import.meta.url),original=await readFile(filename,'utf8');const transformed=transform(original,filename.pathname.replace(/^\/(?=[A-Za-z]:)/,''),manifest);
 assert.ok(transformed.includes(': "Camus"'));assert.ok(transformed.includes('value.kind !== "dito"'));assert.ok(transformed.includes('value.name'));assert.ok(original.includes(': "Dito"'));
});

test('missing English native templates brand before interpolation without changing lookup identity',async()=>{
 const loader=require('../continuous/brand-messages-loader.cjs'),manifest=require('../lib/native-branding.json');
 const original=JSON.parse(await readFile(new URL('../../../upstream/deeptutor/web/locales/en/app.json',import.meta.url),'utf8'));
 const loaded=JSON.parse(loader.call({resourcePath:'/repo/upstream/deeptutor/web/locales/en/app.json'},JSON.stringify(original)));
 for(const row of manifest.entries.filter(r=>r.action==='translation'))assert.ok(loaded[row.template],row.file+':'+row.line);
 assert.equal(brandText('e.g. HKUDS/DeepTutor'),'e.g. HKUDS/DeepTutor');
 assert.equal(brandText('Ask {{name}} about DeepTutor').replace('{{name}}','DeepTutor notes'),'Ask DeepTutor notes about Camus Station');
});

test('template-chunk presentation changes preserve runtime expressions and original native bytes',()=>{
 const {literals,transform}=require('../continuous/brand-source.cjs'),filename=new URL('../../../upstream/openmaic/components/scene-renderers/pbl/v3/report-share-dialog.tsx',import.meta.url).pathname.replace(/^\/(?=[A-Za-z]:)/,'');
 const source='const title = `OpenMAIC-${theme}.png`;';const row=literals(source,filename).rows[0];
 const result=transform(source,filename,{entries:[{file:'upstream/openmaic/components/scene-renderers/pbl/v3/report-share-dialog.tsx',hash:row.hash,action:'replace',replacement:'Camus Station-'}]});
 assert.equal(result,'const title = `Camus Station-${theme}.png`;');
});


test('built-in skill prose rebrands for display; user/admin skills, code and legal content retain bytes',()=>{
 const {brandProse,skillDescription,skillContent}=require('../continuous/brand-prose.cjs');
 const text='DeepTutor skills\n```python\nprint("DeepTutor")\n```\nCopyright DeepTutor\n    DeepTutor code\n`DeepTutor`';
 assert.equal(brandProse(text),'Camus Station skills\n```python\nprint("DeepTutor")\n```\nCopyright DeepTutor\n    DeepTutor code\n`DeepTutor`');
 for(const source of ['user','admin',undefined]){const skill={source,description:'DeepTutor notes'};assert.equal(skillDescription(skill),skill.description);assert.equal(skillContent(skill,text),text);}
 assert.equal(skillDescription({source:'builtin',description:'DeepTutor skills'}),'Camus Station skills');
});


test('builtin metadata display retains original IDs, enums, schemas and raw objects',()=>{
 const {builtinTools,systemText}=require('../continuous/brand-prose.cjs'),template=require('../lib/native-branding.json').systemTemplates[0].template;
 const input=[{name:'deeptutor.native_id',description:template,parameters:[{name:'OpenMAIC',description:'DeepTutor notes',enum:['DeepTutor'],default:'Dito'}],hints:{en:{short_description:template,aliases:[{name:'OpenMAIC',description:template}]}}}];
 const before=structuredClone(input),result=builtinTools(input);assert.deepEqual(input,before);assert.equal(result[0].name,input[0].name);assert.deepEqual(result[0].parameters,input[0].parameters);assert.equal(result[0].hints.en.aliases[0].name,'OpenMAIC');assert.equal(systemText('DeepTutor notes'),'DeepTutor notes');assert.ok(!result[0].description.includes('DeepTutor'));
});


test('localized spaced product name rebrands without changing CLI commands',async()=>{
 const it=JSON.parse(await readFile(new URL('../../../upstream/deeptutor/web/locales/it/app.json',import.meta.url),'utf8'));
 assert.equal(brandMessages(it)['composer.tray.deeptutor'],'Camus Station');assert.equal(brandText('Run `deeptutor start`'),'Run `deeptutor start`');
});


test('all reviewed native UI expressions still match their original source and parse after adaptation',async()=>{
 const loader=require('../continuous/brand-source-loader.cjs'),manifest=require('../lib/native-branding.json'),ts=createRequire(new URL('../../../upstream/deeptutor/web/package.json',import.meta.url))('typescript');
 const {fileURLToPath}=await import('node:url');
 for(const row of manifest.expressionEdits){const url=new URL('../../../'+row.file,import.meta.url),original=await readFile(url,'utf8'),result=loader.call({resourcePath:fileURLToPath(url)},original);const parsed=ts.createSourceFile(row.file,result,ts.ScriptTarget.Latest,true,ts.ScriptKind.TSX);assert.equal(parsed.parseDiagnostics.length,0,row.file);assert.notEqual(result,original);
  const names=tree=>tree.statements.filter(ts.isImportDeclaration).flatMap(n=>[n.importClause?.name?.text,...(n.importClause?.namedBindings?.elements?.map(e=>e.name.text)||[]),ts.isNamespaceImport(n.importClause?.namedBindings||{})?n.importClause.namedBindings.name.text:null].filter(Boolean));
  const duplicates=values=>values.filter((v,i)=>values.indexOf(v)!==i).sort();
  assert.deepEqual(duplicates(names(parsed)),duplicates(names(ts.createSourceFile(row.file,original,ts.ScriptTarget.Latest,true,ts.ScriptKind.TSX))),row.file+' import bindings');}
});


test('native presentation adapters produce identical output from LF and CRLF checkouts',async()=>{
 const loader=require('../continuous/brand-source-loader.cjs'),manifest=require('../lib/native-branding.json'),{fileURLToPath}=await import('node:url');
 for(const row of manifest.expressionEdits){const url=new URL('../../../'+row.file,import.meta.url),original=(await readFile(url,'utf8')).replace(/\r\n/g,'\n'),ctx={resourcePath:fileURLToPath(url)};assert.equal(loader.call(ctx,original),loader.call(ctx,original.replace(/\n/g,'\r\n')),row.file);}
});
import {brandSvg,BRAND} from '../lib/brand.mjs';
test('wordmarks use deterministic glyph outlines instead of absent build-host fonts',async()=>{
 const data=JSON.parse(await readFile(new URL('../lib/brand-wordmark.json',import.meta.url),'utf8'));
 assert.equal(data.text,BRAND.shortName);assert.equal(data.unitsPerEm,1000);assert.equal(data.paths.length,[...data.text].length);
 assert.ok(data.paths.filter(p=>p.d).length>=12);assert.ok(data.advance*.025+43<246);
 for(const light of [false,true]){const svg=brandSvg({wordmark:true,light});assert.ok(!svg.includes('<text'));assert.ok(svg.includes(data.paths[0].d));assert.ok(svg.includes('scale(.025 -.025)'));}
});


test('original standalone emitter changes system generator/verdict ink, retaining CSP, native IDs and learner data',async()=>{
 const {transform}=require('../continuous/brand-source.cjs'),manifest=require('../lib/native-branding.json'),ts=createRequire(new URL('../../../upstream/deeptutor/web/package.json',import.meta.url))('typescript'),{fileURLToPath}=await import('node:url');
 const scripts=new Map();for(const name of ['contract','assemble']){const url=new URL('../../../upstream/openmaic/lib/export/standalone-html/'+name+'.ts',import.meta.url);scripts.set(name,{file:fileURLToPath(url),source:await readFile(url,'utf8')});}
 const load=(name,adapted)=>{const row=scripts.get(name);assert.ok(row);const source=adapted?require('../continuous/brand-source-loader.cjs').call({resourcePath:row.file},row.source):row.source;const compiled=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;const module={exports:{}};new Function('module','exports','require',compiled)(module,module.exports,request=>{assert.equal(request,'./contract');return load('contract',adapted);});return module.exports;};
 const original=load('assemble',false),adapted=load('assemble',true),title='DeepTutor, Dito & OpenMAIC notes',input={manifest:{stage:{name:title},scenes:[]},config:{strings:{scriptRequired:"A learner's Dito notes"}},lang:'en',playerScript:'/* native bundle input */',playerStyle:'body{color:black}'};
 const before=original.assembleStandaloneHtml(input),after=adapted.assembleStandaloneHtml(input);
 const skin=(await readFile(new URL('../lib/export-player.css',import.meta.url),'utf8')).replace(/\r\n/g,'\n');assert.ok(after.includes('<style>'+skin+'</style>'));assert.equal(after.replace('\n<style>'+skin+'</style>',''),before.replace('content="OpenMAIC"','content="Camus Station"'));assert.equal(adapted.STANDALONE_HTML_CSP,original.STANDALONE_HTML_CSP);assert.equal(adapted.STANDALONE_HTML_LINKED_FILES_CSP,original.STANDALONE_HTML_LINKED_FILES_CSP);
 assert.ok(after.includes('id="openmaic-classroom"'));assert.ok(after.includes('DeepTutor, Dito &amp; OpenMAIC notes'));
 const payload=JSON.parse(after.split('id="openmaic-classroom">')[1].split('</script>')[0]);assert.equal(payload.stage.name,title);const custom='.text-emerald-600 {color:#123456}';const customized=adapted.assembleStandaloneHtml({...input,extraStyles:[custom]});assert.ok(customized.indexOf('<style>'+custom+'</style>')>customized.indexOf('<style>'+skin+'</style>'));assert.ok(skin.includes(':where('));
});

test('export README presentation adapts the product heading and preserves the third-party link and technical fonts',async()=>{
 const {literals,transform}=require('../continuous/brand-source.cjs'),manifest=require('../lib/native-branding.json'),url=new URL('../../../upstream/openmaic/lib/video-export/emit-hyperframes/index.ts',import.meta.url),{fileURLToPath}=await import('node:url'),file=fileURLToPath(url),source=await readFile(url,'utf8');
 const entry=manifest.entries.find(r=>r.file.endsWith('/emit-hyperframes/index.ts')&&r.line===1163),row=literals(source,file).rows.find(r=>r.hash===entry.hash);
 assert.equal(entry.replacement,row.value.replace('OpenMAIC video export','Camus Station video export'));assert.ok(entry.replacement.includes('https://github.com/heygen-com/hyperframes'));assert.ok(transform(source,file,manifest).includes('OpenMAIC Inter'));
});


import fsSync from 'node:fs';
import nodePath from 'node:path';
import {randomUUID} from 'node:crypto';
import nodeOs from 'node:os';

test('Classroom stock server copy preserves native AST operations, imports and mapping keys',async()=>{
 const loader=require('../continuous/brand-source-loader.cjs'),manifest=require('../lib/native-branding.json'),ts=createRequire(new URL('../../../upstream/deeptutor/web/package.json',import.meta.url))('typescript'),{fileURLToPath}=await import('node:url');
 const exceptions=new Set(['upstream/openmaic/lib/export/standalone-html/assemble.ts','upstream/openmaic/lib/export/pptx-scene-placeholders.ts']);
 const shape=node=>{const children=[];ts.forEachChild(node,n=>{children.push(shape(n));});return {kind:node.kind,text:ts.isStringLiteralLike(node)||ts.isTemplateHead(node)||ts.isTemplateMiddle(node)||ts.isTemplateTail(node)?'<copy>':ts.isIdentifier(node)||ts.isNumericLiteral(node)?node.text:undefined,children};};
 for(const row of manifest.classroomServerModules){const url=new URL('../../../'+row.file,import.meta.url),original=await readFile(url,'utf8'),result=loader.call({resourcePath:fileURLToPath(url)},original),before=ts.createSourceFile(row.file,original,ts.ScriptTarget.Latest,true),after=ts.createSourceFile(row.file,result,ts.ScriptTarget.Latest,true);
  assert.equal(after.parseDiagnostics.length,0,row.file);
  if(!exceptions.has(row.file))assert.deepEqual(shape(after),shape(before),row.file);
  const imports=tree=>tree.statements.filter(n=>ts.isImportDeclaration(n)||ts.isExportDeclaration(n)).map(n=>n.moduleSpecifier?.text);assert.deepEqual(imports(after),imports(before),row.file);
  const keys=tree=>{const result=[];const visit=n=>{if(ts.isPropertyAssignment(n))result.push(n.name.getText(tree));ts.forEachChild(n,visit);};visit(tree);return result;};assert.deepEqual(keys(after),keys(before),row.file);
 }
});

test('Classroom attribution uses canonical app URL while preserving target policy and caller headers',async()=>{
 const loader=require('../continuous/brand-source-loader.cjs'),ts=createRequire(new URL('../../../upstream/deeptutor/web/package.json',import.meta.url))('typescript'),{fileURLToPath}=await import('node:url'),url=new URL('../../../upstream/openmaic/lib/config/app-attribution.ts',import.meta.url),original=await readFile(url,'utf8'),result=loader.call({resourcePath:fileURLToPath(url)},original);
 const module={exports:{}};new Function('module','exports',ts.transpileModule(result,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText)(module,module.exports);const m=module.exports;
 assert.equal(m.APP_ATTRIBUTION_URL,BRAND.homepage);assert.equal(m.APP_URL_HEADER,'X-App-URL');
 const init={method:'POST',headers:{Authorization:'Bearer synthetic-only','X-Caller':'retained'}};assert.equal(m.withAppAttributionInit('https://api.openai.com/v1',init),init);
 for(const target of ['https://tokendance.space.evil.invalid/v1','https://evil-tokendance.space/v1','relative/path'])assert.deepEqual(m.appAttributionHeaders(target),{});
 const output=m.withAppAttributionInit('https://API.TOKENDANCE.space/v1',init);assert.equal(new Headers(output.headers).get('Authorization'),init.headers.Authorization);assert.equal(new Headers(output.headers).get('X-Caller'),'retained');assert.equal(new Headers(output.headers).get('X-App-URL'),BRAND.homepage);assert.equal(output.method,init.method);
});

test('Classroom keeps provider failures useful without logging response text or credentials',async()=>{
 const {diagnosticArgs}=await import('../continuous/classroom-diagnostics.mjs');
 const args=['sensitive input',Object.assign(new Error('private upstream text'),{statusCode:429,headers:{authorization:'secret'}})];
 for(const tag of ['TTS API','Transcription','ImageGeneration API','VideoGeneration API','SearXNG','LLM'])
  assert.deepEqual(diagnosticArgs(tag,'error',args),['Provider request failed (HTTP 429)']);
 assert.deepEqual(diagnosticArgs('TTS','warn',[{status:'unsafe'}]),['Provider warning']);
 assert.deepEqual(diagnosticArgs('TTS','error',[Object.assign(new Error('private'),{name:'TimeoutError'})]),['Provider request failed (timeout)']);
 assert.equal(diagnosticArgs('Persistence','error',args),args);
 assert.equal(diagnosticArgs('TTS','info',args),args);
 assert.equal(args[1].message,'private upstream text');
});

test('Classroom overlay validates every stock fingerprint and output boundary before writing',async()=>{
 const {prepare}=require('../scripts/prepare-classroom-identity.cjs'),manifest={...require('../lib/native-branding.json'),assets:[]},{hash}=require('../continuous/brand-source.cjs'),{fileURLToPath}=await import('node:url'),root=fileURLToPath(new URL('../../../',import.meta.url)),out=nodePath.join(nodeOs.tmpdir(),'camus-classroom-identity-'+randomUUID());
 const before=manifest.classroomServerModules.map(r=>hash(fsSync.readFileSync(nodePath.join(root,r.file),'utf8')));
 const changed=structuredClone(manifest);changed.classroomServerModules.at(-1).sha256='0'.repeat(64);assert.throws(()=>prepare(out,changed),/Review changed/);assert.equal(fsSync.existsSync(out),false);
 for(const target of [root,nodePath.join(root,'upstream/openmaic'),nodePath.join(root,'.phase0-artifacts')])assert.throws(()=>prepare(target),/fresh isolated/);
 const escaped=structuredClone(manifest);escaped.classroomServerModules[0].file='upstream/openmaic/lib/../next.config.ts';assert.throws(()=>prepare(out,escaped),/escapes the native library/);assert.equal(fsSync.existsSync(out),false);
 const receipt=prepare(out,manifest);assert.equal(receipt.stockFiles,12);assert.equal(receipt.name,BRAND.name);assert.equal(Object.keys(receipt.sourceHashes).length,13);
 assert.match(fsSync.readFileSync(nodePath.join(out,'overlay/lib/logger.ts'),'utf8'),/formatLine\(level, tag, diagnosticArgs\(tag, level, args\)\)/);
 assert.equal(hash(fsSync.readFileSync(nodePath.join(out,'overlay/lib/classroom-diagnostics.mjs'),'utf8')),receipt.overlayHashes['lib/classroom-diagnostics.mjs']);
 assert.throws(()=>prepare(out),/fresh isolated/);
 assert.deepEqual(manifest.classroomServerModules.map(r=>hash(fsSync.readFileSync(nodePath.join(root,r.file),'utf8'))),before);
 assert.deepEqual(receipt.assetAliases,[]);
 const assetEscape=structuredClone(manifest);assetEscape.assets=[{path:'../private.txt',canonical:'icon.svg'}];const another=nodePath.join(nodeOs.tmpdir(),'camus-classroom-identity-'+randomUUID());assert.throws(()=>prepare(another,assetEscape),/escapes the context/);assert.equal(fsSync.existsSync(another),false);
 assert.equal(nodePath.dirname(out),nodePath.resolve(nodeOs.tmpdir()));assert.ok(nodePath.basename(out).startsWith('camus-classroom-identity-'));fsSync.rmSync(out,{recursive:true,force:true});
});

test('Classroom narration prompts use Camus in each bundled locale before interpolation',async()=>{
 const folder=new URL('../../../upstream/openmaic/lib/i18n/locales/',import.meta.url);
 let tested=0;
 for(const file of await readdir(folder)){
  if(!file.endsWith('.json'))continue;
  const raw=await readFile(new URL(file,folder),'utf8');
  const original=JSON.parse(raw);
  const translated=brandMessages(original);
  assert.doesNotMatch(translated.edit.timeline.emptyHint,/\bMAIC\b/i,file);
  assert.match(translated.edit.timeline.emptyHint,/Camus Station/,file);
  if(file==='fr-FR.json')assert.match(translated.edit.timeline.emptyHint,/laissez Camus Station générer/);
  assert.equal((JSON.stringify(translated).match(/\.maic\.zip/g)||[]).length,(raw.match(/\.maic\.zip/g)||[]).length);
  tested++;
 }
 assert.ok(tested>=12);
 assert.equal(brandText('MAIC Agent: `MAIC Agent` {{name}}').replace('{{name}}','MAIC Agent'),'Camus Station: `MAIC Agent` MAIC Agent');
 assert.equal(brandText('MAIC AgentKit and NEXT_PUBLIC_MAIC_EDITOR_ENABLED'),'MAIC AgentKit and NEXT_PUBLIC_MAIC_EDITOR_ENABLED');
});
