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
  await page.setContent('<style>body{background:#eee;color:#222;font:16px Arial}.clipped{height:0;overflow:hidden}.tile{color:#25415a;background:currentColor;padding:20px}.tile span{color:white}</style><div class="clipped">Hidden heading</div><div class="tile"><span>Visible currentColor tile</span></div>');
  await require('./check-home.cjs').sampleTextBackground(page,out,'painted');
  const painted=JSON.parse(fs.readFileSync(path.join(out,'painted-contrast-runs.json'),'utf8'));assert.deepEqual(painted.map(r=>r.text),['Visible currentColor tile']);
  const masked=await createRequire(path.join(root,'apps/shell/package.json'))('sharp')(path.join(out,'painted-contrast-background.png')).raw().toBuffer({resolveWithObject:true});const at=(30*masked.info.width+30)*masked.info.channels;assert.deepEqual([...masked.data.subarray(at,at+3)],[37,65,90]);
  await page.setContent('<style>body{background:white;color:white;font:16px Arial}[role=dialog]{position:fixed;inset:30px;background:#223344;color:white;padding:20px}</style><p>Occluded background</p><div role="dialog" aria-modal="true">Visible modal</div>');
  await require('./check-home.cjs').sampleTextBackground(page,out,'modal');const modal=JSON.parse(fs.readFileSync(path.join(out,'modal-contrast-runs.json'),'utf8'));assert.deepEqual(modal.map(r=>r.text),['Visible modal']);
  await page.setContent('<style>body{background:#fff;color:#222;font:16px Arial}</style><details><summary>Visible summary</summary><p>Closed detail content</p></details>');
  await require('./check-home.cjs').sampleTextBackground(page,out,'details');const details=JSON.parse(fs.readFileSync(path.join(out,'details-contrast-runs.json'),'utf8'));assert.deepEqual(details.map(r=>r.text),['Visible summary']);
  await page.setContent('<style>body{background:white;color:white;font:16px Arial}[role=dialog]{position:fixed;inset:30px;background:#223344;color:white;padding:20px}</style><p>Covered native background</p><div role="dialog" data-state="open">Visible native modal</div>');
  await require('./check-home.cjs').sampleTextBackground(page,out,'native-modal');const nativeModal=JSON.parse(fs.readFileSync(path.join(out,'native-modal-contrast-runs.json'),'utf8'));assert.deepEqual(nativeModal.map(r=>r.text),['Visible native modal']);
  await page.setContent('<style>body{background:#000;color:#fff;font:16px Arial}.clip{display:block;width:170px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;background:#fff;color:#222}</style><span class="clip">A clipped description stays readable</span>');
  await require('./check-home.cjs').sampleTextBackground(page,out,'partial-clip');const clipped=JSON.parse(fs.readFileSync(path.join(out,'partial-clip-contrast-runs.json'),'utf8'));assert.equal(clipped.length,1);const clip=await page.locator('.clip').boundingBox();assert.ok(clipped[0].rects.every(r=>r.x>=clip.x&&r.x+r.width<=clip.x+clip.width+.1),'Every measured pixel must lie within the actual overflow clip');
  await page.setContent('<style>body{background:#000;font:16px Arial}.clip{width:170px;overflow:hidden;white-space:nowrap;background:#fff;color:#bbb}</style><div class="clip">Actual low contrast inside the clip</div>');
  await require('./check-home.cjs').sampleTextBackground(page,out,'low-contrast-clip');const python=process.env.PYTHON||(process.platform==='win32'?path.join(root,'.venv-deeptutor/Scripts/python.exe'):'python3');const measured=require('node:child_process').spawnSync(python,[path.join(root,'apps/shell/scripts/measure-contrast.py'),out,'low-contrast-clip'],{encoding:'utf8'});assert.equal(measured.status,1,'Real visible low contrast must still fail');const bad=JSON.parse(fs.readFileSync(path.join(out,'low-contrast-clip-contrast-report.json'),'utf8'));assert.ok(bad.failures.length>0&&bad.failures.every(r=>r.required===4.5));
  await page.setContent('<style>body{background:white;color:#222;font:16px Arial}.inline{display:inline;overflow:hidden}</style><span class="inline">Visible inline text is not an overflow viewport</span>');await require('./check-home.cjs').sampleTextBackground(page,out,'inline');const inline=JSON.parse(fs.readFileSync(path.join(out,'inline-contrast-runs.json'),'utf8'));assert.deepEqual(inline.map(r=>r.text),['Visible inline text is not an overflow viewport']);
  console.log('PASS real Chromium contrast meter: selected/unselected foregrounds distinguished and selected glyphs masked; '+path.relative(root,out));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
