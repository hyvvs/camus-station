import test from 'node:test';
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
import {readFile} from 'node:fs/promises';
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
 const result=require('../scripts/audit-native-branding.cjs').audit();assert.ok(result.replace>=40);assert.ok(result.translation>=70);assert.ok(result.preserve>=20);assert.equal(result.adaptedModules,1);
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
 for(const row of manifest.expressionEdits){const url=new URL('../../../'+row.file,import.meta.url),original=await readFile(url,'utf8'),result=loader.call({resourcePath:fileURLToPath(url)},original);const parsed=ts.createSourceFile(row.file,result,ts.ScriptTarget.Latest,true,ts.ScriptKind.TSX);assert.equal(parsed.parseDiagnostics.length,0,row.file);assert.notEqual(result,original);}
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
