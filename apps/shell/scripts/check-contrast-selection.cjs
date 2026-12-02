// Real Chromium check of the evidence meter, separate from product acceptance.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),{createRequire}=require('node:module');
const root=path.resolve(__dirname,'../../..'),{chromium}=createRequire(path.join(root,'upstream/deeptutor/web/package.json'))('playwright');
(async()=>{
 const out=fs.mkdtempSync(path.join(root,'.phase0-artifacts/contrast-meter-')),browser=await chromium.launch({channel:'chrome',headless:true});
 try{
  const page=await browser.newPage({viewport:{width:640,height:240}});await page.route('**/*',route=>route.abort());
  await page.setContent('<style>body{background:white;color:#343434;font:16px Arial}::selection{color:#fff;background:#1f5fb3}</style><p id="chosen">Selected text has its own foreground</p><p>Unselected text retains its foreground</p>');
  await page.locator('#chosen').evaluate(el=>{const r=document.createRange();r.selectNodeContents(el);getSelection().removeAllRanges();getSelection().addRange(r);});
  await require('./check-home.cjs').sampleTextBackground(page,out,'selection');
  const rows=JSON.parse(fs.readFileSync(path.join(out,'selection-contrast-runs.json'),'utf8'));
  assert.equal(rows[0].selected,true);assert.equal(rows[0].color,'rgba(255, 255, 255, 1)');assert.equal(rows[1].selected,false);assert.equal(rows[1].color,'rgba(52, 52, 52, 1)');
  console.log('PASS real Chromium contrast meter: selected/unselected foregrounds distinguished and selected glyphs masked; '+path.relative(root,out));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
