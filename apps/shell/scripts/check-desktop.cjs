// Actual production/native integration acceptance. Synthetic disposable owner only.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
async function exerciseDesktop(page, origins, out) {
  const { shell, tutor, classroom } = origins;
  assert.equal(shell, "http://shell.localhost:18105");
  const errors = [];
  page.on("pageerror", error => errors.push(error.name + ": " + error.message.slice(0, 150)));
  const ready = async native => {
    await page.locator('.desktop[data-appearance-ready="true"]').waitFor({ state: "attached" });
    if (native) await page.locator('html[data-merge-desktop-ready="true"]').waitFor();
  };
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(shell + "/", { waitUntil: "domcontentloaded" }); await ready(false);
  await page.getByRole("button", { name: "Appearance", exact: true }).click();
  await page.getByRole("dialog", { name: "Appearance", exact: true }).waitFor();
  fs.writeFileSync(path.join(out, "review-appearance-1440x900.png"), await page.screenshot({ animations: "disabled" }), { flag: "wx" });
  const values = { "Panel blur": 2, "Navigation blur": 1, "Dialog blur": 5, "Surface opacity": 58,
    "Border intensity": 20, "Inner highlight": 6, "Tint strength": 10 };
  for (const [label, value] of Object.entries(values)) {
    const slider = page.getByRole("slider", { name: new RegExp("^" + label) });
    await slider.press("Home");
    const minimum = Number(await slider.getAttribute("min"));
    for (let n = minimum; n < value; n++) await slider.press("ArrowRight");
  }
  await page.getByText("Saved to your workspace", { exact: true }).waitFor();
  await page.getByRole("button", { name: "Done", exact: true }).click();
  const rows = [];
  for (const [name, url, native] of [["home", shell + "/", false], ["tutor", tutor + "/chat", true],
       ["classroom", classroom + "/", true], ["settings", tutor + "/settings", true]]) {
    console.log("DESKTOP loading " + name);
    await page.goto(url, { waitUntil: "domcontentloaded" }); await ready(native);
    if (name === "tutor") {
      await page.locator("textarea").first().waitFor({ state: "visible" });
      await page.getByRole("button", { name: "Tutor tools", exact: true }).click();
      await page.locator('[data-merge-sidebar][data-merge-sidebar-open="true"]').waitFor();
      await page.locator("[data-merge-sidebar] button").first().waitFor();
      await page.keyboard.press("Escape");
      await page.locator('[data-merge-sidebar][data-merge-sidebar-open="false"]').waitFor({ state: "attached" });
    }
    assert.equal(await page.locator(".desktop-header").count(), 1);
    const prefs = await page.evaluate(async () => (await fetch("/gateway/desktop")).json());
    assert.equal(prefs.appearance.blur, 2); assert.equal(prefs.appearance.chromeBlur, 1);
    const projected = await page.evaluate(() => {
      const style = getComputedStyle(document.documentElement);
      return { panel: style.getPropertyValue("--glass-blur").trim(), chrome: style.getPropertyValue("--chrome-blur").trim() };
    });
    assert.deepEqual(projected, { panel: "2px", chrome: "1px" });
    const material = { home: ".learning-launcher", tutor: ".dt-composer-surface", classroom: ".home-composer", settings: "[data-settings-shell]" }[name];
    assert.equal(await page.locator(material).first().evaluate(e => getComputedStyle(e).backdropFilter), "blur(2px)", name + " actual panel blur");
    assert.equal(await page.locator(".desktop-header").evaluate(e => getComputedStyle(e).backdropFilter), "blur(1px)", name + " actual chrome blur");
    await page.getByRole("button", { name: "Appearance", exact: true }).click();
    assert.equal(await page.getByRole("slider", { name: /^Panel blur/ }).inputValue(), "2");
    await page.getByRole("button", { name: "Done", exact: true }).click();
    await page.keyboard.press("Control+Shift+P");
    await page.getByRole("dialog", { name: "Commands", exact: true }).waitFor();
    await page.keyboard.press("Escape");
    for (const [width, height] of [[1440,900],[1024,768],[768,1024],[390,844],[320,640]]) {
      await page.setViewportSize({ width, height }); await page.waitForTimeout(400);
      if (name === "tutor" && width === 390) {
        await page.getByRole("button", { name: "Tutor tools", exact: true }).click();
        await page.locator('[data-merge-sidebar][data-merge-sidebar-open="true"]').waitFor();
        await page.keyboard.press("Escape");
      }
      const metrics = await page.evaluate(() => {
        const content = document.getElementById("merge-native-content");
        const rect = content?.getBoundingClientRect();
        return { viewport: innerWidth, document: document.documentElement.scrollWidth,
          native: rect ? { left: rect.left, right: rect.right, width: rect.width } : null,
          header: document.querySelector(".desktop-header").getBoundingClientRect().height };
      });
      console.log("DESKTOP " + name + " " + width + "x" + height + " " + JSON.stringify(metrics));
      assert.ok(metrics.document <= width + 1, name + " document overflow at " + width);
      if (metrics.native) {
        assert.ok(metrics.native.left >= 0 && metrics.native.right <= width + 1);
        if (width <= 650) assert.ok(metrics.native.left <= 16 && metrics.native.width >= width - 40, "Native content must use the mobile width");
      }
      if (name === "classroom" && width <= 650) {
        const composer = await page.locator(".home-composer").boundingBox();
        assert.ok(composer && composer.y + composer.height <= height - 90, "Classroom composer must clear the shared dock");
      }
      fs.writeFileSync(path.join(out, `desktop-${name}-${width}x${height}.png`), await page.screenshot({ animations: "disabled" }), { flag: "wx" });
      if (width === 1440) await require("./check-home.cjs").sampleTextBackground(page, out, name);
      rows.push({ screen: name, width, height, ...metrics });
    }
    await page.setViewportSize({ width: 1440, height: 900 });
  }
  // An actual native control changes the same record, then the shell reads it back.
  await page.goto(classroom + "/", { waitUntil: "domcontentloaded" }); await ready(true);
  await page.getByRole("button", { name: "Appearance", exact: true }).click();
  await page.getByRole("slider", { name: /^Panel blur/ }).press("Home");
  await page.getByRole("button", { name: "Done", exact: true }).click();
  await page.goto(shell + "/", { waitUntil: "domcontentloaded" }); await ready(false);
  assert.equal(await page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue("--glass-blur").trim()), "0px");
  await page.getByRole("button", { name: "Appearance", exact: true }).click();
  await page.getByRole("button", { name: "Reset appearance", exact: true }).click();
  await page.getByRole("button", { name: "Done", exact: true }).click();
  for (const [name, url, native] of [["home", shell + "/", false], ["tutor", tutor + "/chat", true],
       ["classroom", classroom + "/", true], ["settings", tutor + "/settings", true]]) {
    await page.goto(url, { waitUntil: "domcontentloaded" }); await ready(native); await page.waitForTimeout(500);
    fs.writeFileSync(path.join(out, `review-${name}-1440x900.png`), await page.screenshot({ animations: "disabled" }), { flag: "wx" });
    await require("./check-home.cjs").sampleTextBackground(page, out, "review-" + name);
  }
  await require("./check-appearance.cjs").exerciseAppearance(page, origins, out);
  fs.writeFileSync(path.join(out, "desktop-layout-metrics.json"), JSON.stringify(rows, null, 2));
  assert.deepEqual(errors, [], "No browser exceptions on tested desktop routes");
  console.log("PASS shared desktop Home/Tutor/classroom/Settings: canonical preferences both directions, palette, actual native boundaries and 20 viewport checks");
}
module.exports = { exerciseDesktop };
