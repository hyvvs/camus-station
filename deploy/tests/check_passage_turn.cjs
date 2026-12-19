// The disposable ten-service stack on port 18107 only. No user browser state.
const assert = require("node:assert/strict");
const path = require("node:path");
const fs = require("node:fs");
const {chromium} = require(require.resolve("playwright", {paths:[__dirname, __dirname+"/../../upstream/deeptutor/web"]}));

async function check(base,out) {
  assert(["http://shell.localhost:18107","http://localhost:18107"].includes(base));
  const {chat} = JSON.parse(fs.readFileSync(path.join(out,"recording.json"),"utf8"));
  const stage = JSON.parse(fs.readFileSync(path.join(out,"stage.json"),"utf8"));
  const browser=await chromium.launch({executablePath:process.env.CAMUS_HEADLESS_BROWSER,headless:true,
    args:["--no-proxy-server","--disable-background-networking","--host-resolver-rules=MAP shell.localhost 127.0.0.1"]});
  try {
    for(const [lesson,width] of [[false,390],[true,1440]]) {
      const page=await browser.newPage({serviceWorkers:"block",viewport:{width,height:900},
        colorScheme:lesson?"light":"dark"});
      page.setDefaultTimeout(16000);
      await page.route("**/*",route=>new URL(route.request().url()).origin===base?route.continue():route.abort());
      const errors=[], sent=[];
      page.on("pageerror",error=>errors.push(error.message.slice(0,100)));
      page.on("response",response=>{
        const url=new URL(response.url()).pathname;
        if(url.includes("/materials/library/turn/")) sent.push([url.split("/").pop(),response.status()]);
      });
      const panel=page.locator("dialog .document-study:visible");
      const button=name=>panel.getByRole("button",{name,exact:typeof name==="string"});
      try {
        await page.goto(base+(lesson?"/classroom/"+stage:"/chat/"+chat+"?dt_workspace="),{waitUntil:"domcontentloaded"});
        const launch=page.getByRole("button",{name:"Study a passage",exact:true});
        await launch.click();
        await button(/Lens seminar/).click();
        await panel.getByText("2 of 2 segments searchable",{exact:true}).waitFor();
        await panel.getByLabel("First segment").fill("2");
        await panel.getByLabel("Search indexed pages").fill("Refraction");
        await button("Search").click();
        await button(/Refraction through a lens/).click();
        const section=panel.locator(".passage-turn");
        await section.getByRole("textbox").fill("What happens to the light?");
        if(lesson)await section.getByRole("checkbox").check();
        await button("Review request").click();
        await section.getByText(/study-a/).waitFor();
        assert.deepEqual(sent,[["review",200]]);
        await button(lesson?"Create exercise":"Find answer").click();
        await section.getByText(lesson?"Fill in the blank":"From this passage",{exact:true}).waitFor();
        const close=page.getByRole("button",{name:"Close dialog",exact:true});
        const inView=async el=>el.evaluate(node=>{
          const rect=node.getBoundingClientRect();
          return rect.top>=0 && rect.bottom<=innerHeight &&
            node.contains(document.elementFromPoint(rect.left+rect.width/2,rect.top+rect.height/2));
        });
        assert(await inView(close));
        if(lesson){
          assert(!(await panel.locator(".pdf-page").isVisible()));
          await section.getByText("Reveal answer").click();
          await panel.locator(".pdf-page").waitFor();
          assert((await section.locator("details").innerText()).includes("Refraction"));
        }
        assert.equal(await section.locator("blockquote").innerText(),(lesson?"_____":"Refraction")+" through a lens");
        assert.equal(await section.getByText("Separate background").count(),lesson?1:0);
        assert.deepEqual(sent,[["review",200],["generate",200]]);
        assert(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1 && el.closest("dialog").scrollWidth<=el.closest("dialog").clientWidth+1));
        await button("Another question").scrollIntoViewIfNeeded();
        assert(await inView(close));
        await page.screenshot({path:path.join(out,"passage-"+width+".png")});
        await page.keyboard.press("Escape");
        await panel.waitFor({state:"detached"});
        await launch.click();
        await button(/Lens seminar/).waitFor();
        assert.equal(await panel.locator(".passage-turn").count(),0);
        assert.deepEqual(errors,[]);
        console.log("Reviewed passage and closed view",width);
      } catch(error) {
        await page.screenshot({path:path.join(out,"passage-failure.png")});
        console.log("Passage fixture",width,errors,sent,(await panel.allTextContents()).join("").slice(-400));
        throw error;
      } finally {await page.close();}
    }
  } finally {await browser.close();}
}
check(...process.argv.slice(2)).catch(error=>{console.error(error);process.exitCode=1;});
