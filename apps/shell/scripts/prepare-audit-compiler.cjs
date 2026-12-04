// Reuse exactly the native lockfile's Apache-2.0 TypeScript compiler for source audits.
// This creates an isolated one-package CI input; it never edits native manifests.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const root=path.resolve(__dirname,'../../..'),target=path.resolve(process.argv[2]);
assert.notEqual(target,root);assert.ok(!target.startsWith(root+path.sep),'Compiler cache must be outside the source checkout');
const native=require(path.join(root,'upstream/deeptutor/web/package-lock.json')).packages['node_modules/typescript'];
assert.ok(native.integrity.startsWith('sha512-'));assert.equal(new URL(native.resolved).hostname,'registry.npmjs.org');
fs.mkdirSync(target,{recursive:true});assert.ok(!fs.existsSync(path.join(target,'package.json')),'Use a fresh compiler cache');
fs.writeFileSync(path.join(target,'package.json'),JSON.stringify({name:'camus-native-ui-audit-compiler',version:'1.0.0',private:true,dependencies:{typescript:native.version}}));
fs.writeFileSync(path.join(target,'package-lock.json'),JSON.stringify({name:'camus-native-ui-audit-compiler',version:'1.0.0',lockfileVersion:3,requires:true,packages:{'':{name:'camus-native-ui-audit-compiler',version:'1.0.0',dependencies:{typescript:native.version}},'node_modules/typescript':native}}));
console.log('Prepared existing native compiler '+native.version+' with original lockfile integrity');
