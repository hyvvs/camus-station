import test from 'node:test';
import assert from 'node:assert/strict';
import wait from '../scripts/native-state-wait.cjs';
const {waitForNativeState} = wait;

test('native state polling awaits false asynchronous results until a real saved result', async () => {
 let reads = 0;
 const page = {evaluate: async (predicate, argument) => predicate(argument)};
 await waitForNativeState(page, async minimum => ++reads >= minimum, 3, {interval: 1});
 assert.equal(reads, 3);
});
test('a permanently false asynchronous native state is never accepted', async () => {
 const page = {evaluate: async predicate => predicate()};
 await assert.rejects(waitForNativeState(page, async () => false, undefined, {timeout: 5, interval: 1}), /Timed out/);
});
test('a native read failure is exposed instead of accepted or silently retried', async () => {
 const page = {evaluate: async () => {throw Error('Native read failed');}};
 await assert.rejects(waitForNativeState(page, async () => true), /Native read failed/);
});

// Regression for the observed false-positive Promise predicate, across our verifiers.
import {readFileSync, readdirSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
test('native UI verifiers do not pass async predicates to synchronous browser polling', () => {
 const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
 const offenders=[];
 for(const folder of ['apps/shell/scripts','deploy/tests']) for(const name of readdirSync(path.join(root,folder))){
  if(!/\.(?:cjs|mjs)$/.test(name))continue;
  if(/\.waitForFunction\(\s*async\b/.test(readFileSync(path.join(root,folder,name),'utf8')))offenders.push(folder+'/'+name);
 }
 assert.deepEqual(offenders,[]);
});
