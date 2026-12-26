// Capture real production pages through Caddy. No mock data or browser route
// substitution. Supply credentials via environment, never command-line args.
const path = require('node:path');
const fs = require('node:fs');
const { createRequire } = require('node:module');
const repo = path.resolve(__dirname, '../../..');
const upstreamRequire = createRequire(path.join(repo, 'upstream/deeptutor/web/package.json'));
const { chromium } = upstreamRequire('playwright');

(async () => {
  const origin = process.env.SHELL_CAPTURE_ORIGIN;
  if (!origin || !/^http:\/\/shell\.localhost:\d+$/.test(origin)) {
    throw new Error('Set SHELL_CAPTURE_ORIGIN to the running local Caddy shell.');
  }
  const out = path.join(repo, '.phase0-artifacts', 'phase1-screenshots');
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
    await page.goto(origin + '/', { waitUntil: 'networkidle' });
    const username = process.env.SHELL_CAPTURE_USERNAME;
    const password = process.env.SHELL_CAPTURE_PASSWORD;
    if (username && password) {
      await page.goto(origin + '/sign-in', { waitUntil: 'networkidle' });
      await page.getByLabel('Username').fill(username);
      await page.getByLabel('Password').fill(password);
      await page.getByRole('button', { name: 'Sign in', exact: true }).click();
      await page.waitForURL(origin + '/', { timeout: 30000 });
      await page.getByRole('button', { name: 'Sign out' }).waitFor();
    }
    await page.getByRole('heading', { name: /^(Good (morning|afternoon|evening)|Welcome back)(, |$)/ }).waitFor();
    await page.screenshot({ path: path.join(out, 'home-1440x900.png'), animations: 'disabled' });
    console.log('Captured production home 1440x900.');
    await page.goto(origin + '/skill-chat', { waitUntil: 'networkidle' });
    await page.getByRole('heading', { name: 'Socratic tutor', exact: true }).waitFor();
    if (username && password) {
      await page.getByRole('button', { name: 'Start Socratic chat' }).click();
      await page.getByText('Skill active', { exact: true }).waitFor({ timeout: 45000 });
      await page.getByRole('textbox', { name: 'Your message' }).waitFor();
      // Do not generate or insert an example response. Screenshot an actual
      // saved skill chat; real model verification requires the owner's choice.
      await page.reload({ waitUntil: 'networkidle' });
      await page.getByText('Skill active', { exact: true }).waitFor();
    } else {
      await page.getByRole('link', { name: 'Sign in to begin' }).waitFor();
    }
    await page.screenshot({ path: path.join(out, 'skill-chat-1440x900.png'), animations: 'disabled' });
    console.log('Captured production skill-chat 1440x900 (' + (username && password ? 'real saved skill binding, before first model reply' : 'signed-out view') + ').');
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error.message); process.exitCode = 1; });
