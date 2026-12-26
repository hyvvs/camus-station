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
    for(const [lesson,width] of [[true,1440],[false,390]]) {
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
        const section=panel.getByRole("region",{name:"Passage study"});
        await section.getByRole("textbox").fill("What happens to the light?");
        if(lesson)await section.getByLabel(/Include a separate explanation/).check();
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
        const readStage=id=>page.evaluate(async key=>(await fetch("/api/stages/"+key)).json(),id);
        const original=lesson ? await readStage(stage) : null;
        let savedHref;
        await button("Another question").click();
        await section.getByLabel(lesson?"Save a new Classroom lesson":"Use in the chat composer").check();
        await button("Review request").click();
        await section.getByText(/study-a/).waitFor();
        await button(lesson?"Save lesson":"Use passage").click();
        if (lesson) {
          const link=section.getByRole("link",{name:"Open new lesson"});
          await link.waitFor();
          const href=await link.getAttribute("href");
          assert.match(href,/^\/classroom\/stage-[A-Za-z0-9_-]+$/);
          assert.notEqual(href,"/classroom/"+stage);
          savedHref=href;
          const created=await readStage(href.split("/").pop());
          assert.deepEqual(created.scenes.map(s=>s.type),["slide","quiz"]);
          assert(created.outline.generationComplete);
          assert(created.scenes.every(s=>!s.actions.length));
          assert.deepEqual(created.stage.agentIds,[]);
          assert(!/HiddenSolution|PrivateQuestion|Separate background/.test(JSON.stringify(created)));
          assert.equal(JSON.stringify(created.scenes).includes("Refraction through a lens"),true);
          assert.deepEqual((await readStage(stage)).scenes,original.scenes);
        } else {
          await button("Disconnect passage").waitFor();
          await section.getByText(/Passage connected/).waitFor();
        }
        assert.deepEqual(sent.slice(-2),lesson?[["lesson-review",200],["lesson",200]]:[["pin-review",200],["pin",200]]);
        await page.keyboard.press("Escape");
        await panel.waitFor({state:"detached"});
        if (!lesson) {
          const composer=page.locator('#merge-native-content textarea:visible, #merge-native-content [contenteditable="true"]:visible').first();
          await composer.fill("What happens to the light?");
          await composer.press("Enter");
          await page.getByText(/Selected passage · unit 2/).first().waitFor();
          await page.reload({waitUntil:"domcontentloaded"});
          const citation=page.getByText(/Selected passage · unit 2/);
          await citation.first().waitFor();
          const hint=await page.evaluate(async id=>{
            const result=await fetch("/native/tutor/api/sessions/"+id+"/ask-hint?dt_workspace=");
            if(!result.ok)throw new Error("Chat suggestion status "+result.status);
            return (await result.json()).hint;
          },chat);
          assert.equal(hint,"");
          await composer.fill("What happens to the light?");
          await composer.press("Enter");
          await citation.nth(1).waitFor();
        }
        await launch.click();
        if (!lesson) {
          await button("Disconnect passage").click();
          await button("Disconnect passage").waitFor({state:"detached"});
        }
        await button(/Lens seminar/).waitFor();
        assert.equal(await panel.locator(".passage-turn").count(),0);
        if (lesson) {
          await page.goto(base+savedHref,{waitUntil:"domcontentloaded"});
          await page.getByText("Refraction through a lens",{exact:true}).filter({visible:true}).first().waitFor();
          await page.screenshot({path:path.join(out,"passage-lesson.png")});
        }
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
