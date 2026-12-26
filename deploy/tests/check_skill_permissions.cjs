// Only for the disposable starter installed in check_fresh_runtime.
const {chromium}=require(require.resolve("playwright",{paths:[__dirname,__dirname+"/../../upstream/deeptutor/web"]}));
const assert=require("node:assert/strict");
const path=require("node:path");
async function run(base,out,sid){
  assert(["http://shell.localhost:18107","http://localhost:18107"].includes(base));
  assert.match(sid,/^camus_[a-f0-9]{32}$/);
  const browser=await chromium.launch({headless:true,executablePath:process.env.CAMUS_HEADLESS_BROWSER,
    args:["--no-proxy-server","--disable-background-networking","--host-resolver-rules=MAP shell.localhost 127.0.0.1"]});
  // Request interception otherwise leaves Accept-Language unset. Classroom
  // correctly falls back to its native default when no locale is supplied.
  const context=await browser.newContext({serviceWorkers:"block",locale:"en-US",viewport:{width:1440,height:900}});
  const page=await context.newPage();
  page.setDefaultTimeout(12500);
  await page.route("**/*",route=>new URL(route.request().url()).origin===base ? route.continue() : route.abort());
  const messages=[],events=[];
  page.on("websocket",socket=>{
    socket.on("framesent",({payload})=>{
      if(typeof payload==="string" && payload.includes("_camus_skill_choices"))messages.push(JSON.parse(payload));
    });
    socket.on("framereceived",({payload})=>{
      if(typeof payload==="string" && messages.length)events.push(JSON.parse(payload));
    });
  });
  const go=url=>page.goto(base+url,{waitUntil:"domcontentloaded"});
  const button=(panel,name)=>panel.getByRole("button",{name,exact:true}).click();
  const status=(panel,text)=>panel.getByText(text,{exact:true}).waitFor();
  async function showRecovery(client){
    const indicator=client.getByTitle("Unfinished skill draft",{exact:true});
    const form=client.locator("[data-camus-recovery]:visible");
    await indicator.or(form).first().waitFor();
    if(await indicator.isVisible())await indicator.click();
    await form.waitFor();
  }
  async function checkLayout(panel,name){
    for(const width of [1440,390,320]){
      await page.setViewportSize({width,height:900});
      if(name==="resume")await showRecovery(page);
      if(name==="chat"){
        // The native layout mounts a different toolbar at the phone breakpoint.
        await page.reload({waitUntil:"domcontentloaded"});
        const menu=page.locator(".camus-skill-menu:visible");
        await status(menu.locator(":scope > summary"),"Blocked");
        await menu.locator(":scope > summary").click();
        await panel.locator(":scope > summary").click();
        await status(panel,"Blocked here");
      }
      const controls=panel.locator(["version-actions","incoming","competing","independent"].includes(name)?"pre:visible,code:visible,select:visible":["workers","catalog","partial-search"].includes(name)?"summary:visible,button:visible,select:visible,input:visible":"summary:visible,button:visible");
      const target=name==="switch-recovery"?page.getByText(/^study-sample · Selected version is active/):
        name==="workers"?panel.getByRole("combobox",{name:"Messaging channels"}):
        name==="independent"?panel.getByText("Saved",{exact:true}):
        name==="publisher"?panel.getByText(/^Original GitHub publisher verified/):
        name==="incoming"?panel.getByText("Installed",{exact:true}):name==="pins"?panel.getByText("a".repeat(40),{exact:true}):["search","catalog","partial-search"].includes(name)?panel.getByLabel("Skill search"):
        name==="inactive-files"?panel.getByText("Python · 24 bytes",{exact:true}):controls.last();
      await target.evaluate(button=>button.scrollIntoView({block:"center",behavior:"instant"}));
      for(const field of await controls.all()){
        const box=await field.boundingBox();
        assert(box && box.x>=-1 && box.x+box.width<=width+1,name+" overflow at "+width);
      }
      await page.screenshot({path:path.join(out,"access-"+name+"-"+width+".png")});
    }
    if(name!=="chat")await page.setViewportSize({width:1440,height:900});
  }
  try{
    await go("/skills");
    await button(page,"Add skill");
    const importer=page.locator("details").filter({has:page.getByText("Install a skill package",{exact:true})}).last();
    await importer.locator(":scope > summary").click();
    const pinned=importer.getByText("Trusted GitHub versions",{exact:true});
    await pinned.click();
    await status(importer,"No trusted GitHub versions in General.");
    const pinsUrl="**/gateway/skill-library/imports/pins";
    const previewUrl="**/gateway/skill-library/imports/preview";
    const token="b".repeat(64),commit="a".repeat(40);
    await page.route(pinsUrl,route=>route.fulfill({json:[{repo:"demo/practice",commit,identity:"12.24",token}]}));
    await button(importer,"Refresh trusted versions");
    await status(importer,commit);
    let attempts=0;
    await page.route(previewUrl,route=>{
      assert.deepEqual(route.request().postDataJSON(),{pin:token});
      attempts++;
      return route.fulfill({status:409,json:{detail:"Source approval changed. Reopen trusted versions."}});
    });
    await checkLayout(importer,"pins");
    assert.equal(attempts,0);
    await button(importer,"Preview "+commit.slice(0,12));
    await status(importer,"Source approval changed. Reopen trusted versions.");
    assert.equal(attempts,1);
    await page.unroute(pinsUrl);
    await page.unroute(previewUrl);
    await button(importer,"Refresh trusted versions");
    await status(importer,"No trusted GitHub versions in General.");
    await pinned.click();
    await importer.getByText("Find skills online",{exact:true}).click();
    const search=importer.getByLabel("Skill search");
    const api="**/gateway/skill-library/imports/search";
    let searches=0;
    await page.route(api,route=>{
      assert.deepEqual(route.request().postDataJSON(),{query:"spaced practice"});
      searches++;
      return route.fulfill({json:{results:[{repo:"demo/practice",source:"https://github.com/demo/practice",
        identity:"12.24",description:"Space out review sessions"}],partial:false}});
    });
    await search.fill("spaced practice");
    assert.equal(searches,0);
    await search.press("Enter");
    await status(importer,"demo/practice");
    assert.equal(searches,1);
    await checkLayout(importer,"search");
    await page.unroute(api);
    const sourcePicker=importer.getByRole("combobox",{name:"Search source"});
    const listed={name:"spaced-practice",source:"https://skills.sh/demo/practice/spaced-practice"};
    await sourcePicker.selectOption("both");
    assert.equal(await importer.getByText("demo/practice",{exact:true}).count(),0);
    let watchChoice;
    await page.route(api,route=>{
      assert.deepEqual(route.request().postDataJSON(),{directory:"both",query:"spaced practice"});
      searches++;
      return route.fulfill({json:{results:[
        {repo:"demo/practice",source:"https://github.com/demo/practice",identity:"12.24",installed:1,staged:1,skills:[listed]},
        {repo:"another/repo",skills:[{...listed,source:"https://skills.sh/another/repo/spaced-practice"}]}
      ],partial:false}});
    });
    assert.equal(searches,1);
    await button(importer,"Search");
    const findRow=importer.getByRole("group",{name:"demo/practice",exact:true});
    await findRow.waitFor();
    assert.equal(await importer.getByText("spaced-practice",{exact:true}).count(),2);
    await status(findRow,"1 installed · 1 staged");
    await checkLayout(importer,"catalog");
    await page.route(previewUrl,route=>{
      watchChoice=route.request().postDataJSON();
      return route.fulfill({status:409,json:{detail:"This search result changed. Search again."}});
    });
    await button(findRow,"Review spaced-practice from demo/practice");
    await status(importer,"This search result changed. Search again.");
    assert.deepEqual(watchChoice,{source:listed.source,identity:"12.24"});
    await page.unroute(previewUrl);
    const detailRoute="**/gateway/skill-library/imports/details";
    const moved="practice-"+"a".repeat(40)+"/guides/practice/SKILL.md";
    const movedSource="github.com/demo/practice#12.24@"+"a".repeat(40);
    await page.route(previewUrl,route=>route.fulfill({json:{token:"b".repeat(32),paths:[moved],
      source:movedSource,labels:[],entries:["e".repeat(64)],archiveRef:"c".repeat(64),previewRef:"d".repeat(64)}}));
    await page.route(detailRoute,route=>route.fulfill({json:{name:listed.name,selected:moved,
      publisherVerified:true,registered:"staged",folderChange:{previous:"practice/SKILL.md",incoming:"guides/practice/SKILL.md"},
      compatibility:"Instructions only",source:movedSource,digest:"c".repeat(64),instructions:"Practice.",
      files:["SKILL.md"],warnings:[],notices:[],staged:true,blocked:"This version is already in Skills."}}));
    await button(findRow,"Review spaced-practice from demo/practice");
    await status(importer,"Original GitHub publisher verified · Staged update");
    await status(importer,"guides/practice/SKILL.md");
    assert.equal(await importer.getByRole("button",{name:"Stage update"}).count(),0);
    await checkLayout(importer,"publisher");
    await button(importer,"Close review");
    await page.unroute(detailRoute);
    await page.unroute(previewUrl);
    console.log("Publisher, staged version and renamed folder review passed");
    await page.unroute(api);
    await page.route(api,route=>route.fulfill({json:{results:[{repo:"demo/practice",skills:[listed]}],
      partial:true,unavailable:["github"]}}));
    await search.press("Enter");
    await importer.getByText(/^GitHub search unavailable/).waitFor();
    assert.equal(await importer.getByText("spaced-practice",{exact:true}).count(),1);
    await checkLayout(importer,"partial-search");
    let heldPreview;
    const slowPreview=new Promise(resolve=>{heldPreview=resolve;});
    await page.route(previewUrl,route=>{heldPreview(route);});
    await button(findRow,"Review spaced-practice from demo/practice");
    const interruptedPreview=await slowPreview;
    assert.deepEqual(interruptedPreview.request().postDataJSON(),{source:listed.source});
    await button(importer,"Cancel preview");
    await interruptedPreview.abort().catch(()=>{});
    await page.unroute(previewUrl);
    await page.unroute(api);
    await sourcePicker.selectOption("skills.sh");
    await search.fill("");
    assert(await importer.getByRole("button",{name:"Search",exact:true}).isDisabled());
    await search.fill("practice");
    await page.route(api,route=>{
      assert.deepEqual(route.request().postDataJSON(),{directory:"skills.sh",query:"practice"});
      return route.fulfill({status:502,json:{detail:"skills.sh search is unavailable. Try again or open a local package."}});
    });
    await search.press("Enter");
    await status(importer,"skills.sh search is unavailable. Try again or open a local package.");
    await page.unroute(api);
    console.log("Explicit directories, grouped duplicates, changed publisher and partial search preserved local controls");
    let heldLookup;
    const stalled=new Promise(resolve=>{heldLookup=resolve;});
    await page.route(api,route=>{heldLookup(route);});
    await button(importer,"Search");
    const interruptedSearch=await stalled;
    const archive=importer.locator("input[accept^='.zip']");
    assert((await archive.getAttribute("accept")).includes(".skill"));
    assert(await archive.isEnabled());
    await archive.setInputFiles(path.join(out,"sample.tgz"));
    await importer.getByText(/^Converted from TAR/).waitFor();
    await interruptedSearch.fulfill({json:{results:[{repo:"late/result"}]}}).catch(()=>{});
    await page.unroute(api);
    assert.equal(await importer.getByText("late/result",{exact:true}).count(),0);
    console.log("Local archive review succeeded during a stalled directory request with late results ignored");
    await importer.getByRole("button",{name:/study-sample/}).click();
    await importer.getByLabel("MIT",{exact:true}).check();
    await importer.getByLabel(/I verified the origin/).check();
    await page.reload({waitUntil:"domcontentloaded"});
    await button(page,"Add skill");
    await importer.locator(":scope > summary").click();
    await button(importer,"Resume import");
    await importer.getByLabel("MIT",{exact:true}).waitFor();
    assert(!await importer.getByLabel("MIT",{exact:true}).isChecked());
    assert(!await importer.getByLabel(/I verified the origin/).isChecked());
    assert(!await page.locator("#personal-skill").isVisible());
    await checkLayout(importer,"recovered-import");
    // Simulate an expired service preview, then supply the original bytes again.
    await page.reload({waitUntil:"domcontentloaded"});
    await button(page,"Add skill");
    await importer.locator(":scope > summary").click();
    const expiredPreview="**/gateway/skill-library/imports/resume";
    await page.route(expiredPreview,route=>route.fulfill({status:409,json:{detail:"Choose the same archive again."}}));
    await button(importer,"Resume import");
    await status(importer,"Choose the same archive again.");
    await page.unroute(expiredPreview);
    await archive.setInputFiles(path.join(out,"sample.tgz"));
    await importer.getByLabel("MIT",{exact:true}).waitFor();
    assert.equal(await importer.getByRole("button",{name:/study-sample/}).getAttribute("aria-pressed"),"true");
    assert(!await importer.getByLabel("MIT",{exact:true}).isChecked());
    assert(!await importer.getByLabel(/I verified the origin/).isChecked());
    console.log("Recovered package choice from a live preview and again from matching bytes without approvals");
    await button(importer,"Close review");
    await archive.setInputFiles({name:"sample.skill",mimeType:"application/zip",
      buffer:require("node:fs").readFileSync(path.join(out,"sample.zip"))});
    const filter=importer.getByLabel(/Filter by name, purpose or path/);
    await filter.fill("vocabulary");
    await status(importer,"alternate");
    assert.equal(await importer.getByText("study-sample",{exact:true}).count(),0);
    await importer.getByRole("button",{name:/alternate/}).click();
    await importer.getByText("Inactive files (1)",{exact:true}).click();
    await importer.locator("bdi").filter({hasText:/^run\.py$/}).waitFor();
    await status(importer,"Python · 24 bytes");
    assert(!(await importer.innerText()).includes("INACTIVE_FIXTURE_CONTENT"));
    await checkLayout(importer,"inactive-files");
    console.log("Inactive executable inventory inspected without loading program contents");
    await importer.getByLabel("MIT",{exact:true}).check();
    await importer.getByLabel(/I verified the origin/).check();
    await filter.fill("unmatched");
    await status(importer,"No matching skills in this package.");
    assert.equal(await importer.getByRole("button",{name:"Install package"}).count(),0);
    await filter.fill("demo study");
    await checkLayout(importer,"choices");
    await importer.getByRole("button",{name:/study-sample/}).click();
    await importer.getByText("Inactive files (1)",{exact:true}).waitFor({state:"detached"});
    assert.equal(await importer.getByLabel("MIT",{exact:true}).isChecked(),false);
    await importer.getByLabel("MIT",{exact:true}).check();
    await importer.getByLabel(/I verified the origin/).check();
    await importer.getByText("Review launcher fields",{exact:true}).click();
    await importer.getByText("/review",{exact:true}).waitFor();
    await importer.getByText("--chapter",{exact:true}).waitFor();
    await importer.getByText("Contrast $1 with $2.",{exact:true}).waitFor();
    await checkLayout(importer,"import");
    const conflicting="**/gateway/skill-library/imports/install";
    await page.route(conflicting,route=>route.fulfill({status:409,json:{detail:"Review changed."}}),{times:1});
    await button(importer,"Install and review another");
    await importer.getByText(/^This review is out of date/).waitFor();
    assert.equal(await importer.getByLabel("MIT",{exact:true}).count(),0);
    await button(importer,"Resume import");
    await importer.getByLabel("MIT",{exact:true}).waitFor();
    assert(!await importer.getByLabel("MIT",{exact:true}).isChecked());
    assert(!await importer.getByLabel(/I verified the origin/).isChecked());
    assert(!await importer.getByRole("button",{name:"Install and review another"}).isEnabled());
    await importer.getByLabel("MIT",{exact:true}).check();
    await importer.getByLabel(/I verified the origin/).check();
    await button(importer,"Install and review another");
    await status(page,"study-sample · Installed off in General.");
    await importer.getByRole("button",{name:/alternate/}).click();
    await importer.getByLabel("MIT",{exact:true}).waitFor();
    assert.equal(await importer.getByLabel("MIT",{exact:true}).isChecked(),false);
    assert.equal(await importer.getByRole("button",{name:"Install package",exact:true}).isEnabled(),false);
    await button(importer,"Close review");
    await archive.setInputFiles(path.join(out,"sample.zip"));
    await status(importer,"1 remaining · 1 in Skills");
    assert.equal(await importer.getByRole("button",{name:/study-sample/}).count(),0);
    await button(importer,"Show all entries");
    await importer.getByRole("button",{name:/study-sample.*Installed/}).waitFor();
    assert.equal(await importer.getByLabel("MIT",{exact:true}).count(),0);
    await button(importer,"Show remaining");
    await checkLayout(importer,"remaining");
    await button(importer,"Close review");
    await button(page,"Close form");
    console.log("Stale confirmation cleared, resupplied collection showed remaining work and preserved explicit review");
    console.log("The next skill in the same archive required its own review");
    await page.getByText(/^Package · Off in General/).click();
    await page.getByText("Package contents and origin",{exact:true}).click();
    await button(page,"Review installed files");
    await status(page,"Local ZIP");
    await checkLayout(page.locator("details").filter({has:page.getByText("Package contents and origin",{exact:true})}).last(),"portable");
    const staleFiles=[];
    const watchFile=file=>staleFiles.push(file.suggestedFilename());
    page.on("download",watchFile);
    await page.route("**/gateway/skill-library/imports/export",async route=>{
      const zip=require("node:fs").readFileSync(path.join(out,"sample.zip"));
      const digest=require("node:crypto").createHash("sha256").update(zip).digest("hex");
      await route.fulfill({contentType:"application/zip",headers:{"X-Camus-Archive-SHA256":digest},
        body:zip.subarray(0,zip.length-3)});
    },{times:1});
    await button(page,"Download .skill");
    await status(page,"Export interrupted. Review the files again to retry.");
    assert.equal(await page.getByRole("button",{name:"Download .skill"}).count(),0);
    await button(page,"Review installed files");
    await status(page,"Local ZIP");
    page.off("download",watchFile);
    assert.deepEqual(staleFiles,[]);
    const download=page.waitForEvent("download");
    await button(page,"Download .skill");
    const copy=await download;
    assert.equal(copy.suggestedFilename(),"study-sample.skill");
    await copy.saveAs(path.join(out,"study-sample.skill"));
    await button(page,"Add skill");
    const bytes=require("node:fs").readFileSync(path.join(out,"change.zip")).toString("base64");
    await importer.getByText(/^Drop one ZIP/).evaluate((area,body)=>{
      const dataTransfer=new DataTransfer();
      dataTransfer.items.add(new File([Uint8Array.from(atob(body),ch=>ch.charCodeAt(0))],"change.zip",{type:"application/zip"}));
      area.dispatchEvent(new DragEvent("drop",{dataTransfer,bubbles:true,cancelable:true}));
    },bytes);
    await importer.getByText("Compare with installed version",{exact:true}).click();
    const incoming=importer.getByRole("region",{name:"Incoming changes"});
    assert.deepEqual((await incoming.locator("pre").allTextContents()).map(text=>text.split("\n").at(-1)),
      ["Ask for a worked example.","Ask for a second example."]);
    await status(incoming,"Practice");
    await status(incoming,"Discuss");
    assert.equal(await incoming.getByText("Contrast",{exact:true}).count(),0);
    await checkLayout(incoming,"incoming");
    await importer.getByLabel("MIT",{exact:true}).check();
    await importer.getByLabel(/I verified the origin/).check();
    await button(importer,"Stage update");
    await status(page,"study-sample · Update staged for review.");
    const entry=page.getByRole("listitem").filter({has:page.getByRole("heading",{name:"study-sample",exact:true})});
    const open=async()=>{
      const toggle=entry.getByText(/^Package · Off in General/);
      await toggle.waitFor();
      if(!await toggle.evaluate(summary=>summary.parentElement.open))await toggle.click();
    };
    await open();
    await button(page,"Review update");
    await button(page,"Compare instructions");
    const comparison=page.getByRole("region",{name:"Version history"});
    await comparison.getByText("Selected version",{exact:true}).waitFor();
    assert.deepEqual((await comparison.locator("pre").allTextContents()).map(text=>text.split("\n").at(-1)),
      ["Ask for a worked example.","Ask for a second example."]);
    await comparison.getByText("Package actions changed.",{exact:true}).waitFor();
    assert.deepEqual((await comparison.locator("bdi").allTextContents()).filter(v=>["Practice","Discuss"].includes(v)),["Practice","Discuss"]);
    await checkLayout(comparison,"version-actions");
    // Discard the first request before it reaches the gateway. A fresh read
    // should restore the review, never submit the switch on the user's behalf.
    const switchPath="**/gateway/skill-library/packages/manage";
    let switchSubmissions=0;
    await page.route(switchPath,route=>{
      assert.equal(route.request().postDataJSON().action,"switch");
      switchSubmissions++;
      return route.abort("connectionreset");
    });
    await button(page,"Apply update");
    await page.getByText(/^study-sample · Switch unconfirmed. Current version/).waitFor();
    assert.equal(switchSubmissions,1);
    await button(entry,"Resume update review");
    await comparison.getByText("Selected version",{exact:true}).waitFor();
    await page.unroute(switchPath);
    // Let the real atomic write commit, then replace the document before
    // its acknowledgement reaches the submitting tab.
    await page.route(switchPath,route=>{switchSubmissions++;return route.continue();});
    await page.evaluate(()=>{
      // Keep the request on the browser's own loopback resolver. Only delay
      // delivery to this document, leaving the server response observable.
      const send=window.fetch.bind(window);
      window.fetch=async (...args)=>{
        const reply=await send(...args);
        return new URL(reply.url).pathname==="/gateway/skill-library/packages/manage"
          ? new Promise(()=>{}) : reply;
      };
    });
    const switchCommit=page.waitForResponse(r=>r.url()===base+"/gateway/skill-library/packages/manage");
    await button(page,"Apply update");
    assert.equal((await switchCommit).status(),200);
    await page.reload({waitUntil:"domcontentloaded"});
    await page.getByText(/^study-sample · Selected version is active/).waitFor();
    assert.equal(switchSubmissions,2);
    assert.equal(await entry.getByRole("button",{name:"Resume update review"}).count(),0);
    await checkLayout(entry,"switch-recovery");
    await page.unroute(switchPath);
    console.log("Lost switch before submission and after commit recovered without replay");
    await open();
    await button(page,"Review rollback");
    await button(page,"Compare instructions");
    await comparison.getByText("Selected version",{exact:true}).waitFor();
    assert.deepEqual((await comparison.locator("pre").allTextContents()).map(text=>text.split("\n").at(-1)),
      ["Ask for a second example.","Ask for a worked example."]);
    const refreshed=page.waitForResponse(r=>r.request().method()==="GET" && r.url().includes("/skill-library?"));
    await button(page,"Roll back");
    await refreshed;
    await open();
    await button(page,"Review update");
    await button(page,"Cancel");
    await button(page,"Add skill");
    if(!await importer.evaluate(n=>n.open))await importer.locator(":scope > summary").click();
    await archive.setInputFiles(path.join(out,"alternate-update.zip"));
    await importer.getByLabel("MIT",{exact:true}).check();
    await importer.getByLabel(/I verified the origin/).check();
    await importer.getByText("Compare with installed version",{exact:true}).click();
    const reference=importer.getByRole("combobox",{name:"Compare incoming with"});
    await reference.selectOption({index:1});
    await status(incoming,"Edited differently in both copies");
    await status(incoming,"Saved");
    assert.equal(await incoming.locator("code").filter({hasText:"SKILL.md"}).count(),1);
    const savedRef=await reference.inputValue();
    const versionLabel=incoming.locator("summary").filter({hasText:"Saved"});
    await versionLabel.click();
    await status(incoming,savedRef);
    await versionLabel.click();
    await incoming.getByText(savedRef,{exact:true}).waitFor({state:"hidden"});
    assert.deepEqual((await incoming.locator("pre").allTextContents()).map(text=>text.split("\n").at(-1)),
      ["Ask for a second example.","Use a contrasting example."]);
    assert(!await importer.getByLabel("MIT",{exact:true}).isChecked());
    assert(!await importer.getByLabel(/I verified the origin/).isChecked());
    await checkLayout(incoming,"independent");
    await reference.selectOption({index:0});
    await status(incoming,"Installed");
    await importer.getByLabel("MIT",{exact:true}).check();
    await importer.getByLabel(/I verified the origin/).check();
    console.log("Compared incoming edits to a saved version and the active copy with a fresh confirmation");
    const staged=page.waitForResponse(r=>r.request().method()==="GET" && r.url().includes("/skill-library?"));
    await button(importer,"Stage update");
    await staged;
    await status(page,"study-sample · Update staged for review.");
    await open();
    const reviews=page.getByRole("button",{name:/^Review update · /});
    await reviews.nth(1).waitFor();
    assert.equal(new Set(await reviews.allTextContents()).size,2);
    await reviews.nth(1).click();
    const baseline=comparison.getByRole("combobox",{name:"Compare with"});
    await baseline.selectOption({index:1});
    await button(comparison,"Compare instructions");
    await status(comparison,"Saved version");
    assert.equal(await comparison.getByText("Contrast",{exact:true}).count(),0);
    await button(comparison,"Show all actions");
    assert.equal(await comparison.getByText("Contrast",{exact:true}).count(),2);
    await button(comparison,"Hide unchanged actions");
    assert.deepEqual((await comparison.locator("pre").allTextContents()).map(text=>text.split("\n").at(-1)),
      ["Ask for a second example.","Use a contrasting example."]);
    await checkLayout(comparison,"competing");
    const chosenBase=await baseline.inputValue();
    const another=await page.context().newPage();
    await another.route("**/*",route=>new URL(route.request().url()).origin===base?route.continue():route.abort());
    await another.goto(base+"/skills",{waitUntil:"domcontentloaded"});
    await button(another,"Resume update review");
    const freshReview=another.getByRole("region",{name:"Version history"});
    await status(freshReview,"Saved version");
    assert.equal(await freshReview.getByLabel("Compare with").inputValue(),chosenBase);
    await another.close();
    console.log("New tab reconstructed the staged comparison without a form or approval");
    await page.reload({waitUntil:"domcontentloaded"});
    const rechecked=page.waitForResponse(r=>r.url()===base+"/gateway/skill-library/packages/compare");
    await button(page,"Resume update review");
    assert.equal((await rechecked).status(),200);
    await status(comparison,"Saved version");
    assert.equal(await baseline.inputValue(),chosenBase);
    assert.deepEqual((await comparison.locator("pre").allTextContents()).map(text=>text.split("\n").at(-1)),
      ["Ask for a second example.","Use a contrasting example."]);
    console.log("Tab restored comparison references and re-read both staged versions");
    await baseline.selectOption({index:0});
    await button(comparison,"Compare instructions");
    await status(comparison,"Current version");
    assert.deepEqual((await comparison.locator("pre").allTextContents()).map(text=>text.split("\n").at(-1)),
      ["Ask for a worked example.","Use a contrasting example."]);
    await button(page,"Cancel");
    console.log("Compared two staged alternatives and the active copy without switching");
    await button(page,"Enable in General");
    await status(page,"study-sample · Enabled in General.");
    const general=page.locator("#skill-permissions:visible");
    await general.locator(":scope > summary").click();
    await button(general,"Allow instructions");
    await button(general,"Confirm");
    await entry.getByRole("button",{name:"Use in Chat",exact:true}).waitFor();
    assert.equal(await entry.getByRole("button",{name:"Use in Classroom",exact:true}).count(),
      process.env.CAMUS_TEST_PACKAGE_CLASSROOM==="1"?1:0);
    const earlier=await browser.newPage({serviceWorkers:"block",locale:"en-US"});
    earlier.setDefaultTimeout(15000);
    await earlier.route("**/*",route=>new URL(route.request().url()).origin===base?route.continue():route.abort());
    await earlier.goto(base+"/skills",{waitUntil:"domcontentloaded"});
    const priorEntry=earlier.getByRole("listitem").filter({has:earlier.getByRole("heading",{name:"study-sample",exact:true})});
    const oldActions=earlier.waitForResponse(r=>r.url()===base+"/gateway/skill-library/guidance/tutor/actions");
    await button(priorEntry,"Use in Chat");
    const oldPin=(await (await oldActions).json()).find(r=>r.title==="study-sample");
    assert(oldPin);
    const oldForm=earlier.locator('[data-camus-skill-offer="tutor"]:visible');
    const oldText="Keep this unfinished question in its original tab";
    await oldForm.getByLabel("Study topic").fill(oldText);
    // Same owner in separate tabs. Keep real composer selections and their text
    // open while the managing tab replaces, withdraws and reinstalls this skill.
    const upload={name:"lesson.txt",mimeType:"text/plain",buffer:Buffer.from("A small lesson on evidence.")};
    async function holdSend(client,chat,input,body,notice){
      const files=chat?client.locator('input[type=file][accept*="image/*"][multiple]').first():
        client.getByTestId("pro-launch-panel").locator('input[type=file]').first();
      await files.setInputFiles(upload);
      await client.getByText(upload.name,{exact:false}).first().waitFor();
      await client.evaluate(chat=>{
        // Pause the final native wire write after the picker has approved it.
        // The real service makes the decision after a second tab changes it.
        if(chat){
          const send=WebSocket.prototype.send;
          WebSocket.prototype.send=function(data){
            if(typeof data==="string" && data.includes("_camus_skill_choices") && !window.releasePost){
              window.first=JSON.parse(data);
              window.releasePost=()=>send.call(this,data);
              return;
            }
            return send.call(this,data);
          };
        }else{
          const send=window.fetch;
          window.fetch=async (url,init)=>{
            if(url==="/api/agent/sessions" && init?.method==="POST" && !window.releasePost){
              window.first=JSON.parse(init.body);
              await new Promise(resolve=>window.releasePost=resolve);
            }
            return send(url,init);
          };
        }
      },chat);
      if(chat)await input.press("Enter");
      else await client.getByTestId("pro-launch-start").click();
      await client.waitForFunction(()=>!!window.releasePost);
      const first=await client.evaluate(()=>window.first);
      if(chat){
        assert(first.client_submission_id);
        assert.equal(first.attachments?.[0]?.filename,upload.name);
      }else assert.equal(first.materialIds?.length,1);
      console.log("Paused attached "+(chat?"Chat":"Classroom")+" send before admission");
      return async()=>{
        const result=chat?null:client.waitForResponse(r=>r.request().method()==="POST" && r.url()===base+"/api/agent/sessions");
        await client.evaluate(()=>{window.releasePost();});
        if(chat){
          const failed=client.locator('[data-unsent=true]').last();
          await failed.waitFor();
          await client.getByText(upload.name,{exact:false}).first().waitFor();
          const sibling=await client.context().newPage();
          sibling.setDefaultTimeout(12500);
          let replays=0;
          await sibling.route("**/*",route=>new URL(route.request().url()).origin===base ? route.continue() : route.abort());
          sibling.on("websocket",socket=>socket.on("framesent",({payload})=>{
            if(typeof payload==="string" && payload.includes("client_submission_id"))replays++;
          }));
          sibling.on("request",r=>{if(r.method()==="POST" && r.url().includes("submission-replacement"))replays++;});
          const stale=sibling.locator('[data-unsent=true]').last();
          const workspace=process.env.CAMUS_TEST_SEND_WORKSPACE;
          if(workspace){
            assert.match(workspace,/^ws_[a-f0-9]{32}$/);
            await sibling.goto(base+"/chat?dt_workspace="+workspace,{waitUntil:"domcontentloaded"});
            await sibling.locator("textarea:visible").first().waitFor();
            assert.equal(new URL(sibling.url()).searchParams.get("dt_workspace"),workspace);
            assert.equal(await stale.count(),0);
            assert.equal(await sibling.getByText(upload.name,{exact:false}).count(),0);
            console.log("Named workspace kept the interrupted General Chat and file out of view");
          }
          const originalUrl=new URL(client.url());
          originalUrl.searchParams.set("dt_workspace","");
          await sibling.goto(originalUrl.href,{waitUntil:"domcontentloaded"});
          await stale.waitFor();
          await sibling.getByText(upload.name,{exact:false}).first().waitFor();
          console.log("Reopened Chat tab retained the interrupted draft and original file");
          client.on("response",response=>{
            if(response.request().method()==="POST" && response.url().includes("submission-replacement"))
              console.log("Native replacement status",response.status());
          });
          for(const approve of [false,true]){
            const dialog=client.waitForEvent("dialog");
            const receipt=approve && client.waitForResponse(r=>r.request().method()==="POST" && new URL(r.url()).pathname.endsWith("/sessions/submission-replacement"));
            const click=button(failed,"Retry");
            const review=await dialog;
            const copy=review.message();
            if(approve)await review.accept();else await review.dismiss();
            await click;
            assert(copy.includes("study-sample") && !copy.includes(oldPin.id),copy);
            if(!approve){
              assert(await failed.isVisible());
              continue;
            }
            const accepted=await receipt;
            const data=accepted.request().postDataJSON();
            assert.equal(data.original_submission_id,first.client_submission_id);
            assert.notEqual(data.request.client_submission_id,first.client_submission_id);
            assert.deepEqual(data.request.attachments,first.attachments);
            assert.deepEqual(data.request.skills,[]);
            assert(!data.request.config?._camus_skill_choices);
            assert(accepted.ok(),"Chat replacement "+accepted.status());
            await failed.waitFor({state:"hidden"});
          }
          if(await stale.isVisible()){
            await button(stale,"Retry");
            await sibling.getByText("This draft changed or moved. Reopen the conversation to check it.",{exact:true}).waitFor();
          }
          assert.equal(replays,0);
          await sibling.close();
          console.log("Stale Chat tab could not resend a replacement accepted elsewhere");
          console.log("Rejected Chat send preserved attachment through cancel and confirmed replacement");
        }else{
          assert.equal((await result).status(),409);
          await notice.waitFor();
          assert((await input.innerText()).includes(body));
          await input.locator('[data-chip="skill"]').waitFor();
          await client.getByText(upload.name,{exact:false}).first().waitFor();
          console.log("Refused Classroom send kept text, chip and attachment");
        }
        await client.context().close();
      };
    }
    async function heldDraft(engine,submit=false){
      // A new Chat tab shares its local draft. Give the submitted copies
      // independent browser storage so the original editors stay open.
      const client=submit?await (await browser.newContext({serviceWorkers:"block",locale:"en-US",viewport:{width:1440,height:900}})).newPage():
        await context.newPage();
      client.setDefaultTimeout(15000);
      await client.route("**/*",route=>new URL(route.request().url()).origin===base?route.continue():route.abort());
      let sends=0;
      client.on("websocket",socket=>socket.on("framesent",({payload})=>{
        if(typeof payload==="string" && payload.includes("start_turn"))sends++;
      }));
      client.on("request",r=>{
        if(r.method()==="POST" && r.url()===base+"/api/agent/sessions")sends++;
      });
      const chat=engine==="tutor";
      await client.goto(base+"/skills",{waitUntil:"domcontentloaded"});
      const item=client.getByRole("listitem").filter({has:client.getByRole("heading",{name:"study-sample",exact:true})});
      if(!chat)await client.addLocatorHandler(client.getByTestId("workspace-tour-skip"),async skip=>skip.click());
      await button(item,chat?"Use in Chat":"Use in Classroom");
      const form=client.locator('[data-camus-skill-offer="'+engine+'"]:visible');
      const body="Keep this "+engine+" draft and its line breaks.";
      await form.getByLabel("Study topic").fill(body);
      const request=client.waitForResponse(r=>r.url()===base+"/gateway/skill-library/select");
      await button(form,"Add to draft");
      const receipt=await (await request).json();
      assert.equal(receipt.id,oldPin.id);
      assert.equal(receipt.versionRef,oldPin.versionRef);
      await form.waitFor({state:"hidden"});
      const input=chat?client.locator("textarea:visible").first():client.getByTestId("pro-launch-prompt");
      const text=()=>chat?input.inputValue():input.innerText();
      const notice=client.locator("[data-camus-draft-access]:visible");
      await input.waitFor();
      if(!chat)await input.locator('[data-chip="skill"]').waitFor();
      assert((await text()).includes(body));
      await notice.waitFor({state:"hidden"});
      if(!chat)assert(await client.getByTestId("pro-launch-start").isEnabled());
      if(submit){
        console.log("Independent draft ready in "+engine);
        return holdSend(client,chat,input,body,notice);
      }
      // Exercise the visibility watcher with a transient connection loss.
      // Recovery of the exact activation should not force a new selection.
      await client.evaluate(()=>window.dispatchEvent(new Event("offline")));
      await status(notice,"Can’t check skill access. Reconnect to send.");
      assert((await text()).includes(body));
      if(!chat)assert(!await client.getByTestId("pro-launch-start").isEnabled());
      await client.evaluate(()=>window.dispatchEvent(new Event("online")));
      await notice.waitFor({state:"hidden"});
      assert((await text()).includes(body));
      if(!chat)assert(await client.getByTestId("pro-launch-start").isEnabled());
      console.log("Same activation recovered after offline event in "+engine);
      return async phase=>{
        await status(notice,"study-sample is unavailable.");
        assert((await text()).includes(body));
        assert(!(await text()).includes(oldPin.id),engine+" raw skill handle after "+phase);
        if(!chat)assert(!await client.getByTestId("pro-launch-start").isEnabled());
        if(phase==="update"){
          await input.press("Enter");
          assert((await text()).includes(body));
        }
        if(phase==="reinstall"){
          for(const width of [1440,390,320]){
            await client.setViewportSize({width,height:900});
            await status(notice,"study-sample is unavailable.");
            await notice.scrollIntoViewIfNeeded();
            if(chat && width===320){
              const title=client.locator('.dt-chat-head [class~="group/title"]:visible');
              const bounds=await title.boundingBox();
              assert(bounds && bounds.width>=95 && bounds.x>=0 && bounds.x+bounds.width<=width+1,
                "Chat title squeezed by skill count "+JSON.stringify(bounds));
            }
            const action=notice.getByRole("button",{name:"Remove from draft",exact:true});
            const box=await action.boundingBox();
            assert(box && box.x>=-1 && box.x+box.width<=width+1 && box.y>=0 && box.y+box.height<=901,engine+" "+width+" "+JSON.stringify(box));
            await client.screenshot({path:path.join(out,"draft-"+engine+"-"+width+".png")});
          }
          await button(notice,"Remove from draft");
          await notice.waitFor({state:"hidden"});
          assert((await text()).includes(body));
          if(!chat){
            assert.equal(await input.locator('[data-chip="skill"]').count(),0);
            assert(await client.getByTestId("pro-launch-start").isEnabled());
          }
          await client.close();
        }
        assert.equal(sends,0);
      };
    }
    const destinations=process.env.CAMUS_TEST_PACKAGE_CLASSROOM==="1"?["tutor","classroom"]:["tutor"];
    const heldDrafts=await Promise.all(destinations.map(engine=>heldDraft(engine)));
    const waiting=await Promise.all(destinations.map(engine=>heldDraft(engine,true)));
    const libraryPost=(action,data,expected=200)=>page.evaluate(async ({action,data,expected})=>{
      const {csrfToken}=await (await fetch("/gateway/auth/csrf",{cache:"no-store"})).json();
      const r=await fetch("/gateway/skill-library/"+action,{method:"POST",
        headers:{"Content-Type":"application/json","X-CSRF-Token":csrfToken},body:JSON.stringify(data)});
      if(r.status!==expected)throw Error(action+" "+r.status);
      return r.json();
    },{action,data,expected});
    const receipts=[];
    for(const kind of destinations){
      const saved={kind,text:"A private "+kind+" example\nFrom the first activation."};
      const {id,revision}=await libraryPost("saved/save",saved);
      receipts.push({saved,ref:{id,revision}});
    }
    async function checkpoint(phase){
      for(const check of heldDrafts)await check(phase);
      for(const {ref,saved} of receipts){
        const copy=await libraryPost("saved/open",ref);
        assert.equal(copy.text,saved.text);
        assert.equal(copy.kind,saved.kind);
        await libraryPost("select",{engine:saved.kind,id:oldPin.id,layer:"package",workspace:"",confirm:null},409);
        if(phase==="reinstall")await libraryPost("saved/remove",ref);
      }
      console.log("Drafts intact, stale picks refused and saved copies matched at "+phase);
    }
    await entry.getByText(/^Package · On in General/).click();
    await reviews.first().click();
    await button(page,"Apply update");
    await status(page,"study-sample · Version changed. Enable it when you’re ready.");
    for(const release of waiting)await release();
    await checkpoint("update");
    await open();
    const rollback=entry.getByRole("button",{name:/^Review rollback · /});
    const restoredRef=(await rollback.innerText()).split(" · ").at(-1);
    await rollback.click();
    const rollbackList=page.waitForResponse(r=>r.request().method()==="GET" && r.url().includes("/skill-library?"));
    await button(page,"Roll back");
    await rollbackList;
    await status(entry,"Package · Off in General · "+restoredRef);
    await open();
    await button(entry,"Enable in General");
    await status(page,"study-sample · Enabled in General.");
    if(!await general.evaluate(p=>p.open))await general.locator(":scope > summary").click();
    await button(general,"Allow instructions");
    await button(general,"Confirm");
    await entry.getByRole("button",{name:"Use in Chat",exact:true}).waitFor();
    await checkpoint("rollback");
    await earlier.evaluate(()=>window.dispatchEvent(new Event("focus")));
    await status(oldForm,"This skill changed or is unavailable. Your draft is kept here.");
    assert(!await oldForm.getByRole("button",{name:"Add to draft"}).isEnabled());
    assert.equal(await oldForm.getByLabel("Study topic").inputValue(),oldText);
    console.log("Rollback and fresh approval left older invitation intact and inactive");
    await entry.getByLabel("Start study-sample with").selectOption("review");
    if(process.env.CAMUS_TEST_PACKAGE_CLASSROOM==="1"){
      const availability=base+"/gateway/engines/classroom/availability";
      await page.route(availability,route=>route.fulfill({json:{agentRuntime:false}}));
      try{
        await button(entry,"Use in Classroom");
        await status(entry,"Classroom needs the workbench and agent service. Check Settings.");
        assert.equal(await entry.getByLabel("Start study-sample with").inputValue(),"review");
        await button(page,"Refresh skills");
        await status(entry,"Classroom · enable the workbench and agent service in Settings.");
        assert.equal(await entry.getByRole("button",{name:"Use in Classroom",exact:true}).count(),0);
        await entry.getByRole("button",{name:"Use in Chat",exact:true}).waitFor();
        await checkLayout(entry,"one-destination");
      }finally{await page.unroute(availability);}
      await button(page,"Refresh skills");
      await entry.getByRole("button",{name:"Use in Classroom",exact:true}).waitFor();
      await entry.getByLabel("Start study-sample with").selectOption("review");
      console.log("Agent outage kept Chat available and restored Classroom without a package change");
    }
    const pathBefore=page.url();
    const actionsUrl=base+"/gateway/skill-library/guidance/tutor/actions";
    await page.route(actionsUrl,route=>route.fulfill({json:[]}));
    await button(entry,"Use in Chat");
    await status(entry,"This skill or action changed. Refresh Skills to check the current version.");
    assert.equal(page.url(),pathBefore);
    assert.equal(await entry.getByLabel("Start study-sample with").inputValue(),"review");
    await page.unroute(actionsUrl);
    console.log("Destination change before navigation preserved the selected command");
    await button(entry,"Use in Chat");
    const invitation=page.locator('[data-camus-skill-offer="tutor"]:visible');
    const gate=()=>page.waitForResponse(r=>r.url()===base+"/gateway/skill-library/select");
    assert.equal(await invitation.getByRole("combobox",{name:"Skill action"}).inputValue(),"review");
    const action=invitation.getByRole("combobox",{name:"Skill action"});
    await action.selectOption("contrast");
    await invitation.getByLabel(/^Argument 1/).fill("a first idea");
    await invitation.getByLabel(/^Argument 2/).fill("a second idea");
    const rendered="Contrast a first idea with a second idea.";
    await invitation.getByText(rendered,{exact:true}).waitFor();
    await page.reload({waitUntil:"domcontentloaded"});
    const recovery=page.locator("[data-camus-recovery]:visible");
    await page.getByTitle("Unfinished skill draft",{exact:true}).waitFor();
    assert.equal(await recovery.count(),0);
    await checkLayout(recovery,"resume");
    // The phone toolbar unmounts after resize. Wait for the new desktop
    // tray to advertise the same draft before opening it.
    await page.getByTitle("Unfinished skill draft",{exact:true}).waitFor();
    await showRecovery(page);
    await page.route(actionsUrl,route=>route.fulfill({json:[]}));
    await button(recovery,"Resume skill draft");
    await recovery.getByRole("alert").waitFor();
    assert.equal(await invitation.count(),0);
    assert.equal(messages.length,0);
    await page.unroute(actionsUrl);
    await button(recovery,"Resume skill draft");
    await invitation.getByText(rendered,{exact:true}).waitFor();
    assert.equal(await action.inputValue(),"contrast");
    assert.equal(await invitation.getByLabel(/^Argument 2/).inputValue(),"a second idea");
    assert.equal(messages.length,0);
    console.log("Recovered interrupted command fields without sending");
    async function changedWhileEditing(form,engine,preview,label){
      const url=base+"/gateway/skill-library/guidance/"+engine+"/actions";
      const changed=form.getByText("This skill changed or is unavailable. Your draft is kept here.",{exact:true});
      const refresh=()=>page.evaluate(()=>window.dispatchEvent(new Event("camus:skills-refresh")));
      const rows=await page.evaluate(async url=>(await fetch(url)).json(),url);
      assert(rows.length>0);
      // Test both a changed pin and a real withdrawal from the catalogue.
      await page.route(url,route=>route.fulfill({json:label==="invitation"?
        rows.map(row=>({...row,versionRef:"sha256:"+"e".repeat(64)})):[]}));
      try{
        await refresh();
        await changed.waitFor();
        assert(!await form.getByRole("button",{name:"Add to draft"}).isEnabled());
        await status(form,preview);
        await page.screenshot({path:path.join(out,"changed-"+label+".png")});
      }finally{await page.unroute(url);}
      await refresh();
      await changed.waitFor({state:"detached"});
      await status(form,preview);
      assert(await form.getByRole("button",{name:"Add to draft"}).isEnabled());
      console.log("Draft retained during replacement and recovery",label);
    }
    await changedWhileEditing(invitation,"tutor",rendered,"invitation");
    await action.selectOption("");
    await invitation.getByLabel("Study topic").fill("/book:check_notes --help");
    await invitation.getByText("--source_book",{exact:true}).waitFor();
    assert.equal(await invitation.getByRole("button",{name:"Add to draft"}).isEnabled(),false);
    await checkLayout(invitation,"command-help");
    await button(invitation,"Use this action");
    await invitation.getByLabel(/^Topic/).fill("a first idea");
    await invitation.getByLabel(/^Source book/).fill("Example book");
    const grouped="Read a first idea with Example book.";
    await status(invitation,grouped);
    await action.selectOption("");
    await invitation.getByLabel("Study topic").fill("/conn");
    await invitation.getByRole("button",{name:"/connect · Connect",exact:true}).click();
    await invitation.getByLabel(/^Topic/).fill("a first idea");
    await invitation.getByLabel(/^Source book/).fill("Example book");
    const connected="Study a first idea.\nConnect Example book with a first idea.";
    assert.equal(await invitation.getByLabel("Draft preview").textContent(),connected);
    await action.selectOption("review");
    await button(invitation,"Add to draft");
    await invitation.getByRole("alert").waitFor();
    await invitation.getByLabel(/^Chapter/).fill("4");
    await invitation.getByRole("combobox",{name:"Focus"}).selectOption("Practice");
    const prompt="Review chapter (review)\nChapter: 4\nFocus: Practice";
    await invitation.getByLabel("Draft preview").filter({hasText:"Focus: Practice"}).waitFor();
    assert.equal(await invitation.getByLabel("Draft preview").textContent(),prompt);
    const invited=gate();
    await button(invitation,"Add to draft");
    const original=await (await invited).json();
    assert.equal(original.review,"package-instructions");
    assert.notEqual(original.versionRef,oldPin.versionRef);
    assert.notEqual(original.id,oldPin.id);
    assert.equal(await oldForm.getByLabel("Study topic").inputValue(),oldText);
    assert.equal(await page.evaluate(()=>Object.keys(sessionStorage).filter(key=>key.startsWith("camus.skills.tab.v1.")).length),0);
    await invitation.waitFor({state:"hidden"});
    assert((await page.locator("textarea:visible").first().inputValue()).includes(prompt));
    const choices=page.locator(".camus-skill-menu:visible");
    await choices.locator(":scope > summary").click();
    const active=choices.getByRole("option",{name:/^study-sample/});
    await choices.getByRole("option",{name:/^study-sample/,selected:true}).waitFor();
    await active.click();
    await choices.getByRole("option",{name:/^study-sample/,selected:false}).waitFor();
    async function directCommand(menu){
      const commands=menu.locator("[data-camus-commands]");
      await commands.getByRole("button",{name:"/book:check_notes · study-sample",exact:true}).click();
      const actionList=commands.getByRole("combobox",{name:"Skill action"});
      assert.equal(await actionList.inputValue(),"book:check_notes");
      await actionList.selectOption("");
      const topic=commands.getByLabel("Study topic");
      await topic.fill("/book:check_notes --help");
      await commands.getByText("--source_book",{exact:true}).waitFor();
      await topic.press("Enter");
      assert(!await commands.getByRole("button",{name:"Add to draft"}).isEnabled());
      await topic.fill('/book/check_notes "a first idea" --source_book Example book');
      await status(commands,grouped);
      const action=commands.getByRole("button",{name:"Add to draft"});
      await action.scrollIntoViewIfNeeded();
      const bounds=await action.boundingBox();
      assert(bounds && bounds.y>=0 && bounds.y+bounds.height<=900);
      const engine=await commands.locator("[data-camus-skill-offer]").getAttribute("data-camus-skill-offer");
      await changedWhileEditing(commands,engine,grouped,engine);
      console.log("Direct picker locale",engine,await page.locator("html").getAttribute("lang"));
      await page.screenshot({path:path.join(out,"direct-"+engine+".png")});
      const approval=gate();
      await button(commands,"Add to draft");
      return approval;
    }
    const plainPick=gate();
    await active.click();
    assert.deepEqual(await (await plainPick).json(),original);
    await choices.getByRole("option",{name:/^study-sample/,selected:true}).waitFor();
    await active.click();
    await choices.getByRole("option",{name:/^study-sample/,selected:false}).waitFor();
    const searchActions=choices.locator("[data-tray-search]");
    await choices.getByText("Skill commands",{exact:true}).click();
    await choices.getByRole("button",{name:/^study-sample/}).click();
    await button(choices,"Dismiss");
    await searchActions.fill("/book/check_notes");
    const picked=directCommand(choices);
    const decision=await (await picked).json();
    assert.equal(decision.review,"package-instructions");
    assert.deepEqual(decision,original);
    const updated=await page.locator("textarea:visible").first().inputValue();
    assert(updated.includes(prompt) && updated.includes(grouped));
    assert.equal(messages.length,0);
    console.log("Direct Chat command preserved the existing topic and did not send");
    await choices.locator(":scope > summary").click();
    await choices.getByRole("option",{name:/^study-sample/,selected:true}).waitFor();
    await choices.locator(":scope > summary").click();
    const editor=page.locator("textarea:visible").first();
    await editor.fill("Use a short example.");
    await editor.press("Enter");
    for(let i=0;i<100 && !events.some(e=>e.turn_id || e.type==="error");i++)await page.waitForTimeout(100);
    assert.deepEqual(messages[0]?.config._camus_skill_choices,[{id:decision.id,layer:"package",versionRef:decision.versionRef}]);
    assert(!JSON.stringify(events).includes("A selected skill changed"),"Imported guidance denied at Chat admission");
    assert(events.some(e=>e.turn_id),JSON.stringify(events.map(e=>[e.type,Object.keys(e)]).slice(0,5)));
    console.log("Imported instructions admitted to ordinary Chat");
    await go("/skills");
    if(process.env.CAMUS_TEST_PACKAGE_CLASSROOM==="1"){
      const course=await page.evaluate(async()=>{
        const res=await fetch("/api/stages",{method:"POST",headers:{"Content-Type":"application/json"},
          body:JSON.stringify({name:"Recovery seminar"})});
        if(res.status!==201)throw Error("Isolated course creation "+res.status);
        return (await res.json()).stage;
      });
      await button(entry,"Use in Classroom");
      const tour=page.getByTestId("workspace-tour-skip");
      await page.addLocatorHandler(tour,async skip=>skip.click());
      const draft=page.getByTestId("pro-launch-prompt");
      const offer=page.locator('[data-camus-skill-offer="classroom"]:visible');
      await offer.getByLabel("Study topic").fill('/contrast "a first idea" "a second idea"');
      await offer.getByText(rendered,{exact:true}).waitFor();
      await page.reload({waitUntil:"domcontentloaded"});
      await button(recovery,"Resume skill draft");
      await offer.getByText(rendered,{exact:true}).waitFor();
      assert.equal(await draft.locator('[data-chip="skill"]').count(),0);
      console.log("Recovered Classroom question without changing the native prompt");
      await offer.getByLabel("Study topic").fill("/connect 'a first idea' 'Example book'");
      assert.equal(await offer.getByLabel("Draft preview").textContent(),connected);
      await offer.getByLabel("Study topic").fill('/book/check_notes "a first idea" --source_book Example book');
      await status(offer,grouped);
      console.log("Grouped Chat form and Classroom mixed arguments produced identical drafts");
      await offer.getByLabel("Study topic").fill("/review --chapter 4 --focus Practice");
      await offer.getByLabel("Draft preview").filter({hasText:"Focus: Practice"}).waitFor();
      assert.equal(await offer.getByLabel("Draft preview").textContent(),prompt);
      await button(offer,"Dismiss");
      await draft.fill("A short study session");
      await page.getByTestId("pro-launch-skill").click();
      await page.getByTestId("workbench-skill-option-"+decision.id).waitFor();
      await page.keyboard.type("check");
      const approval=directCommand(page.getByTestId("workbench-skill-menu"));
      assert.equal((await (await approval).json()).versionRef,decision.versionRef);
      const chip=draft.locator('[data-chip="skill"]');
      await chip.waitFor();
      assert((await chip.innerText()).includes("study-sample"));
      assert(!(await draft.innerText()).includes(decision.id));
      assert((await draft.innerText()).includes("A short study session"));
      assert((await draft.innerText()).includes(grouped));
      assert(!(await draft.innerText()).includes("/check"));
      console.log("Direct Classroom command kept the chip, prior text and Chat preview");
      const start=page.getByTestId("pro-launch-start");
      const submitted=()=>page.waitForResponse(r=>r.request().method()==="POST" && r.url()===base+"/api/agent/sessions");
      await page.getByTestId("pro-launch-panel").locator("input[type=file]").first().setInputFiles(upload);
      await page.getByText(upload.name,{exact:false}).first().waitFor();
      await draft.press("Control+End");
      await page.keyboard.type(" @Recovery");
      await page.getByTestId("workbench-course-option-"+course.id).click();
      assert((await draft.innerText()).includes(course.name));
      const disposable={...upload,name:"temporary.txt",buffer:Buffer.from("A separate disposable file.")};
      await page.getByTestId("pro-launch-panel").locator("input[type=file]").first().setInputFiles(disposable);
      await page.getByText(disposable.name,{exact:false}).first().waitFor();
      await page.evaluate(()=>{
        const set=Storage.prototype.setItem;
        Storage.prototype.setItem=function(key,value){
          if(this===sessionStorage && key.startsWith("camus.delivery.") && value.startsWith("{"))
            throw new DOMException("Test quota","QuotaExceededError");
          return set.call(this,key,value);
        };
        const send=window.fetch;
        window.fetch=async (url,init)=>{
          if(url==="/api/agent/sessions" && init?.method==="POST"){
            window.beforeAdmission=JSON.parse(init.body);
            throw new TypeError("Simulated interruption before delivery");
          }
          return send(url,init);
        };
      });
      const notice=page.locator("[data-camus-delivery]:visible").first();
      await start.click();
      await notice.waitFor();
      const interrupted=await page.evaluate(()=>window.beforeAdmission);
      assert.equal(interrupted.materialIds.length,2);
      assert.equal(interrupted.courseRefs[0].stageId,course.id);
      assert(await page.evaluate(()=>Object.keys(sessionStorage).some(k=>
        k.startsWith("camus.delivery.") && sessionStorage.getItem(k)?.startsWith("gzip:"))));
      await page.reload({waitUntil:"domcontentloaded"});
      await draft.waitFor();
      await button(notice,"Check delivery");
      const removed=await page.evaluate(async body=>{
        // Only expire the fresh, uniquely named synthetic upload.
        for(const id of body.materialIds){
          const url="/api/materials/"+encodeURIComponent(id);
          const file=await (await fetch(url)).json();
          if(file.material.originalName!=="temporary.txt")continue;
          const deleted=await fetch(url,{method:"DELETE"});
          const response=await fetch("/api/agent/sessions",{method:"POST",headers:{"Content-Type":"application/json"},
            body:JSON.stringify({...body,camusAttempt:crypto.randomUUID()})});
          return [deleted.status,response.status,(await response.json()).errorCode];
        }
      },interrupted);
      assert.deepEqual(removed,[204,410,"CAMUS_MATERIAL_MISSING"]);
      await button(notice,"Restore draft");
      await status(notice,"An attachment expired or was removed.");
      assert.equal(await chip.count(),0);
      await page.setViewportSize({width:320,height:800});
      await notice.scrollIntoViewIfNeeded();
      assert(await notice.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
      await page.screenshot({path:path.join(out,"delivery-review-320.png")});
      // Interleave a type/erase with a delayed read. The empty composer at
      // the end is a new edit, not permission to insert an old draft.
      await page.evaluate(id=>{
        const send=window.fetch;
        let count=0;
        window.fetch=async (url,init)=>{
          const response=await send(url,init);
          if(url!=="/api/stages/"+id || !response.ok)return response;
          if(++count===1){
            await new Promise(resolve=>{window.releaseCourse=resolve;});
          }else if(count===2){
            const doc=await response.json();
            return Response.json({...doc,outline:{generationComplete:false,outlines:[{}]}});
          }
          return response;
        };
      },course.id);
      await button(notice,"Restore without missing files");
      await page.waitForFunction(()=>!!window.releaseCourse);
      await draft.press("x");
      assert((await draft.innerText()).includes("x"));
      await draft.press("Backspace");
      await page.evaluate(()=>window.releaseCourse());
      await notice.locator("button:enabled").first().waitFor();
      assert.equal(await chip.count(),0);
      assert.equal((await draft.innerText()).trim(),"");
      await button(notice,"Restore without missing files");
      await status(notice,"Course save incomplete. Try again.");
      assert.equal(await chip.count(),0);
      assert.equal((await draft.innerText()).trim(),"");
      await button(notice,"Restore without missing files");
      await page.setViewportSize({width:1440,height:900});
      await chip.waitFor();
      await status(notice,"Draft restored. Reattach missing files before sending.");
      assert((await draft.innerText()).includes(grouped));
      await page.getByText(upload.name,{exact:false}).first().waitFor();
      await page.screenshot({path:path.join(out,"delivery-expired.png")});
      // A second client saves and restores the original title. Its edit
      // remains visible through the monotonic revision alone. Use the same
      // synthetic owner with independent storage and no tab-local draft.
      const pin=await page.evaluate(token=>{
        const name=Object.keys(sessionStorage).find(key=>key.endsWith("."+token+".revision"));
        return name && sessionStorage.getItem(name);
      },interrupted.camusAttempt);
      assert.match(pin,/^camus\.send\.[0-9a-f]{64}$/);
      const peer=await browser.newContext({serviceWorkers:"block",locale:"en-US",storageState:{cookies:await context.cookies(base),origins:[]}});
      const {recoverReferences}=await import("../../apps/shell/continuous/classroom-choices.mjs");
      const verify=()=>recoverReferences(interrupted,()=>"",async path=>{
        const result=await page.evaluate(async path=>{
          const res=await fetch(path,{cache:"no-store",redirect:"error",signal:AbortSignal.timeout(8500)});
          return [res.status,await res.text()];
        },path);
        return new Response(result[1],{status:result[0]});
      },pin);
      try{
        assert.equal((await verify()).courses[0].stageId,course.id);
        const editor=await peer.newPage();
        await editor.route("**/*",route=>new URL(route.request().url()).origin===base ? route.continue() : route.abort());
        await editor.goto(base+"/skills",{waitUntil:"domcontentloaded",timeout:12500});
        for(const name of ["Parallel course edit",course.name]){
          const result=await editor.evaluate(async ({name,id})=>{
            const res=await fetch("/api/stages/"+id,{method:"PATCH",headers:{"Content-Type":"application/json"},
              body:JSON.stringify({name}),redirect:"error",signal:AbortSignal.timeout(8500)});
            return res.status;
          },{name,id:course.id});
          assert.equal(result,200);
        }
        await assert.rejects(verify(),{code:"reference"});
        assert((await draft.innerText()).includes(grouped));
        await chip.waitFor();
      }finally{await peer.close();}
      console.log("Kept newer edits, retried an incomplete save and detected an independent client's rename and undo");
      await button(notice,"Dismiss");
      await notice.waitFor({state:"hidden"});
      console.log("Reopened Classroom kept the prompt, version and surviving file after explicit expired-file review");
      await page.evaluate(()=>{
        const send=window.fetch;
        window.fetch=async (url,init)=>{
          const response=await send(url,init);
          if(url==="/api/agent/sessions" && init?.method==="POST" && !window.lostSession && response.ok){
            window.lostSession=(await response.json()).id;
            throw new TypeError("Simulated lost reply");
          }
          return response;
        };
      });
      const lost=submitted();
      await start.click();
      const originalJob=await lost;
      assert.equal(originalJob.status(),202);
      await page.waitForFunction(()=>!!window.lostSession);
      await chip.waitFor();
      assert((await draft.innerText()).includes(grouped));
      await page.getByText(upload.name,{exact:false}).first().waitFor();
      const reopened=await context.newPage();
      reopened.setDefaultTimeout(12500);
      await reopened.route("**/*",route=>new URL(route.request().url()).origin===base ? route.continue() : route.abort());
      let writes=0;
      reopened.on("request",r=>{if(r.method()==="POST" && r.url()===base+"/api/agent/sessions")writes++;});
      await reopened.addLocatorHandler(reopened.getByTestId("workspace-tour-skip"),async skip=>skip.click());
      const review=reopened.locator("[data-camus-delivery]:visible").first();
      const classroomUrl=new URL(page.url());
      const workspace=process.env.CAMUS_TEST_SEND_WORKSPACE;
      if(workspace){
        classroomUrl.searchParams.set("dt_workspace",workspace);
        const checked=reopened.waitForResponse(r=>new URL(r.url()).pathname==="/gateway/skill-library/draft-context");
        await reopened.goto(classroomUrl.href,{waitUntil:"domcontentloaded"});
        await reopened.getByTestId("pro-launch-prompt").waitFor();
        await (await checked).finished();
        assert.equal(new URL(reopened.url()).searchParams.get("dt_workspace"),workspace);
        assert.equal(await review.count(),0);
        console.log("Named workspace hid the General Classroom delivery reminder");
      }
      classroomUrl.searchParams.set("dt_workspace","");
      await reopened.goto(classroomUrl.href,{waitUntil:"domcontentloaded"});
      await button(review,"Check delivery");
      await status(review,"Delivered.");
      assert(!(await reopened.getByTestId("pro-launch-prompt").innerText()).includes(grouped));
      await reopened.screenshot({path:path.join(out,"delivery-reopened.png")});
      await button(review,"Open conversation");
      await reopened.getByTestId("workbench-chat-composer").waitFor();
      assert.equal(writes,0);
      await notice.waitFor();
      await reopened.close();
      console.log("Second Classroom tab confirmed delivery without sharing draft text or resending");
      const id=await page.evaluate(()=>window.lostSession);
      const stage=(await originalJob.json()).stageId;
      assert(stage);
      const manifest=page.waitForResponse(r=>[course.id,stage].some(target=>
        new URL(r.url()).pathname==="/api/stages/"+target+"/manifest"));
      const ready=page.waitForResponse(r=>r.request().method()==="GET" &&
        r.url()===base+"/api/agent/sessions/"+encodeURIComponent(id));
      const submit=submitted();
      await start.click();
      const created=await submit;
      const body=created.request().postDataJSON();
      assert.equal(body.materialIds?.length,1);
      assert.match(body.camusAttempt,/^[0-9a-f-]{36}$/);
      assert.deepEqual(body,originalJob.request().postDataJSON());
      assert.deepEqual(body.courseRefs,interrupted.courseRefs);
      assert.equal(body.prompt,interrupted.prompt);
      console.log("Native course mention and prompt restored after tab quota pressure");
      assert.equal(created.status(),202);
      assert.equal((await created.json()).id,await page.evaluate(()=>window.lostSession));
      console.log("Lost Classroom reply recovered the same session and material on explicit retry");
      assert.deepEqual(created.request().postDataJSON().camusSkillChoices,[{id:decision.id,versionRef:decision.versionRef}]);
      assert.equal(created.status(),202);
      // Finish the native route transition before probing follow-ups. The launch
      // unmounts the composer and starts an event stream for the new session.
      const session=await ready;
      assert.equal(session.status(),200);
      assert.equal(await session.finished(),null);
      const composer=page.getByTestId("workbench-chat-composer");
      await composer.waitFor();
      await composer.click({trial:true});
      console.log("The accepted Classroom session reopened in the original tab");
      assert.equal((await session.json()).stageId,stage);
      const loaded=await manifest;
      assert(loaded.ok());
      assert.equal(await loaded.finished(),null);
      const count=await page.evaluate(async()=>{
        const {held}=await navigator.locks.query();
        return held.filter(lock=>lock.name.startsWith("camus.classroom.stream.")).length;
      });
      assert(count>0 && count<=4);
      console.log("Course manifest loaded beside open drafts with "+count+" streams");
      await page.screenshot({path:path.join(out,"delivery-running.png")});
      const navigation=await page.goto(base+"/skills",{waitUntil:"commit"});
      assert(navigation?.ok());
      await page.waitForLoadState("domcontentloaded");
      console.log("Skills reachable after reopening Classroom");
      const {posted,attempts}=await page.evaluate(async ({body,id})=>{
        const url="/api/agent/sessions/"+encodeURIComponent(id)+"/messages";
        const again={camusAttempt:crypto.randomUUID(),text:body.prompt,materialIds:body.materialIds,
          camusSkillChoices:body.camusSkillChoices};
        async function send(fields){
          const res=await fetch(url,{method:"POST",headers:{"Content-Type":"application/json"},
            signal:AbortSignal.timeout(15000),body:JSON.stringify(fields)});
          return [res.status,(await res.json().catch(()=>({}))).errorCode];
        }
        const results=[await send(again),await send(again),await send({...again,materialIds:[]})];
        return {posted:results,attempts:[body.camusAttempt,again.camusAttempt]};
      },{body,id});
      assert.deepEqual(posted.map(row=>row[0]),[202,202,409]);
      assert.equal(posted[2][1],"CAMUS_UNCONFIRMED");
      require("node:fs").writeFileSync(path.join(out,"delivery-fixture.private.json"),
        JSON.stringify({id,attempts}),{flag:"wx"});
      console.log("Follow-up recovered without changing the material set");
      console.log("Imported instructions reached Classroom admission at the Chat version");
    }
    // Keep the earlier, inactive draft through actual admission of new jobs.
    assert.equal(await oldForm.getByLabel("Study topic").inputValue(),oldText);
    assert(!await oldForm.getByRole("button",{name:"Add to draft"}).isEnabled());
    await earlier.reload({waitUntil:"domcontentloaded"});
    const oldRecovery=earlier.locator("[data-camus-recovery]:visible");
    await showRecovery(earlier);
    await button(oldRecovery,"Resume skill draft");
    await status(oldRecovery,oldText);
    assert.equal(await oldForm.count(),0);
    for(const width of [390,320]){
      await earlier.setViewportSize({width,height:800});
      await showRecovery(earlier);
      await status(oldRecovery,oldText);
      await oldRecovery.scrollIntoViewIfNeeded();
      assert(await oldRecovery.evaluate(node=>node.scrollWidth<=node.clientWidth+1));
      await earlier.screenshot({path:path.join(out,"draft-recovery-"+width+".png")});
    }
    await button(oldRecovery,"Discard");
    await oldRecovery.waitFor({state:"detached"});
    await earlier.close();
    console.log("Fresh launch used a new activation and preserved the old tab’s text through reload");
    await general.locator(":scope > summary").click();
    const card=general.locator("div").filter({has:page.getByText("study-sample",{exact:true})})
      .filter({has:page.getByRole("button",{name:"Revoke access",exact:true})}).last();
    await button(card,"Revoke access");
    await button(card,"Confirm");
    await status(general,"Blocked in General");
    await entry.waitFor();
    assert(!await entry.getByRole("button",{name:"Use in Chat"}).count());
    await entry.getByText(/^Package · On in General/).click();
    await checkpoint("withdrawal");
    console.log("Reviewed package picked in Chat, revoked and removed from launch choices");
    await button(entry,"Remove package");
    await button(page,"Confirm removal");
    await status(page,"study-sample · Package removed.");
    await checkpoint("removal");
    console.log("Package inspection, selection, staged drop, rollback and removal verified");
    await go("/skills");
    await button(page,"Add skill");
    await importer.locator(":scope > summary").click();
    await archive.setInputFiles(path.join(out,process.env.CAMUS_TRANSFER_FIXTURE?"transferred.skill":"study-sample.skill"));
    await importer.getByLabel("MIT",{exact:true}).waitFor();
    assert.equal(await importer.getByLabel("MIT",{exact:true}).isChecked(),false);
    assert.equal(await importer.getByLabel(/I verified the origin/).isChecked(),false);
    await importer.getByLabel("MIT",{exact:true}).check();
    await importer.getByLabel(/I verified the origin/).check();
    await button(importer,"Install package");
    await status(page,"study-sample · Installed off in General.");
    await checkpoint("reinstall");
    await button(page,"Add skill");
    const toggleImport=importer.locator(":scope > summary");
    if(!await importer.evaluate(n=>n.open))await toggleImport.click();
    await archive.setInputFiles(path.join(out,"sample.zip"));
    await importer.getByRole("button",{name:/alternate/}).click();
    await importer.getByLabel("MIT",{exact:true}).check();
    await importer.getByLabel(/I verified the origin/).check();
    await button(importer,"Install package");
    await status(page,"alternate · Installed off in General.");
    const pack=page.locator("details").filter({has:page.getByText("Export a skill pack",{exact:true})}).last();
    await pack.locator(":scope > summary").click();
    await pack.getByLabel(/^alternate/).check();
    assert(!await pack.getByRole("button",{name:"Review selected packages"}).isEnabled());
    await pack.getByLabel(/^study-sample/).check();
    await button(pack,"Review selected packages");
    await pack.getByText(/^Review alternate/).first().click();
    await pack.getByText("Inactive files (1)",{exact:true}).waitFor();
    await checkLayout(pack,"pack");
    page.on("download",watchFile);
    const packRoute="**/gateway/skill-library/imports/export-pack";
    let intercept;
    const held=new Promise(resolve=>{intercept=resolve;});
    await page.route(packRoute,route=>intercept(route),{times:1});
    await button(pack,"Download pack");
    const paused=await held;
    await button(pack,"Cancel");
    await paused.abort();
    await button(pack,"Review selected packages");
    await page.route(packRoute,route=>route.abort(),{times:1});
    await button(pack,"Download pack");
    await status(pack,"Export interrupted. Review the files again to retry.");
    await page.reload({waitUntil:"domcontentloaded"});
    await pack.locator(":scope > summary").click();
    assert(await pack.getByLabel(/^alternate/).isChecked());
    assert(await pack.getByLabel(/^study-sample/).isChecked());
    assert.equal(await pack.getByRole("button",{name:"Download pack"}).count(),0);
    await button(pack,"Review selected packages");
    await page.route("**/gateway/skill-library/imports/confirm-export",route=>route.fulfill({
      status:409,json:{detail:"Edited on second client."}
    }),{times:1});
    await button(pack,"Download pack");
    await status(pack,"A package changed. Refresh Skills and review the current versions.");
    assert.deepEqual(staleFiles,[]);
    page.off("download",watchFile);
    await button(pack,"Review selected packages");
    const packDownload=page.waitForEvent("download");
    await button(pack,"Download pack");
    const bundle=await packDownload;
    assert.equal(bundle.suggestedFilename(),"camus-skills.zip");
    await bundle.saveAs(path.join(out,"camus-skills.zip"));
    console.log("Interrupted individual and pack exports withheld partial downloads, resumed exact selections and renewed review");
    await page.reload({waitUntil:"domcontentloaded"});
    await pack.locator(":scope > summary").click();
    assert.equal(await pack.getByRole("checkbox",{checked:true}).count(),0);
    await pack.locator(":scope > summary").click();
    await button(page,"Add skill");
    if(!await importer.evaluate(n=>n.open))await toggleImport.click();
    await archive.setInputFiles(path.join(out,"camus-skills.zip"));
    await status(importer,"All entries match · 2 in Skills");
    assert.equal(await importer.getByText("Matches installed files",{exact:true}).count(),2);
    assert.equal(await importer.getByLabel(/I verified the origin/).count(),0);
    await checkLayout(importer,"reimport");
    await button(importer,"Close review");
    await button(page,"Close form");
    console.log("Reimport identified both unchanged packages without applying a duplicate update");
    const alternate=page.getByRole("listitem").filter({has:page.getByRole("heading",{name:"alternate",exact:true})});
    await alternate.getByText(/^Package · Off in General/).click();
    await button(alternate,"Remove package");
    await button(page,"Confirm removal");
    await status(page,"alternate · Package removed.");
    await button(page,"Add skill");
    if(!await importer.evaluate(n=>n.open))await toggleImport.click();
    await archive.setInputFiles(path.join(out,"camus-skills.zip"));
    await status(importer,"1 remaining · 1 in Skills");
    await importer.getByRole("button",{name:/alternate/}).waitFor();
    assert.equal(await importer.getByRole("button",{name:/study-sample/}).count(),0);
    await button(importer,"Close review");
    await button(page,"Close form");
    console.log("Reopened pack offered only the removed member and retained its installed sibling");
    await page.getByLabel("Search skills",{exact:true}).fill("study-sample");
    await entry.getByText(/^Package · Off in General/).click();
    assert.equal(await entry.getByRole("button",{name:"Use in Chat"}).count(),0);
    await button(entry,"Remove package");
    await button(page,"Confirm removal");
    await status(page,"study-sample · Package removed.");
    console.log("Portable package installed disabled after fresh review and removed");
    await go("/skills");
    await button(page,"Add skill");
    if(!await importer.evaluate(n=>n.open))await toggleImport.click();
    await archive.setInputFiles(path.join(out,process.env.CAMUS_TRANSFER_FIXTURE?"transferred.zip":"camus-skills.zip"));
    for(const name of ["study-sample","alternate"]){
      await importer.getByRole("button",{name:new RegExp(name)}).click();
      await importer.getByLabel("MIT",{exact:true}).waitFor();
      assert(!await importer.getByLabel("MIT",{exact:true}).isChecked());
    }
    await importer.getByText("Inactive files (1)",{exact:true}).waitFor();
    await button(importer,"Close review");
    console.log("Two portable leaves required independent destination review");
    await go("/skills");
    const panel=page.locator("#skill-permissions:visible");
    await panel.locator(":scope > summary").click();
    await status(panel,"Approved starter");
    if(process.env.CAMUS_CHECK_SKILL_BUILDER==="1" && process.env.CAMUS_TEST_PACKAGE_CLASSROOM==="1"){
      await button(panel,"Allow in private Partners");
      await button(panel,"Cancel");
      await button(panel,"Allow in private Partners");
      await button(panel,"Confirm");
      await panel.getByText("Prepare a Partner question",{exact:true}).click();
      await panel.getByLabel("Question",{exact:true}).fill("How do seasons change?");
      const message=await panel.getByText(/^@cs-coach-/).innerText();
      assert.match(message,/^@cs-coach-[0-9a-f]{20} How do seasons change\?$/);
      await button(panel,"Allow saving");
      await button(panel,"Confirm");
      await status(panel,"Save requested answers · Allowed");
      const save=panel.getByLabel("Save answer in Skills");
      assert(!await save.isChecked());
      await save.check();
      assert.match(await panel.getByText(/^@cs-save-/).innerText(),/^@cs-save-[0-9a-f]{20} How do seasons change\?$/);
      await button(panel,"Allow cards");
      await button(panel,"Confirm");
      await panel.getByLabel("Make a private review card").check();
      assert(!await save.isChecked());
      assert.match(await panel.getByText(/^@cs-save-card-/).innerText(),/^@cs-save-card-[0-9a-f]{20} How do seasons change\?$/);
      await panel.getByText("Worker operations",{exact:true}).click();
      const writes=panel.getByText(/^Saving files and cards/).locator("..");
      await button(writes,"Pause");
      await button(panel,"Confirm");
      await button(writes,"Resume");
      assert(!await panel.getByLabel("Make a private review card").count());
      await button(panel,"Confirm");
      await panel.getByLabel("Make a private review card").waitFor();
      await button(panel,"Revoke cards");
      await button(panel,"Confirm");
      await panel.getByText(/^@cs-coach-/).waitFor();
      const channelPicker=panel.getByRole("combobox",{name:"Messaging channels"});
      const selectChannel=name=>channelPicker.selectOption(name==="Teams"?"msteams":name.toLowerCase());
      assert.equal(await channelPicker.locator("option").count(),12);
      assert.equal(await panel.getByRole("button",{name:"Allow in Telegram"}).count(),0);
      await selectChannel("Telegram");
      await button(panel,"Allow in Telegram");
      await selectChannel("Slack");
      assert(!await panel.getByRole("button",{name:"Confirm",exact:true}).count());
      await selectChannel("Telegram");
      assert(!await panel.getByRole("button",{name:"Confirm",exact:true}).count());
      await button(panel,"Allow in Telegram");
      await button(panel,"Confirm");
      await panel.getByText("Prepare a Telegram question",{exact:true}).click();
      await panel.getByLabel("Telegram question",{exact:true}).fill("Direct question");
      assert.match(await panel.getByText(/^@cs-telegram-/).innerText(),/^@cs-telegram-[0-9a-f]{20} Direct question$/);
      for(const channel of ["Slack","Mattermost","Feishu","NapCat","WhatsApp","Zulip","Teams","WeCom","QQ","DingTalk"]){
        await selectChannel(channel);
        await button(panel,"Allow in "+channel);
        await button(panel,"Confirm");
        await button(panel,"Allow saving from "+channel);
        await button(panel,"Confirm");
        await panel.getByRole("button",{name:"Revoke saving from "+channel}).waitFor();
        const header=panel.getByText("Prepare a "+channel+" question",{exact:true});
        await header.click();
        await panel.getByLabel(channel+" question",{exact:true}).fill("Direct");
        const area=header.locator("..");
        await area.getByRole("checkbox").check();
        assert.match(await area.locator(":scope > code").innerText(),new RegExp("^@cs-save-"+(channel==="Teams"?"msteams":channel.toLowerCase())+"-[0-9a-f]{20} Direct$"));
      }
      await selectChannel("Telegram");
      assert.equal(await panel.getByLabel("Telegram question",{exact:true}).inputValue(),"Direct question");
      await button(panel,"Allow in Classroom");
      await button(panel,"Confirm");
      await status(panel,"Classroom · Allowed");
      const catalog=async()=>page.evaluate(async()=>{
        const res=await fetch("/gateway/skill-library/guidance/classroom",{cache:"no-store"});
        if(!res.ok)throw Error("Classroom guidance "+res.status);
        return res.json();
      });
      const row=(await catalog()).find(row=>row.title==="Socratic tutor");
      assert(row && !row.body && /^cs-socratic-/.test(row.id));
      await checkLayout(panel,"workers");
      await go("/settings/connections#skill-permissions");
      await button(panel,"Revoke for private Partners");
      await button(panel,"Confirm");
      await panel.getByRole("button",{name:"Allow in private Partners",exact:true}).waitFor();
      assert(!await panel.getByRole("button",{name:"Revoke saving",exact:true}).count());
      for(const channel of ["Slack","Mattermost","Feishu","NapCat","WhatsApp","Zulip","Teams","WeCom","QQ","DingTalk"]){
        await selectChannel(channel);
        await button(panel,"Revoke for "+channel);
        await button(panel,"Confirm");
        await panel.getByRole("button",{name:"Allow in "+channel,exact:true}).waitFor();
        assert(!await panel.getByRole("button",{name:"Revoke saving from "+channel}).count());
      }
      await selectChannel("Telegram");
      await button(panel,"Revoke for Telegram");
      await button(panel,"Confirm");
      await panel.getByRole("button",{name:"Allow in Telegram",exact:true}).waitFor();
      await button(panel,"Revoke for Classroom");
      await button(panel,"Confirm");
      await panel.getByRole("button",{name:"Allow in Classroom",exact:true}).waitFor();
      assert(!(await catalog()).some(value=>value.id===row.id));
      await go("/skills");
      await panel.locator(":scope > summary").click();
      await status(panel,"Approved starter");
      console.log("Separate Classroom and private Partner approvals verified in Skills and Settings");
    }
    await button(panel,"Revoke access");
    await button(panel,"Cancel");
    await status(panel,"Approved starter");
    await button(panel,"Revoke access");
    await button(panel,"Confirm");
    await status(panel,"Blocked in General");
    await page.getByRole("button",{name:"Review Socratic access"}).click();
    await checkLayout(panel,"skills");
    await go("/settings/connections#skill-permissions");
    await status(panel,"Blocked in General");
    await button(panel,"Restore default access");
    await button(panel,"Confirm");
    await status(panel,"Approved starter");
    await button(panel,"Trust all skills");
    await button(panel,"Confirm");
    await button(panel,"Ask once per skill");
    await panel.getByRole("button",{name:"Trust all skills",exact:true}).waitFor();
    await panel.getByText("Trusted sources and agents",{exact:true}).click();
    await button(panel,"Trust source");
    await button(panel,"Confirm");
    await button(panel,"Remove trust");
    await button(panel,"Confirm");
    await panel.getByRole("button",{name:"Trust source",exact:true}).waitFor();
    await checkLayout(panel,"settings");
    await go("/chat/"+sid+"?dt_workspace=");
    const menu=page.locator(".camus-skill-menu:visible");
    await menu.locator(":scope > summary").getByText("Socratic tutor",{exact:true}).waitFor();
    await menu.locator(":scope > summary").click();
    const access=menu.locator("details").filter({has:page.getByText("Skill permissions",{exact:true})});
    await access.locator(":scope > summary").click();
    await button(access,"Block in this chat");
    await status(access,"Blocked here");
    await status(menu.locator(":scope > summary"),"Blocked");
    await checkLayout(access,"chat");
    const saved=await page.evaluate(async id=>(await (await fetch("/gateway/skill-chats/native/"+id)).json()).chat,sid);
    assert.equal(saved.blocked,true);
    await go("/skill-chat?id="+encodeURIComponent(saved.chatId));
    await button(page,"View saved conversation");
    const badge=menu.locator(":scope > summary");
    await status(badge,"Blocked");
    assert.equal(new URL(page.url()).pathname,"/chat/"+sid);
    await badge.click();
    await access.locator(":scope > summary").click();
    await status(access,"Blocked here");
    await button(access,"Allow");
    await status(access,"Allowed here");
    await page.reload({waitUntil:"domcontentloaded"});
    await menu.locator(":scope > summary").getByText("Socratic tutor",{exact:true}).waitFor();
    await menu.locator(":scope > summary").click();
    await access.locator(":scope > summary").click();
    await status(access,"Allowed here");
    const second=await browser.newPage({serviceWorkers:"block",locale:"en-US"});
    await second.route("**/*",route=>new URL(route.request().url()).origin===base ? route.continue() : route.abort());
    try{
      await second.goto(base+"/chat/"+sid+"?dt_workspace=",{waitUntil:"domcontentloaded"});
      const other=second.locator(".camus-skill-menu:visible");
      await status(other.locator(":scope > summary"),"Socratic tutor");
      await other.locator(":scope > summary").click();
      const grants=other.locator("details").filter({has:second.getByText("Skill permissions",{exact:true})});
      await grants.locator(":scope > summary").click();
      await button(grants,"Block in this chat");
      await status(grants,"Blocked here");
      await page.evaluate(()=>window.dispatchEvent(new PageTransitionEvent("pageshow",{persisted:true})));
      await status(badge,"Blocked");
      await status(access,"Blocked here");
      await page.screenshot({path:path.join(out,"reopened-permissions.png")});
      await button(grants,"Allow");
      await status(grants,"Allowed here");
      await page.evaluate(()=>window.dispatchEvent(new Event("focus")));
      await status(access,"Allowed here");
      await badge.getByText("Blocked",{exact:true}).waitFor({state:"detached"});
    }finally{await second.close();}
    console.log("Verified reopening a blocked conversation and refreshing after another session changed access");
    console.log("Verified Skills, Settings and Chat grants, withdrawal, cancellation and reload at three widths");
    // Leave one installed copy, then lose the second request before it reaches the gateway.
    async function checkInterruptedCreation(){
      await go("/skills");
      const editor=page.locator("#personal-skill");
      const openEditor=async()=>{
        await button(page,"Add skill");
        await editor.getByLabel(/Keep draft in this tab/).waitFor();
      };
      const prepare=async()=>{
        await openEditor();
        await editor.getByLabel("Skill handle").fill("restart-check");
        await editor.getByLabel("Description").fill("Compare examples.");
        await editor.getByLabel("Instructions").fill("Ask for an example.");
        await editor.getByLabel("Chat",{exact:true}).check();
      };
      await prepare();
      await button(editor,"Review skill");
      await button(editor,"Confirm installation");
      await status(page,"Installed my-restart-check in Chat.");
      await prepare();
      await editor.getByLabel("Classroom",{exact:true}).check();
      await button(editor,"Review skill");
      const endpoint="**/gateway/skill-library/install";
      await page.route(endpoint,route=>route.abort("failed"));
      await button(editor,"Confirm installation");
      await editor.getByText(/^Installation interrupted/).waitFor();
      await page.unroute(endpoint);
      await page.reload({waitUntil:"domcontentloaded"});
      await openEditor();
      await status(editor,"Draft recovered");
      assert.equal(await editor.getByLabel("Instructions").inputValue(),"Ask for an example.");
      assert.equal(await editor.getByRole("checkbox",{name:/^(Chat|Classroom)$/,checked:true}).count(),2);
      assert.equal(await editor.getByRole("button",{name:"Confirm installation"}).count(),0);
      await button(editor,"Review skill");
      await editor.getByText(/Chat · Reuse matching instructions.*Classroom · Add/).waitFor();
      await button(editor,"Confirm installation");
      await status(page,"Installed my-restart-check in Chat and Classroom.");
      await openEditor();
      assert.equal(await editor.getByLabel("Skill handle").inputValue(),"");
      await editor.getByLabel("Instructions").fill("Do not retain.");
      await editor.getByLabel(/Keep draft in this tab/).uncheck();
      await page.reload({waitUntil:"domcontentloaded"});
      await openEditor();
      assert.equal(await editor.getByLabel("Instructions").inputValue(),"");
      // The first inventory can be offline. Never replace intervening edits
      // when the owner's saved draft becomes available on reconnection.
      const inventoryUrl=base+"/gateway/skill-library?dt_workspace=";
      for(const replace of [false,true]){
        await editor.getByLabel("Instructions").fill("Earlier instructions");
        await editor.getByLabel("Chat",{exact:true}).check();
        await page.route(inventoryUrl,route=>route.abort("failed"));
        await page.reload({waitUntil:"domcontentloaded"});
        await button(page,"Add skill");
        await editor.getByLabel("Instructions").fill("Typed while offline");
        await page.unroute(inventoryUrl);
        await button(page,"Refresh skills");
        await editor.getByText(/^An earlier draft is available/).waitFor();
        assert.equal(await editor.getByLabel("Instructions").inputValue(),"Typed while offline");
        await button(editor,replace?"Replace draft":"Keep draft");
        assert.equal(await editor.getByLabel("Instructions").inputValue(),replace?"Earlier instructions":"Typed while offline");
        assert.equal(await editor.getByLabel("Chat",{exact:true}).isChecked(),replace);
        await page.reload({waitUntil:"domcontentloaded"});
        await openEditor();
        assert.equal(await editor.getByLabel("Instructions").inputValue(),replace?"Earlier instructions":"Typed while offline");
      }
      console.log("Late inventory preserved offline text until an explicit choice, retained through reload");
    }
    if(process.env.CAMUS_TEST_PACKAGE_CLASSROOM==="1"){
      await checkInterruptedCreation();
      console.log("Recovered interrupted creation, reused Chat, installed Classroom and forgot the opted-out draft");
    }
  }catch(error){
    await page.screenshot({path:path.join(out,"permissions-failure.png")}).catch(()=>{});
    throw error;
  }finally{await browser.close();}
}
run(...process.argv.slice(2)).catch(e=>{console.error(e);process.exitCode=1;});
