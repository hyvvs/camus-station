// Playwright waitForFunction treats an async predicate's Promise as truthy.
// Await browser evaluation in the runner before deciding whether native state is ready.
const {performance} = require('node:perf_hooks');
async function waitForNativeState(page, predicate, argument, {timeout = 30000, interval = 100} = {}) {
  const deadline = performance.now() + timeout;
  for (;;) {
    if (await page.evaluate(predicate, argument)) return;
    const remaining = deadline - performance.now();
    if (remaining <= 0) throw new Error('Timed out waiting for actual native state');
    await new Promise(resolve => setTimeout(resolve, Math.min(interval, remaining)));
  }
}
module.exports = {waitForNativeState};
