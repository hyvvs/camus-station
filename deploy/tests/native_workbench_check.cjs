// Shared evidence helpers for isolated native workbench checks. Never attach to an owner browser.
const fs = require('node:fs'), path = require('node:path'), assert = require('node:assert/strict');
const {createRequire} = require('node:module'), {spawnSync} = require('node:child_process');
const root = path.resolve(__dirname, '../..');
const {chromium} = createRequire(path.join(root, 'upstream/deeptutor/web/package.json'))('playwright');
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
exports.open = async function(name) {
  const fixture = path.resolve(process.argv[2]), host = process.argv[3];
  assert(path.basename(fixture).startsWith('camus-native-setup-check-') && fixture.startsWith(path.join(root, '.phase0-artifacts') + path.sep));
  assert(['shell.localhost', 'localhost'].includes(host));
  const out = path.join(fixture, name); fs.mkdirSync(out);
  const browser = await chromium.launch({headless: true, executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE || path.join(process.env.ProgramFiles || 'C:/Program Files', 'Google/Chrome/Application/chrome.exe')});
  const context = await browser.newContext({viewport: {width:1440,height:900}, acceptDownloads:true});
  const page = await context.newPage(), errors = [], measurements = [], checks = [], base = 'http://' + host + ':18109';
  context.on('page', p => p.on('pageerror', e => errors.push(String(e))));page.on('pageerror', e => errors.push(String(e)));
  let csrf = '';
  async function api(method, endpoint, data) {
    return page.evaluate(async ({method, endpoint, data, csrf}) => {
      const r = await fetch(endpoint, {method, headers: {...(data === undefined ? {} : {'Content-Type':'application/json'}), ...(csrf ? {'X-CSRF-Token':csrf} : {})}, ...(data === undefined ? {} : {body:JSON.stringify(data)})});
      const body = await r.text(); if (!r.ok) throw Error(method + ' ' + endpoint + ' returned ' + r.status + ': ' + body);
      return JSON.parse(body);
    }, {method, endpoint, data, csrf});
  }
  async function goto(route) {
    await page.goto(base + route, {waitUntil:'domcontentloaded'});
    await page.locator('[data-appearance-ready="true"]').first().waitFor({state:'attached',timeout:45000});
    await pause(450);
  }
  async function capture(label) {
    await pause(350); await page.screenshot({path:path.join(out,label+'.png'),scale:'css',animations:'disabled'});
    await require(path.join(root,'apps/shell/scripts/check-home.cjs')).sampleTextBackground(page,out,label);
    const result = spawnSync(path.join(root,'.venv-deeptutor/Scripts/python.exe'),[path.join(root,'apps/shell/scripts/measure-contrast.py'),out,label],{encoding:'utf8'});
    const report = JSON.parse(fs.readFileSync(path.join(out,label+'-contrast-report.json'),'utf8'));
    const geometry = await page.locator('#merge-native-content').evaluate(e => {
      const wide = [...e.querySelectorAll('header,textarea,input,section,aside,[role=dialog],button')].filter(n => {
        const b=n.getBoundingClientRect();let visibleLeft=b.left,visibleRight=b.right;for(let p=n.parentElement;p&&p!==e.parentElement;p=p.parentElement){if(/auto|scroll|hidden|clip/.test(getComputedStyle(p).overflowX)){const clip=p.getBoundingClientRect();visibleLeft=Math.max(visibleLeft,clip.left);visibleRight=Math.min(visibleRight,clip.right);}}return visibleRight>visibleLeft && b.width>0 && b.height>0 && getComputedStyle(n).visibility!=='hidden' && (visibleRight>innerWidth+1 || visibleLeft<0);
      }).map(n=>({tag:n.tagName,text:n.textContent.slice(0,100),className:n.className}));
      return {scrollWidth:e.scrollWidth,clientWidth:e.clientWidth,wide};
    });
    measurements.push({label,textRuns:report.textRuns,minimumRatio:report.minimumRatio,failures:report.failures,geometry});
    fs.writeFileSync(path.join(out,'measurements.private.json'),JSON.stringify(measurements,null,2));
  }
  async function palette(theme,label) {
    await page.getByRole('button',{name:'Appearance',exact:true}).click();
    const a=page.getByRole('dialog',{name:'Appearance',exact:true});await a.getByRole('button',{name:new RegExp('^'+label+' ')}).click();
    await page.waitForFunction(t=>document.documentElement.dataset.desktopTheme===t,theme);
    await a.getByRole('button',{name:'Done',exact:true}).click();await a.waitFor({state:'hidden'});
  }
  function report(extra={}) {
    fs.writeFileSync(path.join(out,'report.private.json'),JSON.stringify({checks,measurements,errors,realModelCalls:false,ownerDesktopInput:false,...extra},null,2));
    assert.deepEqual(errors,[],'No unhandled browser exceptions');
    if (!process.env.NATIVE_UI_BASELINE) assert.equal(measurements.reduce((n,m)=>n+m.failures.length,0),0,'Production contrast passes without lowering the threshold');
    console.log(JSON.stringify({checks:checks.length,captures:measurements.length,contrastFailures:measurements.reduce((n,m)=>n+m.failures.length,0),evidence:path.relative(root,out)}));
  }
  await goto('/');csrf=(await api('GET','/gateway/auth/csrf')).csrfToken;await api('POST','/gateway/workspace/open',{});
  return {root,fixture,out,base,browser,context,page,api,goto,capture,palette,report,checks,errors,measurements,pause};
};
