import test from 'node:test';
import assert from 'node:assert/strict';
import {isStoppedTurn} from '../lib/native-turn-state.mjs';

test('native cancellation is recognized on both original terminal event shapes',()=>{
 for(const type of ['done','error'])assert.equal(isStoppedTurn([{type,metadata:{status:'cancelled'}}],false),true);
});
test('an active stream never inherits a terminal presentation',()=>{
 assert.equal(isStoppedTurn([{type:'done',metadata:{status:'cancelled'}}],true),false);
});
test('success, failure and empty events keep their original native presentation',()=>{
 for(const events of [[],[{type:'done',metadata:{status:'completed'}}],[{type:'error',metadata:{status:'failed'}}],[{type:'error'}]])assert.equal(isStoppedTurn(events,false),false);
});
test('learner content and non-terminal metadata cannot produce cancellation',()=>{
 for(const event of [{type:'content',content:'Stopped cancelled'},{type:'content',metadata:{status:'cancelled'}}])assert.equal(isStoppedTurn([event],false),false);
});
