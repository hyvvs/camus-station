const {waitForNativeState} = require('../../apps/shell/scripts/native-state-wait.cjs');
// Actual native CoWriter import, Notebook insertion and conflict/review recovery.
// This profile runs only in the disposable, no-egress native setup fixture.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {createRequire} = require('node:module');
const {spawnSync} = require('node:child_process');
const root = path.resolve(__dirname, '../..');
const {chromium} = createRequire(path.join(root, 'upstream/deeptutor/web/package.json'))('playwright');
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));

(async () => {
  const fixture = path.resolve(process.argv[2]), host = process.argv[3];
  assert(path.basename(fixture).startsWith('camus-native-setup-check-'));
  assert(fixture.startsWith(path.join(root, '.phase0-artifacts') + path.sep));
  assert(['shell.localhost', 'localhost'].includes(host));
  const out = path.join(fixture, 'cowriter-recovery-ui');
  fs.mkdirSync(out);
  const base = `http://${host}:18109`, checks = [], measurements = [], errors = [];
  const browser = await chromium.launch({headless: true, executablePath:
    process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE || path.join(process.env.ProgramFiles || 'C:/Program Files', 'Google/Chrome/Application/chrome.exe')});
  const context = await browser.newContext({viewport: {width: 1440, height: 900}, acceptDownloads: true});
  const page = await context.newPage();
  page.on('pageerror', error => errors.push(String(error)));
  let csrf = '', notebookId = '';
  const created = new Set();
  const docPath = id => `/native/tutor/api/documents/${id}`;
  async function api(method, endpoint, data) {
    return page.evaluate(async ({method, endpoint, data, csrf}) => {
      const response = await fetch(endpoint, {method, cache: 'no-store', headers: {
        ...(data === undefined ? {} : {'Content-Type': 'application/json'}),
        ...(csrf ? {'X-CSRF-Token': csrf} : {})},
        ...(data === undefined ? {} : {body: JSON.stringify(data)})});
      const body = await response.text();
      if (!response.ok) throw Error(`${method} ${endpoint}: ${response.status}`);
      return JSON.parse(body);
    }, {method, endpoint, data, csrf});
  }
  async function goto(route, target = page) {
    await target.goto(base + route, {waitUntil: 'domcontentloaded'});
    await target.locator('[data-appearance-ready="true"]').first().waitFor({state: 'attached', timeout: 45000});
  }
  async function editorReady(target = page) {
    await target.getByRole('textbox', {name: 'Page title', exact: true}).waitFor();
    await target.locator('.dt-note-workspace [contenteditable=true]').first().waitFor();
    await pause(1100);
  }
  async function capture(label) {
    await pause(400);
    await page.screenshot({path: path.join(out, label + '.png'), scale: 'css', animations: 'disabled'});
    const nodes = page.locator('[contenteditable=true]');
    const values = await nodes.evaluateAll(rows => rows.map(e => e.getAttribute('spellcheck')));
    await nodes.evaluateAll(rows => rows.forEach(e => e.setAttribute('spellcheck', 'false')));
    try {
      await require(path.join(root, 'apps/shell/scripts/check-home.cjs')).sampleTextBackground(page, out, label);
    } finally {
      await nodes.evaluateAll((rows, original) => rows.forEach((e, i) => original[i] === null ? e.removeAttribute('spellcheck') : e.setAttribute('spellcheck', original[i])), values);
    }
    spawnSync(path.join(root, '.venv-deeptutor/Scripts/python.exe'),
      [path.join(root, 'apps/shell/scripts/measure-contrast.py'), out, label], {encoding: 'utf8'});
    const report = JSON.parse(fs.readFileSync(path.join(out, label + '-contrast-report.json'), 'utf8'));
    measurements.push({label, textRuns: report.textRuns, minimumRatio: report.minimumRatio, failures: report.failures});
    fs.writeFileSync(path.join(out, 'measurements.private.json'), JSON.stringify(measurements, null, 2));
  }
  async function more(name) {
    await page.getByRole('button', {name: 'More page actions', exact: true}).click();
    await page.getByRole('menu').last().getByRole('menuitem', {name, exact: true}).click();
  }
  async function importFile(filename) {
    const ready = page.waitForEvent('filechooser');
    await page.getByRole('button', {name: 'Import Word', exact: true}).first().click();
    await (await ready).setFiles(filename);
  }
  try {
    await goto('/');
    csrf = (await api('GET', '/gateway/auth/csrf')).csrfToken;
    await api('POST', '/gateway/workspace/open', {});
    const source = '# Careful reading\n\nLearner-authored DeepTutor wording and an original source remain.\n\n[Original source](https://example.test/evidence)';
    const parent = await api('POST', '/native/tutor/api/documents', {title: 'Sources for a careful reading', content: source});
    created.add(parent.id);
    // Export through the actual native Word converter, then use its UI importer.
    const bytes = await page.evaluate(async ({csrf, source}) => {
      const response = await fetch('/native/tutor/api/documents/export/docx', {method: 'POST', headers: {'Content-Type': 'application/json', 'X-CSRF-Token': csrf}, body: JSON.stringify({title: 'Imported Camus reading', content: source})});
      if (!response.ok) throw Error(`Native Word export: ${response.status}`);
      return Array.from(new Uint8Array(await response.arrayBuffer()));
    }, {csrf, source});
    const word = path.join(out, 'Imported Camus reading.docx');
    fs.writeFileSync(word, Buffer.from(bytes));
    const invalid = path.join(out, 'Invalid document.docx');
    fs.writeFileSync(invalid, 'This is a synthetic invalid Word document.');
    await goto('/co-writer');
    await importFile(invalid);
    await page.locator('#merge-native-content [role=alert]').waitFor();
    assert(!(await page.locator('#merge-native-content [role=alert]').innerText()).startsWith('Request failed'), 'Word import shows the actionable detail without its raw JSON wrapper');
    await capture('word-import-error-1440');
    assert.equal((await api('GET', '/native/tutor/api/documents')).documents.length, 1);
    await page.setViewportSize({width: 320, height: 640});
    await capture('word-import-error-320');
    const importUrl = base + '/native/tutor/api/documents/import/docx**';
    const temporaryImportFailure = route => route.fulfill({status: 503, contentType: 'text/plain', body: 'Temporary Word import outage; retry the same file.'});
    await page.route(importUrl, temporaryImportFailure);
    await importFile(word);
    await page.locator('#merge-native-content [role=alert]').filter({hasText: 'Temporary Word import outage'}).waitFor();
    assert((await page.locator('#merge-native-content [role=alert]').innerText()).includes('Request failed (503): Temporary Word import outage'));
    await capture('word-import-temporary-error-320');
    await page.unroute(importUrl, temporaryImportFailure);
    checks.push('An unknown plain-text import failure keeps its original status/detail and supports retrying the same file');
    await importFile(word);
    await page.waitForURL(url => /^\/co-writer\/[a-zA-Z0-9_-]+$/.test(url.pathname));
    const imported = page.url().split('/').pop();
    created.add(imported);
    await editorReady();
    assert((await api('GET', docPath(imported))).content.includes('Learner-authored DeepTutor wording'));
    await capture('word-imported-320');
    checks.push('Native invalid Word rejection creates no page; actual Word export/import opens a saved document and retains learner text');
    await page.reload({waitUntil: 'domcontentloaded'});
    await editorReady();
    assert((await page.locator('.dt-note-workspace').innerText()).includes('Learner-authored DeepTutor wording'));
    checks.push('The imported native page reopens with its saved body');
    await page.setViewportSize({width: 1440, height: 900});
    // Original Notebook -> favorite picker -> original native clip model.
    notebookId = (await api('POST', '/native/tutor/api/notebooks', {name: 'Evidence from saved work', description: 'Synthetic saved sources', color: '#3B82F6', icon: 'book'})).notebook.id;
    for (const [title, body] of [['Saved claim', 'A saved claim should retain its source.'], ['Saved counterexample', 'A counterexample tests the limits of a claim.']]) {
      await api('POST', '/native/tutor/api/notebooks/actions/add-record', {notebook_ids: [notebookId], record_type: 'chat', title, summary: 'Supplied synthetic summary; no model request.', user_query: 'What is the evidence?', output: body, metadata: {source_url: 'https://example.test/evidence'}});
    }
    await more('Insert favorite');
    const picker = page.getByRole('dialog', {name: 'Insert favorite', exact: true});
    await picker.waitFor();
    await picker.getByRole('checkbox', {name: /^Saved claim/}).waitFor({state: 'attached'});
    await capture('favorite-picker-1440');
    await picker.getByRole('textbox', {name: 'Search favorites', exact: true}).fill('counterexample');
    assert.equal(await picker.getByRole('checkbox').count(), 1);
    await picker.getByRole('textbox', {name: 'Search favorites', exact: true}).fill('');
    await picker.getByRole('button', {name: 'Preview', exact: true}).first().click();
    await page.setViewportSize({width: 320, height: 640});
    await capture('favorite-preview-320');
    await picker.getByText('Saved counterexample', {exact: true}).click();
    await picker.getByText('Saved claim', {exact: true}).click();
    await capture('favorite-selected-320');
    await page.setViewportSize({width: 640, height: 360});
    const insert = picker.getByRole('button', {name: 'Insert 2', exact: true});
    await insert.scrollIntoViewIfNeeded();
    await capture('favorite-selected-640');
    const bodyBounds = await picker.locator('.dt-fav-picker-body').boundingBox();
    const footerBounds = await picker.locator('.dt-fav-picker-foot').boundingBox();
    assert(bodyBounds.height >= 48 && bodyBounds.y + bodyBounds.height <= footerBounds.y + 1, 'A short window retains a scrollable results pane above the actions');
    assert(await insert.evaluate(e => {const r=e.getBoundingClientRect();return e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));}), 'Native insertion remains hit-testable in a short window');
    await insert.click();
    await picker.waitFor({state: 'hidden'});
    await waitForNativeState(page,async id => (await (await fetch('/native/tutor/api/documents/' + id, {cache: 'no-store'})).json()).blocks?.filter(block => block.type === 'clip').length === 2, imported);
    const inserted = await api('GET', docPath(imported));
    fs.writeFileSync(path.join(out, 'inserted-clips.private.json'), JSON.stringify(inserted, null, 2));
    const clips = inserted.blocks.filter(block => block.type === 'clip');
    assert.deepEqual(clips.map(block => block.props.title), ['Saved counterexample', 'Saved claim']);
    const records = (await api('GET', '/native/tutor/api/notebooks/' + notebookId)).records;
    for (const clip of clips) {
      const source = new URL(clip.props.sourceUrl, base);
      assert.equal(decodeURIComponent(source.pathname.split('/').pop()), notebookId);
      assert.equal(source.searchParams.get('record'), records.find(record => record.title === clip.props.title).id);
      assert.equal(JSON.parse(clip.props.metadata).source_url, 'https://example.test/evidence');
    }
    checks.push('Original Notebook search/preview/ordered selection inserts native source-qualified clips and saves them');
    await page.reload({waitUntil: 'domcontentloaded'});
    await editorReady();
    await capture('favorite-clips-reopened-320');
    assert((await api('GET', docPath(imported))).content.includes('counterexample'));
    checks.push('Inserted Notebook material reopens without changing the saved source records');
    // Original move hierarchy, then native optimistic revision conflict.
    await page.setViewportSize({width: 1440, height: 900});
    await more('Move to');
    await page.getByRole('menu').last().getByRole('menuitem', {name: parent.title, exact: true}).click();
    await waitForNativeState(page,async ({id, parent}) => (await (await fetch('/native/tutor/api/documents/' + id)).json()).parent_id === parent, {id: imported, parent: parent.id});
    checks.push('The original Move to control persists page hierarchy without replacing document content');
    const second = await context.newPage();
    second.on('pageerror', error => errors.push(String(error)));
    await goto('/co-writer/' + imported, second);
    await editorReady(second);
    const remoteTitle = 'Saved edit from the second window';
    await second.getByRole('textbox', {name: 'Page title', exact: true}).fill(remoteTitle);
    await second.getByRole('textbox', {name: 'Page title', exact: true}).press('Tab');
    await waitForNativeState(second,async ({id, title}) => (await (await fetch('/native/tutor/api/documents/' + id)).json()).title === title, {id: imported, title: remoteTitle});
    const localTitle = 'My retained draft from the first window';
    await page.getByRole('textbox', {name: 'Page title', exact: true}).fill(localTitle);
    await page.getByRole('textbox', {name: 'Page title', exact: true}).press('Tab');
    await page.locator('#merge-native-content [role=alert]').waitFor();
    await capture('revision-conflict-1440');
    await page.setViewportSize({width: 320, height: 640});
    await capture('revision-conflict-320');
    assert.equal((await api('GET', docPath(imported))).title, remoteTitle);
    assert.equal(await page.getByRole('textbox', {name: 'Page title', exact: true}).inputValue(), localTitle);
    let failReload = true;
    const reloadUrl = base + docPath(imported) + '**';
    const failedReload = async route => {
      if (route.request().method() === 'GET' && failReload) {
        failReload = false;
        return route.fulfill({status: 503, contentType: 'application/json', body: JSON.stringify({detail: 'Controlled reload failure. The draft is retained.'})});
      }
      return route.continue();
    };
    await page.route(reloadUrl, failedReload);
    await page.getByRole('button', {name: 'Reload page', exact: true}).click();
    await page.locator('#merge-native-content [role=alert]').filter({hasText: 'Controlled reload failure'}).waitFor();
    assert.equal(await page.getByRole('textbox', {name: 'Page title', exact: true}).inputValue(), localTitle);
    await capture('failed-reload-320');
    await page.unroute(reloadUrl, failedReload);
    await page.getByRole('button', {name: 'Reload page', exact: true}).click();
    await waitForNativeState(page, async ({title}) => document.querySelector('[aria-label="Page title"]')?.value === title, {title: remoteTitle});
    assert.equal(await page.locator('.dt-note-topbar [role=status]').innerText(), 'Saved');
    checks.push('A failed conflict reload keeps the local draft; successful retry exposes accurate saved status');
    const recover = page.getByRole('button', {name: 'Save draft as a new page', exact: true});
    await recover.waitFor();
    await capture('draft-recovery-320');
    await recover.click();
    await page.waitForURL(url => url.pathname.startsWith('/co-writer/') && !url.pathname.endsWith(imported));
    const recovered = page.url().split('/').pop();
    created.add(recovered);
    await editorReady();
    assert((await api('GET', docPath(recovered))).title.includes(localTitle));
    assert.deepEqual((await api('GET', docPath(recovered))).blocks.filter(b => b.type === 'clip').map(b => b.props), clips.map(b => b.props));
    assert.equal((await api('GET', docPath(imported))).title, remoteTitle);
    await second.close();
    checks.push('A real two-window revision conflict preserves both edits; native recovery saves the retained draft as a separate page');
    // Exercise native proposal application with explicit synthetic tool output.
    // This verifies the actual review/save path, not AI generation quality.
    await page.setViewportSize({width: 1440, height: 900});
    const proposal = await api('POST', docPath(recovered) + '/suggestions', {operation: 'insert', block_id: '', markdown: 'A reviewed addition explains why a counterexample matters.', explanation: 'Synthetic saved tool proposal; native review is required.'});
    await page.reload({waitUntil: 'domcontentloaded'});
    await editorReady();
    const review = page.getByRole('article', {name: 'Suggested edit', exact: true}).first();
    await review.waitFor();
    await review.getByText('Why this change', {exact: true}).click();
    await capture('suggestion-review-1440');
    await page.setViewportSize({width: 320, height: 640});
    await review.scrollIntoViewIfNeeded();
    await capture('suggestion-review-320');
    await review.getByRole('button', {name: 'Accept', exact: true}).click();
    await waitForNativeState(page,async id => (await (await fetch('/native/tutor/api/documents/' + id)).json()).content.includes('A reviewed addition explains'), recovered);
    checks.push('Synthetic tool output passes through original native suggestion review, acceptance and persisted page content');
    const suggestions = (await api('GET', docPath(recovered) + '/suggestions')).suggestions;
    assert(suggestions.some(item => item.id === proposal.id && item.status === 'accepted'));
    for (const [theme, label] of [['snow', 'Daylight'], ['cream', 'Cream'], ['graphite', 'Graphite']]) {
      await page.getByRole('button', {name: 'Appearance', exact: true}).click();
      const appearance = page.getByRole('dialog', {name: 'Appearance', exact: true});
      await appearance.getByRole('button', {name: new RegExp('^' + label + ' ')}).click();
      await page.waitForFunction(t => document.documentElement.dataset.desktopTheme === t, theme);
      await appearance.getByRole('button', {name: 'Done', exact: true}).click();
      await appearance.waitFor({state: 'hidden'});
      await page.setViewportSize({width: 1440, height: 900});
      await more('Insert favorite');
      await picker.waitFor();
      await capture('favorite-palette-' + theme);
      await page.keyboard.press('Escape');
      await picker.waitFor({state: 'hidden'});
    }
    const report = {checks, measurements, errors, realModelCalls: false, syntheticToolProposal: true, ownerDesktopInput: false};
    fs.writeFileSync(path.join(out, 'report.private.json'), JSON.stringify(report, null, 2));
    assert.deepEqual(errors, [], 'No unhandled browser exceptions');
    assert.equal(measurements.reduce((n, item) => n + item.failures.length, 0), 0, 'Unchanged production contrast thresholds pass');
    console.log(JSON.stringify({checks: checks.length, captures: measurements.length, contrastFailures: 0, evidence: path.relative(root, out)}));
  } catch (error) {
    await page.screenshot({path: path.join(out, 'failure.png'), scale: 'css'}).catch(() => {});
    fs.writeFileSync(path.join(out, 'failure.private.txt'), String(error));
    throw error;
  } finally {
    for (const id of created) await api('DELETE', docPath(id)).catch(() => {});
    if (notebookId) await api('DELETE', '/native/tutor/api/notebooks/' + notebookId).catch(() => {});
    await browser.close();
  }
})().catch(error => {console.error(error); process.exitCode = 1;});
