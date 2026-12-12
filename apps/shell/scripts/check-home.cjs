// Opt-in real production Home acceptance, called by the isolated combined SSO harness.
// Uses actual browser actions, gateway/native sessions and user-entered local plan data.
// No response mocks, credential extraction, provider calls or owner-stack mutations.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
async function exerciseHome(page, origin, out) {
  assert.equal(
    origin,
    "http://shell.localhost:18105",
    "Only the disposable acceptance origin is allowed",
  );
  const errors = [];
  const onError = (e) => errors.push(e.name);
  page.on("pageerror", onError);
  const goHome = async () => {
    await page.goto(origin + "/", { waitUntil: "networkidle" });
    await page
      .getByRole("heading", { name: /^(Good (morning|afternoon|evening)|Welcome back)(, |$)/ })
      .waitFor();
    await page
      .getByRole("textbox", { name: "Add a task", exact: true })
      .waitFor();
    await page.locator('.home-dashboard[data-chats-loaded="true"]').waitFor();
    await page.locator('.desktop[data-appearance-ready="true"]').waitFor();
    const backdrop = await page.locator('.desktop-backdrop').evaluate(e=>{const s=getComputedStyle(e);return {position:s.position,pointerEvents:s.pointerEvents,image:s.backgroundImage,width:e.getBoundingClientRect().width};});
    assert.equal(backdrop.position,"fixed"); assert.equal(backdrop.pointerEvents,"none");
    assert.ok(backdrop.image.includes("moonlit-city.jpeg") && backdrop.width>300,"The actual wallpaper layer must remain visible and cover the viewport");
    await page
      .locator("main")
      .evaluate((e) => getComputedStyle(e).filter === "none");
  };
  const save = async (name) =>
    fs.writeFileSync(
      path.join(out, name),
      await page.screenshot({ animations: "disabled" }),
      { flag: "wx" },
    );
  await goHome();
  console.log(
    "Home material: " +
      JSON.stringify(
        await page.evaluate(() => ({
          blur: getComputedStyle(document.querySelector(".learning-launcher"))
            .backdropFilter,
          rootBlur: getComputedStyle(document.documentElement).getPropertyValue(
            "--glass-blur",
          ),
          reduced: matchMedia("(prefers-reduced-transparency:reduce)").matches,
          supports: CSS.supports("backdrop-filter", "blur(3px)"),
          variable: getComputedStyle(
            document.querySelector(".learning-launcher"),
          ).getPropertyValue("--glass-blur"),
          dialogs: document.querySelectorAll("dialog[open]").length,
          rules: [...document.styleSheets]
            .flatMap((s) => [...s.cssRules])
            .filter(
              (r) =>
                r.selectorText &&
                document
                  .querySelector(".learning-launcher")
                  .matches(r.selectorText) &&
                r.cssText.includes("backdrop-filter"),
            )
            .map((r) => r.cssText),
        })),
      ),
  );
  assert.equal(
    await page
      .locator(".learning-launcher")
      .evaluate((e) => getComputedStyle(e).backdropFilter),
    "blur(3px)",
  );
  assert.equal(await page.locator(".plan-item").count(), 0);
  assert.equal(await page.locator(".stat-number").nth(0).innerText(), "0");
  await save("home-empty-1440x900.png");
  console.log(
    "PASS Home actual authenticated empty state; no invented chats or progress",
  );

  for (const text of [
    "Review integration rules",
    "Read chapter 3",
    "Practice the chain rule",
    "Remove this task",
  ]) {
    await page
      .getByRole("textbox", { name: "Add a task", exact: true })
      .fill(text);
    await page.getByRole("button", { name: "Save task", exact: true }).click();
  }
  await page
    .getByRole("button", {
      name: "Complete Review integration rules",
      exact: true,
    })
    .click();
  await page
    .getByRole("button", {
      name: "Reopen Review integration rules",
      exact: true,
    })
    .click();
  await page
    .getByRole("button", {
      name: "Complete Review integration rules",
      exact: true,
    })
    .click();
  await page
    .getByRole("group", { name: "Filter your plan" })
    .getByRole("button", { name: /^Done / })
    .click();
  assert.equal(await page.locator(".plan-item").count(), 1);
  await page
    .getByRole("group", { name: "Filter your plan" })
    .getByRole("button", { name: /^To do / })
    .click();
  assert.equal(await page.locator(".plan-item").count(), 3);
  await page
    .getByRole("button", { name: "Delete Remove this task", exact: true })
    .click();
  await page
    .getByRole("group", { name: "Filter your plan" })
    .getByRole("button", { name: /^All / })
    .click();
  assert.equal(await page.locator(".plan-item").count(), 3);
  await goHome();
  assert.equal(await page.locator(".plan-item").count(), 3);
  assert.equal(
    await page
      .getByRole("button", {
        name: "Reopen Review integration rules",
        exact: true,
      })
      .getAttribute("aria-pressed"),
    "true",
  );
  assert.match(
    await page.locator(".activity-chart").getAttribute("aria-label"),
    /(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday) 1/,
  );
  console.log(
    "PASS Home plan add/complete/reopen/filter/delete/reload; progress ring and weekly chart derive from saved actions",
  );

  await page.getByRole("button", { name: "Appearance", exact: true }).click();
  assert.equal(
    await page.getByRole("dialog", { name: "Appearance", exact: true }).count(),
    1,
  );
  for (const theme of [
    "Moonstone Midnight blue",
    "Ember Warm copper",
    "Graphite Neutral charcoal",
  ]) {
    await page.getByRole("button", { name: theme, exact: true }).click();
    assert.equal(
      await page
        .getByRole("button", { name: theme, exact: true })
        .getAttribute("aria-pressed"),
      "true",
    );
  }
  const sliders = page.getByRole("slider");
  for (let i = 0; i < (await sliders.count()); i++) {
    const before = await sliders.nth(i).inputValue();
    await sliders.nth(i).press(before === "0" ? "ArrowRight" : "ArrowLeft");
    assert.notEqual(await sliders.nth(i).inputValue(), before);
  }
  await page.getByRole("checkbox", { name: /Reduce transparency/ }).check();
  assert.equal(
    await page.locator("html").getAttribute("data-transparency"),
    "reduced",
  );
  await page.getByRole("button", { name: "Done", exact: true }).click();
  await goHome();
  assert.equal(
    await page.locator("html").getAttribute("data-transparency"),
    "reduced",
  );
  await page.getByRole("button", { name: "Appearance", exact: true }).click();
  await page
    .getByRole("button", { name: "Reset appearance", exact: true })
    .click();
  await page.getByText("Saved to your workspace", { exact: true }).waitFor();
  await page.getByRole("dialog", { name: "Appearance", exact: true }).evaluate(e => e.scrollTop = 0);
  await save("home-appearance-1440x900.png");
  await page.keyboard.press("Escape");
  assert.equal(
    await page
      .getByRole("button", { name: "Appearance", exact: true })
      .evaluate((e) => e === document.activeElement),
    true,
  );
  console.log(
    "PASS appearance preset palettes/all live sliders/reduced transparency/persistence/reset/dialog focus return",
  );

  await page.keyboard.press("Control+Shift+P");
  await page
    .getByRole("textbox", { name: "Search commands", exact: true })
    .fill("no such command");
  await page.getByText("No matching commands", { exact: true }).waitFor();
  await page
    .getByRole("textbox", { name: "Search commands", exact: true })
    .fill("Appearance");
  await page.getByRole("button", { name: /Appearance Workspace/ }).click();
  await page.getByRole("dialog", { name: "Appearance", exact: true }).waitFor();
  await page.getByRole("button", { name: "Close dialog", exact: true }).click();
  await page.keyboard.press("Control+p");
  await page.getByRole("dialog", { name: "Quick open", exact: true }).waitFor();
  await page.keyboard.press("Escape");
  await page.keyboard.press("Control+/");
  await page
    .getByRole("dialog", { name: "Keyboard shortcuts", exact: true })
    .waitFor();
  await page.getByRole("button", { name: "Close dialog", exact: true }).click();
  await page.keyboard.press("Control+b");
  assert.equal(
    await page
      .getByRole("navigation", { name: "Workspace navigation", exact: true })
      .count(),
    0,
  );
  await page
    .getByRole("button", { name: "Show navigation", exact: true })
    .click();
  await page
    .getByRole("navigation", { name: "Workspace navigation", exact: true })
    .waitFor();
  await page
    .getByRole("button", { name: "Keyboard shortcuts", exact: true })
    .click();
  await page.getByRole("button", { name: "Close dialog", exact: true }).click();
  await page
    .getByRole("button", { name: "All learning tools", exact: true })
    .click();
  await page
    .getByRole("textbox", { name: "Search learning tools", exact: true })
    .fill("Reading");
  assert.equal(await page.locator(".command-results a").count(), 1);
  await page.keyboard.press("Escape");
  await page
    .getByRole("button", { name: "Open command palette", exact: true })
    .click();
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: /Commands Ctrl/ }).click();
  await page.keyboard.press("Escape");
  console.log(
    "PASS command search/actions/empty state; quick open; shortcuts; dock toggle; all-tools search; Escape",
  );

  // Existing native skill-chat flow creates a real saved binding; no model request.
  await page.getByRole("link", { name: "Start a chat", exact: true }).click();
  await page
    .getByRole("button", { name: "Start Socratic chat", exact: true })
    .click();
  await Promise.race([
    page.getByText("Skill active", { exact: true }).waitFor({ timeout: 45000 }),
    page
      .locator(".chat-error")
      .waitFor()
      .then(() => {
        throw new Error("The real starter install failed");
      }),
  ]);
  await goHome();
  await page
    .locator(".stat-number")
    .nth(0)
    .filter({ hasText: /^1$/ })
    .waitFor();
  await page.locator(".recent-chat").click();
  await page.getByText("Skill active", { exact: true }).waitFor();
  await goHome();
  const links = await page.locator("a").evaluateAll((els) =>
    els.map((e, index) => ({
      index,
      href: e.href,
      name: e.getAttribute("aria-label") || e.textContent.trim(),
    })),
  );
  for (const item of links) {
    await goHome();
    const link = page.locator("a").nth(item.index);
    if (item.name === "Skip to content") await link.focus();
    await link.click();
    const u = new URL(item.href);
    if (u.origin === origin && u.hash) {
      assert.equal(new URL(page.url()).hash, u.hash);
    } else if (u.origin === origin) {
      await page.waitForURL(u.pathname === "/settings" ? origin + "/settings/appearance" : item.href, { waitUntil: "domcontentloaded" });
      assert.ok(await page.locator("main").count());
    } else {
      await page.waitForURL(
        (url) =>
          url.origin === u.origin && !url.pathname.startsWith("/gateway/"),
        { timeout: 45000 },
      );
      await page.waitForLoadState("domcontentloaded");
      await page
        .locator("body")
        .filter({ hasText: /\S/ })
        .waitFor({ timeout: 20000 });
      console.log("PASS Home destination link " + item.index);
      assert.ok((await page.locator("body").innerText()).trim().length > 0);
      assert.ok(
        !(await page.locator("body").innerText()).includes(
          "Internal Server Error",
        ),
      );
    }
  }
  await goHome();
  assert.deepEqual(errors, []);
  await page
    .locator(".stat-number")
    .nth(1)
    .filter({ hasText: /^2$/ })
    .waitFor();
  await save("home-1440x900.png");
  await sampleTextBackground(page, out);
  assert.ok(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  );
  assert.ok(
    (await page.locator(".home-footnote").boundingBox()).y +
      (await page.locator(".home-footnote").boundingBox()).height <=
      900,
    "Home footer must fit the review viewport",
  );
  await page.emulateMedia({ reducedMotion: "reduce", contrast: "more" });
  await page.reload({ waitUntil: "networkidle" });
  assert.equal(
    await page.locator("main").evaluate((e) => getComputedStyle(e).filter),
    "none",
  );
  await save("home-reduced-effects-1440x900.png");
  await page.emulateMedia({
    reducedMotion: "no-preference",
    contrast: "no-preference",
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.reload({ waitUntil: "networkidle" });
  assert.ok(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  );
  await save("home-mobile-390x844.png");
  await page.setViewportSize({ width: 1440, height: 900 });
  await goHome();
  page.off("pageerror", onError);
  console.log(
    "PASS every Home link clicked to real destination, saved chat reopened, zero browser exceptions, 1440x900/390x844 layouts and reduced-effects rendering",
  );
}
module.exports = { exerciseHome, sampleTextBackground };

// Auxiliary measurement only: the unmodified production capture is saved first.
async function sampleTextBackground(page, out, prefix = "home") {
  const runs = await page.evaluate(() => {
    const scope = document.querySelector("dialog[open]") || [...document.querySelectorAll('[role="dialog"]:not([aria-modal="false"]):not([data-camus-settings])')].filter(e=>(e.getAttribute('aria-modal')==='true'||e.dataset.state==='open')&&e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})).at(-1) || document.body;
    const walker = document.createTreeWalker(scope, NodeFilter.SHOW_TEXT);
    const rows = [];
    while (walker.nextNode()) {
      const node = walker.currentNode,
        e = node.parentElement;
      if (
        !node.textContent.trim() || /^[\/|Ã‚Â·Ã¢â‚¬Âº]+$/.test(node.textContent.trim()) || (!/[\p{L}\p{N}]/u.test(node.textContent)&&/\p{Extended_Pictographic}/u.test(node.textContent)) ||
        !e ||
        !e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}) ||
        e.closest('svg,style,script,.sr-only,.dock-tooltip,[disabled],[aria-disabled="true"]')
      )
        continue;
      const c = getComputedStyle(e);
      if (
        c.visibility !== "visible" ||
        c.display === "none" ||
        Number(c.opacity) === 0
      )
        continue;
      const range = document.createRange();
      range.selectNodeContents(node);
      // Range rectangles include ellipsized/clipped glyphs that are not painted.
      // Intersect with every overflow viewport before sampling background pixels.
      const rects = [...range.getClientRects()].map(r=>{
        let left=Math.max(0,r.left),right=Math.min(innerWidth,r.right),top=Math.max(0,r.top),bottom=Math.min(innerHeight,r.bottom);
        for(let parent=e;parent;parent=parent.parentElement){
          const style=getComputedStyle(parent);if(style.display==="inline"||style.display==="contents")continue;const b=parent.getBoundingClientRect(),x=b.left+parent.clientLeft,y=b.top+parent.clientTop;
          if(/hidden|clip|auto|scroll/.test(style.overflowX)){left=Math.max(left,x);right=Math.min(right,x+parent.clientWidth);}
          if(/hidden|clip|auto|scroll/.test(style.overflowY)){top=Math.max(top,y);bottom=Math.min(bottom,y+parent.clientHeight);}
        }
        return {x:left,y:top,width:right-left,height:bottom-top};
      }).filter(r=>r.width>1&&r.height>1);
      const painted=rects.filter(r=>{
        const x=r.x+r.width*.5,y=r.y+r.height*.5;
        const hit=document.elementFromPoint(x,y);return !!hit&&(hit===e||e.contains(hit)||(hit!==document.body&&hit!==document.documentElement&&hit.contains(e)));
      });
      if (!painted.length) continue;
      const selection = getSelection();
      const selected = !!selection && !selection.isCollapsed && selection.containsNode(node, false);
      if (selection && !selection.isCollapsed && selection.containsNode(node, true) && !selected)
        throw new Error("Contrast measurement needs a whole text-node selection or split ranges");
      const foreground = selected ? getComputedStyle(e, "::selection").color : c.color;
      rows.push({
        selected,
        text: node.textContent.trim().slice(0, 80),
        color: (() => {
          const canvas = document.createElement("canvas"); canvas.width = canvas.height = 1;
          const ctx = canvas.getContext("2d"); ctx.fillStyle = foreground; ctx.fillRect(0, 0, 1, 1);
          const [r,g,b,a] = ctx.getImageData(0,0,1,1).data;
          let opacity = 1; for (let parent = e; parent; parent = parent.parentElement) opacity *= Number(getComputedStyle(parent).opacity);
          return `rgba(${r}, ${g}, ${b}, ${a / 255 * opacity})`;
        })(),
        fontSize: parseFloat(c.fontSize),
        fontWeight: c.fontWeight,
        rects: painted.map((r) => ({
          x: r.x,
          y: r.y,
          width: r.width,
          height: r.height,
        })),
      });
    }
    return rows;
  });
  fs.writeFileSync(
    path.join(out, `${prefix}-contrast-runs.json`),
    JSON.stringify(runs, null, 2),
  );
  const mask = await page.addStyleTag({
    content:
      "*,*::before,*::after{-webkit-text-fill-color:transparent!important;text-shadow:none!important;text-decoration-color:transparent!important}*::selection{color:transparent!important;-webkit-text-fill-color:transparent!important;text-shadow:none!important}svg{visibility:hidden!important}",
  });
  try {
    await page.screenshot({
      path: path.join(out, `${prefix}-contrast-background.png`),
      animations: "disabled",
    });
  } finally {
    await mask.evaluate((e) => e.remove());
  }
}
