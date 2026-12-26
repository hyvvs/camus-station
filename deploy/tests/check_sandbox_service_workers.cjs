const assert=require('node:assert/strict'),path=require('node:path'),{createRequire}=require('node:module');
const {chromium}=createRequire(path.resolve(__dirname,'../../upstream/deeptutor/web/package.json'))('playwright');
(async()=>{const browser=await chromium.launch({channel:'chrome',headless:true});
try{for(const guarded of [false,true]){const context=await browser.newContext({serviceWorkers:guarded?'allow':'block'});if(guarded)await context.addInitScript(require('./sandbox-worker-block.cjs'));
await context.route('**/*',route=>route.fulfill({contentType:'text/html',body:'<!doctype html><iframe sandbox="allow-scripts" srcdoc="<p>Opaque learner content</p>"></iframe>'}));
const page=await context.newPage(),errors=[];page.on('pageerror',e=>errors.push(e.message));await page.goto('http://shell.localhost/');await page.frames()[1].waitForLoadState();await page.waitForTimeout(100);
assert.equal(await page.locator('iframe').getAttribute('sandbox'),'allow-scripts');
if(guarded){assert.deepEqual(errors,[]);assert.match(await page.evaluate(async()=>{try{await navigator.serviceWorker.register('/sw.js');return 'unexpected';}catch(e){return e.message;}}),/blocked by test/);assert.equal(await page.frames()[1].evaluate(()=>{try{navigator.serviceWorker;return 'unexpected';}catch(e){return e.name;}}),'SecurityError');}
else assert.ok(errors.some(e=>/serviceWorker.*sandboxed/.test(e)),JSON.stringify(errors));
console.log((guarded?'Guarded blocker':'Original Playwright blocker')+': '+errors.length+' page exceptions; opaque sandbox retained');await context.close();}}
finally{await browser.close();}})().catch(e=>{console.error(e);process.exit(1);});
