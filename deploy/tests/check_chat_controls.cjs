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
    // Keep an unsent draft and the native selection across a round trip.
    await page.setViewportSize({width:1440,height:900});
    const editor=page.locator("textarea:visible").first();
    await editor.fill("Private skill navigation draft");
    const menu=page.locator(".camus-skill-menu:visible");
    await menu.locator(":scope > summary").click();
    const libraryRequest=page.waitForResponse(r=>r.url().startsWith(base+"/gateway/skill-library?"));
    await menu.locator('a[href="/skills"]').click();
    const response=await libraryRequest;
    assert.equal(response.status(),200);
    assert.match(response.headers()["cache-control"],/no-store/);
    const inventory=await response.json();
    assert.equal(inventory.engines.tutor.status,"ready");
    const library=page.getByRole("region",{name:"Skills",exact:true});
    const list=library.getByRole("list",{name:"Skills"});
    await list.waitFor();
    assert.equal(await list.getByRole("listitem").count(),inventory.skills.length);
    assert.equal(await library.getByRole("link",{name:"Manage Chat skills"}).getAttribute("href"),"/space/skills");
    const absent=inventory.engines.classroom.httpStatus===404;
    if(absent)await library.getByText("Classroom skills are unavailable in this setup.").waitFor();
    else assert.equal(await library.getByRole("link",{name:"Manage Classroom skills"}).getAttribute("href"),"/classroom#settings/skills");
    assert.equal(await library.getByRole("link",{name:/Start Socratic chat/}).getAttribute("href"),"/skill-chat?start=socratic");
    if(!absent && !inventory.complete)await library.getByText(/Some skills couldn’t load/).waitFor();
    for(const width of [1440,390,320]){
      await page.setViewportSize({width,height:900});
      await page.evaluate(()=>document.fonts.ready);
      for(const row of await library.locator("input,button,a,li").all()){
        const area=await row.boundingBox();
        assert(area && area.x>=0 && area.x+area.width<=width+1,"Skill library overflow");
      }
      await page.screenshot({path:path.join(out,"skill-library-"+width+".png")});
    }
    const input=library.getByRole("searchbox");
    await input.fill("no-such-skill-camus");
    assert.equal(await list.count(),0);
    await input.fill("PDF");
    await list.getByRole("heading",{name:"pdf",exact:true}).waitFor();
    await input.fill("");
    const multiple=new Set(inventory.skills.map(r=>r.native?.engine || "installed")).size>1;
    if(multiple)for(const [key,name] of [["tutor","Chat"],["classroom","Classroom"]]){
      const matches=inventory.skills.filter(r=>r.native?.engine===key);
      if(!matches.length)continue;
      await library.getByRole("button",{name,exact:true}).click();
      assert.equal(await list.getByRole("listitem").count(),matches.length);
    }
    if(multiple)await library.getByRole("button",{name:"All",exact:true}).click();
    const again=page.waitForResponse(r=>r.url().startsWith(base+"/gateway/skill-library?"));
    await library.getByRole("button",{name:"Refresh skills"}).click();
    assert.equal((await again).status(),200);
    await list.waitFor();
    await page.setViewportSize({width:1440,height:900});
    await page.goBack();
    await editor.waitFor();
    assert.equal(await editor.inputValue(),"Private skill navigation draft");
    console.log("Skills library, scoped filters, refresh, draft and three widths passed",
      inventory.skills.length,"rows",inventory.engines.classroom.status);
  } catch (error) {
    await page.screenshot({path:path.join(out,"chat-failure.png")});
    console.log("Fixture location",new URL(page.url()).pathname);
    throw error;
  } finally { await browser.close(); }
}
run(...process.argv.slice(2)).catch(err=>{console.error(err); process.exitCode=1;});
