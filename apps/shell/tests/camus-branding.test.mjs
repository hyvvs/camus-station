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
