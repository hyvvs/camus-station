// Synthetic private desktop stack only. Never attach to a user's browser.
const {chromium} = require(require.resolve("playwright", {paths:[__dirname, __dirname+"/../../upstream/deeptutor/web"]}));
const assert = require("node:assert/strict");
const path = require("node:path");
const fs = require("node:fs");

async function run(base, out) {
  assert(["http://shell.localhost:18107", "http://localhost:18107"].includes(base));
  const browser = await chromium.launch({headless:true, executablePath:process.env.CAMUS_HEADLESS_BROWSER,
    args:["--no-proxy-server","--disable-background-networking","--host-resolver-rules=MAP shell.localhost 127.0.0.1"]});
  const page = await browser.newPage({serviceWorkers:"block",viewport:{width:1440,height:900}});
  page.setDefaultTimeout(18000);
  await page.route("**/*",route=>new URL(route.request().url()).origin===base ? route.continue() : route.abort());
  const errors = [];
  page.on("pageerror",err=>errors.push(err.message.slice(0,120)));
  const panel = page.locator(".document-study:visible");
  const button = name=>panel.getByRole("button",{name,exact:typeof name==="string"});
  function capture(name) {return page.screenshot({path:path.join(out,"pdf-"+name+".png")});}
  try {
    await page.goto(base+"/",{waitUntil:"domcontentloaded"});
    await panel.locator("summary").click();
    const saved = () => page.evaluate(async()=>{
      const response=await fetch("/gateway/study-context/materials",{cache:"no-store"});
      if (!response.ok) throw new Error("Cannot verify study context");
      return response.json();
    });
    const before = await saved();
    await panel.locator('input[type="file"]').setInputFiles({
      name:"Astronomy.pdf",mimeType:"application/pdf",buffer:fs.readFileSync(path.join(out,"synthetic.pdf"))});
    let release;
    const pending = new Promise(resolve=>{release=resolve;});
    await page.route(base+"/gateway/study-context/materials/library/documents/step",async route=>{
      await pending;
      await route.continue();
    },{times:1});
    await button("Index PDF").click();
    try {await button("Pause").click();} finally {release();}
    await panel.getByText("12 of 25 pages searchable",{exact:true}).waitFor();
    await panel.getByLabel("Search indexed pages").fill("telescope");
    await button("Search").click();
    await panel.getByText(/At search time, 12 of 25/).waitFor();
    await panel.getByText(/No matches in the searchable pages/).waitFor();
    await capture("partial");
    await button("PDFs").click();
    await button(/Astronomy.pdf/).click();
    await panel.getByText("12 of 25 pages searchable",{exact:true}).waitFor();
    await button("Resume indexing").click();
    await panel.getByText("25 of 25 pages searchable",{exact:true}).waitFor();
    await panel.getByLabel("First page").fill("21");
    await panel.getByLabel("Search indexed pages").fill("crimson telescope");
    await button("Search").click();
    const hit = button(/Page 23/);
    await hit.waitFor();
    await capture("results");
    await hit.click();
    await panel.locator("mark").waitFor();
    assert.match(await panel.locator("mark").textContent(),/crimson telescope/);
    const original = await panel.getByRole("link",{name:/Open original PDF/}).getAttribute("href");
    assert.match(original,/^\/native\/tutor\/files\/library\/[^/]+\/download\?dt_workspace=#page=23$/);
    const fetched = await page.evaluate(async path=>{
      const response=await fetch(path,{cache:"no-store"});
      if(!response.ok) return null;
      return Array.from(new Uint8Array(await response.arrayBuffer()));
    },original);
    assert.deepEqual(Buffer.from(fetched),fs.readFileSync(path.join(out,"synthetic.pdf")));
    for (const width of [1440,390]) {
      await page.setViewportSize({width,height:900});
      await panel.scrollIntoViewIfNeeded();
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
      assert(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
      await capture("page-"+width);
    }
    await button("Results").click();
    await button("PDFs").click();
    await button(/Astronomy.pdf/).click();
    await panel.getByText("25 of 25 pages searchable",{exact:true}).waitFor();
    assert.deepEqual(await saved(),before);
    assert.deepEqual(errors,[]);
  } catch(error) {
    await capture("failure");
    console.log("PDF test", (await panel.allTextContents()).join("").slice(0,380), errors);
    throw error;
  } finally {await browser.close();}
}
run(...process.argv.slice(2)).catch(err=>{console.error(err);process.exitCode=1;});
