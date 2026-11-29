const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { chromium } = require(path.resolve('upstream/deeptutor/web/node_modules/playwright'));

(async () => {
  const root = path.resolve('.phase0-artifacts/skills-hub');
  const html = fs.readFileSync(path.join(root, 'outputs/page.html'), 'utf8');
  const browser = await chromium.launch({
    executablePath: path.join(process.env.LOCALAPPDATA, 'ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-win64/chrome-headless-shell.exe'),
    chromiumSandbox: true,
    headless: true
  });
  try {
    const ctx = await browser.newContext({ offline: true, serviceWorkers: 'block', viewport: { width: 1200, height: 850 } });
    const requests = [];
    await ctx.route('**/*', route => { requests.push(route.request().url()); return route.abort(); });
    const page = await ctx.newPage();
    await page.setContent('<iframe title="Skill output" sandbox="allow-scripts" style="width:1180px;height:820px;border:0"></iframe>');
    const restrictive = '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src \'unsafe-inline\'; style-src \'unsafe-inline\'; img-src data:; font-src data:; media-src data:; connect-src \'none\'; form-action \'none\'; base-uri \'none\'; frame-src \'none\'">';
    await page.locator('iframe').evaluate((el, src) => { el.srcdoc = src; }, html.replace(/<head>/i, '<head>' + restrictive));
    const frame = page.frameLocator('iframe');
    await frame.locator('h1').waitFor({ state: 'visible', timeout: 10000 });
    const title = await frame.locator('h1').innerText();
    assert.equal(title.trim(), 'Offline skills smoke');
    const diagrams = frame.locator('figure.am-flow svg[aria-label="Flowchart: Draft, Runner, Page"]');
    const svg = await diagrams.count();
    assert.ok(svg >= 1, 'Expected the generated flowchart');
    assert.ok(await diagrams.first().isVisible(), 'Expected a visible flowchart');
    const isolation = await frame.locator('body').evaluate(async () => {
      let parentBlocked = false, networkBlocked = false;
      try { void parent.document.title; } catch (err) { parentBlocked = err.name === 'SecurityError'; }
      try { await fetch('https://example.invalid/skill-probe'); } catch (_) { networkBlocked = true; }
      return { origin: self.origin, parentBlocked, networkBlocked };
    });
    assert.equal(isolation.origin, 'null');
    assert.equal(isolation.parentBlocked, true);
    assert.equal(isolation.networkBlocked, true);
    console.log(JSON.stringify({ chromium: browser.version(), title, svg, sandbox: await page.locator('iframe').getAttribute('sandbox'), isolation, blockedRequests: requests.length }));
    await page.screenshot({ path: path.join(root, 'iframe-probe.png') });
  } finally {
    await browser.close();
  }
})().catch(err => { console.error(err); process.exitCode = 1; });
