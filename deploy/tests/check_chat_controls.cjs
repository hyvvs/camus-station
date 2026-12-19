// Run only with check_fresh_runtime.py's synthetic fixture and a new browser profile.
const {chromium} = require(require.resolve("playwright", {paths: [__dirname, __dirname + "/../../upstream/deeptutor/web"]}));
const assert = require("node:assert/strict");
const path = require("node:path");
async function run(base, out) {
  assert(["http://shell.localhost:18107", "http://localhost:18107"].includes(base));
  const browser = await chromium.launch({headless:true, executablePath:process.env.CAMUS_HEADLESS_BROWSER,
    args:["--no-proxy-server","--disable-background-networking","--host-resolver-rules=MAP shell.localhost 127.0.0.1"]});
  const page = await browser.newPage({serviceWorkers:"block"});
  page.setDefaultTimeout(16000);
  await page.route("**/*",route=>new URL(route.request().url()).origin === base ? route.continue() : route.abort());
  page.on("pageerror",err=>console.log("Browser error",err.message.slice(0,100)));
  try {
    await page.goto(base+"/chat", {waitUntil:"domcontentloaded"});
    for (const width of [1440,390]) {
      await page.setViewportSize({width,height:860});
      const materials=page.locator("[data-camus-materials]:visible");
      await materials.first().waitFor();
      assert.equal(await materials.count(),1);
      const menu=page.locator(".camus-skill-menu:visible");
      const summary=menu.locator(":scope > summary");
      await summary.click();
      const picker=menu.locator(".camus-native-picker");
      await picker.locator(":scope > *").first().waitFor({state:"visible"});
      await menu.getByText("Start Socratic chat",{exact:true}).waitFor();
      const skill=picker.getByRole("option",{name:/^pdf\b/i});
      await skill.waitFor();
      await skill.focus();
      await skill.press("Enter");
      await picker.locator('[role="option"][aria-selected="true"]').filter({hasText:"pdf"}).first().waitFor();
      await summary.locator(".camus-skill-count small").waitFor();
      const bounds=await picker.boundingBox();
      assert(bounds && bounds.x>=0 && bounds.x+ bounds.width <= width+1, "Skills clipped");
      await page.screenshot({path:path.join(out,"chat-skills-"+width+".png")});
      await skill.press("Enter");
      await summary.locator(".camus-skill-count small").waitFor({state:"detached"});
      await summary.press("Escape");
      await menu.locator(".camus-skill-popover").waitFor({state:"hidden"});
      await materials.click();
      const dialog=page.getByRole("dialog",{name:"Materials",exact:true});
      await dialog.waitFor();
      assert.equal(await materials.getAttribute("aria-expanded"),"true");
      await dialog.getByText("Attach files",{exact:true}).waitFor();
      await page.waitForFunction(()=>getComputedStyle(document.querySelector('[role="dialog"][aria-label="Materials"]')).opacity==="1");
      const area=await dialog.boundingBox();
      const dock=await page.locator("#merge-desktop-root .desktop-dock:visible").first().boundingBox();
      assert(area && dock && (area.y+area.height<=dock.y+1 || area.x>=dock.x+dock.width-1), "Materials intersects dock");
      await page.screenshot({path:path.join(out,"chat-materials-"+width+".png")});
      await page.keyboard.press("Escape");
      await dialog.waitFor({state:"hidden"});
      const preferences=page.locator('button[aria-expanded]:visible').filter({hasText:"Personalization"});
      await preferences.click();
      const list=page.getByRole("listbox",{name:"Personalization"});
      await list.waitFor();
      await page.keyboard.press("Escape");
      await list.waitFor({state:"hidden"});
      assert(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth+1));
    }
  } catch (error) {
    await page.screenshot({path:path.join(out,"chat-failure.png")});
    console.log("Fixture location",new URL(page.url()).pathname);
    throw error;
  } finally { await browser.close(); }
}
run(...process.argv.slice(2)).catch(err=>{console.error(err); process.exitCode=1;});
