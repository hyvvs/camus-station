// Real Chromium, actual production routes and callback JS. Test-only credentials
// enter via the parent process environment; never print request payloads or URLs
// carrying authorization fragments.
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const { createRequire } = require('node:module');
const repo = path.resolve(__dirname, '../..');
const { chromium } = createRequire(path.join(repo, 'upstream/deeptutor/web/package.json'))('playwright');

const port = 18105;
const shell = 'http://shell.localhost:' + port;
const tutor = 'http://tutor.localhost:' + port;
const classroom = 'http://classroom.localhost:' + port;
const origins = new Set([shell, tutor, classroom]);
const out = process.env.COMBINED_ARTIFACTS;
const username = process.env.OWNER_SMOKE_USERNAME;
const password = process.env.NATIVE_TEST_PASSWORD;
let stage = 'initialization';

async function main() {
  assert.ok(out && username?.startsWith('synthetic-') && password?.length >= 12);
  assert.ok(fs.statSync(out).isDirectory());
  const log=console.log;
  console.log=(...items)=>{const line=items.map(String).join(" ").replaceAll(password,"<redacted>").replaceAll(username,"<synthetic-owner>");fs.appendFileSync(path.join(out,"browser-progress.log"),line+"\n");log(line);};
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  try {
    const context = await browser.newContext({
      viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1,
      // Playwright's built-in blocker dereferences serviceWorker in opaque frames.
      // The guarded equivalent below preserves blocking without a sandbox error.
      serviceWorkers: (['classroom','reading'].includes(process.env.UI_BRANDING_AUDIT) || process.env.UI_CLASSROOM_CHECKS === '1') ? 'allow' : 'block',
    });
    if (['classroom','reading'].includes(process.env.UI_BRANDING_AUDIT) || process.env.UI_CLASSROOM_CHECKS === '1')
      await context.addInitScript(require('./sandbox-worker-block.cjs'));
    // No unrelated network traffic from the test browser. Local requests use
    // the actual Caddy and upstream services, with no response substitution.
    await context.route('**/*', route => {
      const url = new URL(route.request().url());
      return origins.has(url.origin) ? route.continue() : route.abort();
    });
    const page = await context.newPage();
    page.on("pageerror",e=>console.error("Browser exception: "+e.name+" "+e.message.replaceAll(password,"<redacted>").replaceAll(username,"<synthetic-owner>").slice(0,180)));
    page.setDefaultTimeout(30000);
    const probePage = await context.newPage();
    const checkStatus = async (url, expected) => {
      // Node's HTTP client does not consistently resolve subdomains of
      // .localhost on Windows. Chromium does, and shares this context's jar.
      const response = await probePage.goto(url, { waitUntil: 'domcontentloaded' });
      assert.equal(response.status(), expected);
      return response;
    };
    const save = async name => {
      const target = path.join(out, name);
      const image = await page.screenshot({ animations: 'disabled' });
      // Exclusive write: even a repeated invocation cannot overwrite evidence.
      fs.writeFileSync(target, image, { flag: 'wx' });
    };
    stage = 'signed-out access';
    await checkStatus(tutor + '/chat', 401);
    await checkStatus(classroom + '/', 401);
    await checkStatus(classroom + '/api/stages', 401);
    console.log('PASS unauthenticated tutor page, classroom page and stages API: 401');
    if(process.env.NATIVE_CHAT_UI_CHECKS==='1'){
      const opened=await page.evaluate(url=>new Promise(resolve=>{const socket=new WebSocket(url);const timer=setTimeout(()=>{socket.close();resolve(false);},2000);socket.onopen=()=>{clearTimeout(timer);socket.close();resolve(true);};socket.onclose=()=>{clearTimeout(timer);resolve(false);};}),tutor.replace(/^http/,'ws')+'/ws');
      assert.equal(opened,false);console.log('PASS unauthenticated native WebSocket upgrade denied before reaching the runtime');
    }


    stage = 'shell login';
    if(process.env.DIRECT_WORKSPACE_UI_CHECKS==='1'){
      await page.goto(shell+'/',{waitUntil:'domcontentloaded'});
      await page.getByRole('link',{name:'AI settings',exact:true}).waitFor();
      assert.equal(await page.getByLabel('Username',{exact:true}).count(),0);
      await page.goto(shell+'/sign-in',{waitUntil:'domcontentloaded'});
      await page.waitForURL(shell+'/');
      assert.equal(await page.getByLabel('Password',{exact:true}).count(),0);
      console.log('PASS direct personal workspace: no username/password, legacy entry opens Home');
    }else{
    stage = 'shell login';
    await page.goto(shell + '/sign-in', { waitUntil: 'domcontentloaded' });
    if(process.env.BRANDING_UI_CHECKS==='1'){await page.locator('.sign-in-form[data-login-ready="true"]').waitFor();assert.equal(await page.title(),require('../../apps/shell/lib/brand.json').name);await save('brand-sign-in-1440x900.png');}
    await page.getByLabel('Username').fill(username);
    await page.getByLabel('Password').fill(password);
    stage = 'shell login POST';
    const [loginResponse] = await Promise.all([page.waitForResponse(r =>
      r.url() === shell + '/gateway/auth/login' && r.request().method() === 'POST'),
      page.getByRole('button', { name: 'Sign in', exact: true }).click()]).catch(async e=>{ await page.locator('.sign-in-form input[type=password]').fill(''); await save('login-failure.png'); throw e; });
    assert.equal(loginResponse.status(), 200);
    // The login UI immediately navigates; reading the old document's response
    // body can race Chromium's navigation. Verify the durable session instead.
    }
    stage = 'shell login session';
    await page.waitForURL(shell + '/');
    if(process.env.DIRECT_WORKSPACE_UI_CHECKS==='1')await page.getByRole('link',{name:'AI settings',exact:true}).waitFor();else await page.getByRole('button', { name: 'Sign out' }).waitFor();
    const info = await (await checkStatus(shell + '/gateway/auth/session', 200)).json();
    assert.equal(info.authenticated, true);
    assert.equal(info.nativeDeeptutorCredentialProvisioned, true);
    assert.equal(info.ownerId, 'combined-synthetic-owner-01');
    await checkStatus(tutor + '/chat', 401);
    await checkStatus(classroom + '/api/stages', 401);
    console.log('PASS shell session with real native credential; host-specific sessions absent before SSO');

    if(process.env.SKILL_LIBRARY_API_ONLY==='1'){
      assert.equal(process.env.SKILL_LIBRARY_CHECKS,'1');stage='native skill library';
      await require('../../apps/shell/scripts/check-skill-library.cjs').exerciseSkillLibrary({page,out});
      await context.close();return;
    }

    if(process.env.CONTINUOUS_FRONTEND_CHECKS==='1'){
      stage='continuous native frontend';
      await require('../../apps/shell/scripts/check-continuous-frontend.cjs').exerciseContinuousFrontend(page,{shell,tutor,classroom},out).catch(async error=>{
        await save('continuous-failure.png');
        fs.writeFileSync(path.join(out,'continuous-failure-text.private.txt'),await page.locator('body').innerText());
        const uiLine=String(error.stack).match(/check-ui-coherence\.cjs:(\d+:\d+)/);if(uiLine){console.error('UI coherence location: '+uiLine[1]);fs.writeFileSync(path.join(out,'coherence-failure.private.txt'),String(error.stack));}
        console.error('Continuous check location: '+(String(error.stack).match(/check-continuous-frontend\.cjs:(\d+:\d+)/)||[])[1]);
        console.error('Continuous state: '+JSON.stringify(await page.evaluate(()=>({engine:document.documentElement.dataset.mergeNative,home:!!document.querySelector('[data-chats-loaded]'),headers:document.querySelectorAll('.desktop-header').length,main:document.querySelector('main')?.getAttribute('class'),inert:document.body.inert}))));
        throw error;
      });
      await context.close();return;
    }

    async function navigate(target, destination, link) {
      const callback = page.waitForResponse(r => {
        const u = new URL(r.url());
        return u.origin === target && u.pathname === '/gateway/auth/sso/callback';
      });
      const consume = page.waitForResponse(r =>
        r.url() === target + '/gateway/auth/sso/consume' && r.request().method() === 'POST');
      const finalPage = page.waitForResponse(r =>
        r.url() === target + destination && r.request().isNavigationRequest());
      await link.click();
      const landing = await callback;
      assert.equal(landing.status(), 200);
      assert.match(landing.headers()['content-security-policy'] || '', /script-src 'nonce-/);
      const consumed = await consume;
      assert.equal(consumed.status(), 200);
      assert.equal((await finalPage).status(), 200);
      await page.waitForURL(target + destination);
      await page.waitForLoadState('domcontentloaded');
      const replay = await page.evaluate(async data => (await fetch('/gateway/auth/sso/consume', {
        method: 'POST', credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data),
      })).status, consumed.request().postDataJSON());
      assert.equal(replay, 403);
      assert.equal(new URL(page.url()).hash, '');
      // The upstream chat can add its own session-id query after hydration.
      // Verify that SSO credentials, specifically, never remain in its URL.
      const current = new URL(page.url());
      assert.equal(current.pathname, destination);
      assert.ok(!current.searchParams.has('code') && !current.searchParams.has('state'));
    }

    stage = 'tutor browser callback and native status';
    await navigate(tutor, '/chat', page.getByRole('link', { name: /Open tutor/ }));
    const status = await (await checkStatus(tutor + '/api/auth/status', 200)).json();
    assert.equal(status.enabled, true);
    assert.equal(status.authenticated, true);
    assert.equal(status.is_admin, true);
    assert.equal(status.username, username);
    const tutorCookies = await context.cookies(tutor);
    const native = tutorCookies.find(c => c.name === 'dt_token');
    assert.ok(native && native.httpOnly && native.domain === 'tutor.localhost');
    assert.ok(!(await context.cookies(shell)).some(c => c.name === 'dt_token'));
    assert.ok(!(await context.cookies(classroom)).some(c => c.name === 'dt_token'));
    await checkStatus(tutor + '/health/ready', 200);
    await page.locator('textarea').first().waitFor({ state: 'visible', timeout: 45000 });
    await save('combined-tutor-1440x900.png');
    console.log('PASS Chromium tutor callback/consume, /chat HTTP 200, real native admin status, host-bound HttpOnly dt_token, replay 403');

    stage = 'classroom browser callback and native stages';
    await page.goto(shell + '/', { waitUntil: 'domcontentloaded' });
    if(process.env.DIRECT_WORKSPACE_UI_CHECKS==='1')await page.getByRole('link',{name:'AI settings',exact:true}).waitFor();else await page.getByRole('button', { name: 'Sign out' }).waitFor();
    await navigate(classroom, '/', page.getByRole('link', { name: /Open classroom/ }));
    const stages = await (await checkStatus(classroom + '/api/stages', 200)).json();
    assert.deepEqual(stages.stages, []);
    const forged = await page.evaluate(async () => {
      const response = await fetch('/api/stages', {
        headers: { Authorization: 'Bearer synthetic.browser.forgery' },
      });
      return { status: response.status, body: await response.json() };
    });
    assert.equal(forged.status, 200);
    assert.deepEqual(forged.body.stages, []);
    await page.getByText(/No courses yet/).waitFor({ state: 'visible', timeout: 45000 });
    await save('combined-classroom-1440x900.png');
    console.log('PASS Chromium classroom callback/consume, native home HTTP 200, signed-owner stages 200/empty, forged header stripped, replay 403');

    stage = 'both sessions concurrently authorized';
    await checkStatus(tutor + '/api/auth/status', 200);
    await checkStatus(classroom + '/api/stages', 200);
    console.log('PASS both native upstream sessions work in the same browser context');
    if(process.env.DIRECT_WORKSPACE_UI_CHECKS==='1'){
      stage='foundation routes and warm navigation';
      await require('../../apps/shell/scripts/check-foundation-navigation.cjs').exerciseFoundationNavigation(page,{shell,tutor,classroom},out);
    }


    if (process.env.HOME_UI_CHECKS === '1') {
      stage = 'glass Home interaction acceptance';
      await require('../../apps/shell/scripts/check-home.cjs').exerciseHome(page, shell, out).catch(async error => {
        const location = String(error.stack).match(/check-home\.cjs:(\d+:\d+)/);
        if (location) console.error('Home check location: ' + location[1]);
        await save('home-failure.png');
        throw error;
      });
    }

    if(process.env.BRANDING_UI_CHECKS==='1'){
      stage='Camus identity acceptance';
      await require('../../apps/shell/scripts/check-brand.cjs').exerciseBrand(page,{shell,tutor,classroom},out).catch(async error=>{const line=String(error.stack).match(/check-brand\.cjs:(\d+:\d+)/);if(line)console.error('Brand check location: '+line[1]);console.error(String(error.message).split('\n')[0].slice(0,140));await save('brand-failure.png');throw error;});
    } else if (process.env.APPEARANCE_UI_ONLY === '1') {
      stage = 'canonical appearance acceptance';
      await require('../../apps/shell/scripts/check-appearance.cjs').exerciseAppearance(page, { shell, tutor, classroom }, out).catch(async error=>{const a=String(error.stack).match(/check-appearance\.cjs:(\d+:\d+)/);if(a)console.error('Appearance check location: '+a[1]);if(typeof error.actual==='string' && /^(rgb\(|#|light|dark)/.test(error.actual))console.error('Appearance actual='+error.actual+', expected='+error.expected);await save('appearance-failure.png');throw error;});
    } else if (process.env.DESKTOP_UI_CHECKS === '1' && process.env.CONNECTIONS_UI_CHECKS !== '1') {
      stage = 'shared native desktop acceptance';
      await require('../../apps/shell/scripts/check-desktop.cjs').exerciseDesktop(page, { shell, tutor, classroom }, out).catch(async error => {
        const location = String(error.stack).match(/check-desktop\.cjs:(\d+:\d+)/);
        if (location) console.error('Desktop check location: ' + location[1]);
        const a=String(error.stack).match(/check-appearance\.cjs:(\d+:\d+)/); if(a)console.error('Appearance check location: '+a[1]);
        if(a && typeof error.actual === 'string' && /^(rgb\(|#|light|dark)/.test(error.actual))console.error('Appearance actual='+error.actual+', expected='+error.expected);
        await save('desktop-failure.png');
        throw error;
      });
    }
    if(process.env.CONNECTIONS_UI_CHECKS==='1'){
      stage='canonical Connections acceptance';
      await require('../../apps/shell/scripts/check-connections.cjs').exerciseConnections(page,{shell,tutor,classroom},out).catch(async error=>{const line=String(error.stack).match(/check-connections\.cjs:(\d+:\d+)/);if(line)console.error('Connections check location: '+line[1]);if(typeof error.actual==='number')console.error('actual='+error.actual+', expected='+error.expected);await save('connections-failure.png');throw error;});
    }
    if(process.env.SETTINGS_UI_CHECKS==='1'){
      stage='unified Settings acceptance';
      await require('../../apps/shell/scripts/check-settings.cjs').exerciseSettings(page,{shell,tutor,classroom},out).catch(async error=>{const line=String(error.stack).match(/check-settings\.cjs:(\d+:\d+)/);if(line)console.error('Settings check location: '+line[1]);await save('settings-failure.png');throw error;});
    }
    if(process.env.DIRECT_WORKSPACE_UI_CHECKS==='1'){
      stage='direct workspace boundaries';
      for(const origin of [shell,tutor,classroom])await checkStatus(origin+'/internal/camus/workspace-session',404);
      await page.goto(shell+'/',{waitUntil:'domcontentloaded'});
      const denied=await page.evaluate(async()=>({login:(await fetch('/gateway/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'})).status,logout:(await fetch('/gateway/auth/logout',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'})).status}));
      assert.equal(denied.login,409);assert.equal(denied.logout,409);
      assert.equal(await page.getByRole('button',{name:'Sign out',exact:true}).count(),0);
      await page.reload({waitUntil:'domcontentloaded'});await page.getByRole('link',{name:'AI settings',exact:true}).waitFor();
      console.log('PASS direct workspace persists across reload; local account endpoints disabled; private native session route denied on every public host');
    }else{
    stage = 'shell logout revokes both edge sessions';
    await page.goto(shell + '/', { waitUntil: 'domcontentloaded' });
    const logout = page.waitForResponse(r =>
      r.url() === shell + '/gateway/auth/logout' && r.request().method() === 'POST');
    await page.getByRole('button', { name: 'Sign out' }).click();
    assert.equal((await logout).status(), 200);
    await page.locator('.account').getByRole('link', { name: 'Sign in', exact: true }).waitFor();
    assert.equal((await (await checkStatus(shell + '/gateway/auth/session', 200)).json()).authenticated, false);
    await checkStatus(tutor + '/api/auth/status', 401);
    await checkStatus(classroom + '/api/stages', 401);
    assert.equal((await page.goto(tutor + '/chat')).status(), 401);
    assert.equal((await page.goto(classroom + '/')).status(), 401);
    console.log('PASS shell UI logout: signed-out session; both native page and API requests 401 with same browser cookies');
    }
    await context.close();
  } finally {
    await browser.close();
  }
}
main().catch(error => {
  // Playwright errors can include callback URLs or credential values; print
  // only stage and error type, plus an assertion's safe expected/actual status.
  console.error('FAIL Chromium acceptance at ' + stage + ': ' + error.name);
  const location = String(error.stack || '').match(/check_combined_native_sso\.cjs:(\d+:\d+)/);
  if (location) console.error('Assertion location: ' + location[1]);
  const diagnostic = String(error.message || '').split('\n')[0];
  // Only print transport/error category, not paths, redirect state or secrets.
  const safe = diagnostic.match(/(?:net::ERR_[A-Z_]+|Protocol error|No resource with given identifier|Timeout \d+ms exceeded|Target page, context or browser has been closed|Execution context was destroyed|Navigation interrupted|ECONNREFUSED|ENOTFOUND)/);
  if (safe) console.error('Browser error category: ' + safe[0]);
  if (typeof error.actual === 'number' && typeof error.expected === 'number') {
    console.error('actual=' + error.actual + ', expected=' + error.expected);
  }
  process.exitCode = 1;
});
