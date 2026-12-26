// Run only with check_fresh_runtime.py's synthetic fixture and a new browser profile.
const {chromium} = require(require.resolve("playwright", {paths: [__dirname, __dirname + "/../../upstream/deeptutor/web"]}));
const assert = require("node:assert/strict");
const path = require("node:path");
async function assertClearOfNavigation(page, area, name) {
  const {width,height}=page.viewportSize();
  assert(area && area.width>0 && area.height>0 && area.x>=-1 && area.y>=-1 &&
    area.x+area.width<=width+1 && area.y+area.height<=height+1,
    name+" outside viewport at "+width+": "+JSON.stringify(area));
  // Research splits the dock across the command bar and mobile footer.
  // Its display:contents wrapper has no box. Check every rendered region.
  const chrome=await page.locator("#merge-desktop-root :is(.desktop-dock,.desktop-dock nav,.dock-item,.desktop-header):visible")
    .evaluateAll(nodes=>nodes.flatMap(node=>Array.from(node.getClientRects(),r=>({
      left:r.left,right:r.right,top:r.top,bottom:r.bottom,nav:node.matches(".desktop-dock nav"),
    }))));
  assert(chrome.some(r=>r.nav),"Missing navigation");
  for(const r of chrome)assert(area.y+area.height<=r.top+1 || area.x>=r.right-1 ||
    area.y>=r.bottom-1 || area.x+area.width<=r.left+1,name+" intersects navigation at "+width+": "+JSON.stringify({area,r}));
}
async function run(base, out) {
  assert(["http://shell.localhost:18107", "http://localhost:18107"].includes(base));
  const browser = await chromium.launch({headless:true, executablePath:process.env.CAMUS_HEADLESS_BROWSER,
    args:["--no-proxy-server","--disable-background-networking","--host-resolver-rules=MAP shell.localhost 127.0.0.1"]});
  const page = await browser.newPage({serviceWorkers:"block"});
  page.setDefaultTimeout(16000);
  const sent=[], rejected=[];
  page.on("websocket",socket=>{
    socket.on("framesent",({payload})=>{
      if(typeof payload==="string" && payload.includes("_camus_skill_choices"))sent.push(JSON.parse(payload));
    });
    socket.on("framereceived",({payload})=>{
      if(typeof payload==="string" && payload.includes("A selected skill changed"))rejected.push(true);
    });
  });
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
      await assertClearOfNavigation(page, area, "Materials");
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
      assert.equal(await library.locator("form:visible").count(),0);
      for(const row of await library.locator("input:visible,select:visible,button:visible,a:visible,li").all()){
        const area=await row.boundingBox();
        assert(area && area.x>=0 && area.x+area.width<=width+1,"Skill library overflow");
      }
      await page.screenshot({path:path.join(out,"skill-library-"+width+".png")});
    }
    const expand=list.getByRole("button",{name:"More about docx",exact:true});
    await expand.click();
    await list.getByRole("button",{name:"Less about docx",exact:true}).click();
    const input=library.getByRole("searchbox");
    await input.fill("no-such-skill-camus");
    assert.equal(await list.count(),0);
    await input.fill("PDF");
    const pdf=list.getByRole("heading",{name:"pdf",exact:true});
    await pdf.waitFor();
    const toggle=library.getByRole("button",{name:"Filters",exact:true});
    await toggle.click();
    const purpose=library.getByLabel("Skill purpose",{exact:true});
    const origin=library.getByLabel("Skill source",{exact:true});
    await purpose.selectOption("Reading");
    await origin.selectOption("builtin");
    await pdf.waitFor();
    if(inventory.skills.some(entry=>entry.origin==="installed")){
      await origin.selectOption("installed");
      assert.equal(await pdf.count(),0);
    }
    await library.getByRole("button",{name:"Clear filters",exact:true}).click();
    assert.equal(await input.inputValue(),"");
    assert.equal(await purpose.inputValue(),"");
    assert.equal(await origin.inputValue(),"");
    assert.equal(await list.getByRole("listitem").count(),inventory.skills.length);
    console.log("Skills purpose, source, search and reset restored the full inventory");
    const multiple=new Set(inventory.skills.map(r=>r.native?.engine || "installed")).size>1;
    if(multiple)for(const [key,name] of [["tutor","Chat"],["classroom","Classroom"]]){
      const matches=inventory.skills.filter(r=>r.native?.engine===key || r.targets?.[key] || r.availability[key]==="available");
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
    if(process.env.CAMUS_CHECK_SKILL_PACKAGES==="1"){
      const first=inventory.skills.find(row=>row.id==="installed:study-package");
      assert(first && !first.package.enabled);
      require("node:fs").writeFileSync(path.join(out,"first-version.txt"),first.versionRef);
      const item=list.getByRole("listitem").filter({hasText:"Study package"});
      const button=name=>item.getByRole("button",{name,exact:true});
      const summary=item.locator("summary");
      async function change(name){
        const sent=page.waitForResponse(r=>r.url()===base+"/gateway/skill-library/packages/manage");
        const refreshed=page.waitForResponse(r=>r.url().startsWith(base+"/gateway/skill-library?"));
        await button(name).click();
        assert.equal((await sent).status(),200);
        assert.equal((await refreshed).status(),200);
        await summary.waitFor();
      }
      await input.fill("Study package "+first.versionRef.slice(-12));
      await origin.selectOption("installed");
      await item.waitFor();
      await library.getByRole("button",{name:"Clear filters",exact:true}).click();
      await input.fill("Study package");
      await summary.click();
      await change("Enable in General");
      await item.getByText(/On in General/).click();
      await button("Remove package").click();
      await button("Confirm removal").waitFor();
      await button("Cancel").click();
      await button("Review update").click();
      for(const width of [1440,390,320]){
        await page.setViewportSize({width,height:width>600?900:780});
        await button("Apply update").scrollIntoViewIfNeeded();
        await button("Apply update").click({trial:true});
        for(const el of [summary,button("Cancel"),button("Apply update")]){
          const box=await el.boundingBox();
          assert(box && box.x>=0 && box.x+box.width<=width+1,"Package review clipped");
        }
        await page.screenshot({path:path.join(out,"package-"+width+".png")});
      }
      await change("Apply update");
      await item.getByText(/Off in General/).click();
      await button("Review rollback").click();
      await button("Roll back").waitFor();
      await input.fill("");
      await page.setViewportSize({width:1440,height:900});
    }
    const handle="my-study-check";
    const dual=inventory.engines.classroom.status==="ready";
    if(dual && process.env.CAMUS_CHECK_SKILL_PICKERS==="1"){
      // Same owner store and fields as create_skill, without a model call.
      const seeded=await page.evaluate(async()=>{
        const form=new FormData();
        const text="---\nname: my-compare-method\ntitle: Compare two ideas\ndescription: Check two claims.\n---\nCheck the evidence first.\n";
        form.set("file",new File([text],"SKILL.md",{type:"text/markdown"}));
        return (await fetch("/api/agent/skills",{method:"POST",body:form})).status;
      });
      assert.equal(seeded,201);
      await library.getByRole("button",{name:"Refresh skills"}).click();
      await input.fill("my-compare-method");
      const source=list.getByRole("listitem").filter({hasText:"Compare two ideas"});
      const review=source.getByRole("button",{name:"Review Classroom copy"});
      await review.click();
      const share=source.getByRole("button",{name:"Keep and add to Chat"});
      await share.waitFor();
      await source.getByText("Check the evidence first.",{exact:true}).waitFor();
      for(const width of [1440,390,320]){
        await page.setViewportSize({width,height:900});
        await share.scrollIntoViewIfNeeded();
        await share.click({trial:true});
        for(const el of await source.locator("pre,button").all()){
          const b=await el.boundingBox();
          assert(b && b.x>=0 && b.x+b.width<=width+1,"Copy controls clipped");
        }
        await page.screenshot({path:path.join(out,"copy-review-"+width+".png")});
      }
      await source.getByRole("button",{name:"Cancel"}).click();
      assert.equal(await source.locator("pre").count(),0);
      await review.click();
      const done=page.waitForResponse(r=>r.url()===base+"/gateway/skill-library/share-copy");
      await share.click();
      const response=await done;
      assert.equal(response.status(),200);
      assert.deepEqual((await response.json()).destinations,["tutor","classroom"]);
      await list.getByRole("heading",{name:"my-compare-method",exact:true}).waitFor();
      await source.getByText(/^Version /).waitFor();
      await review.click();
      await source.getByRole("button",{name:"Keep in Classroom"}).waitFor();
      assert.equal(await share.count(),0);
      await source.getByRole("button",{name:"Compare with Chat"}).click();
      const pair=source.getByRole("group",{name:"Compare personal copies"});
      await pair.getByRole("button",{name:"Keep in Chat"}).waitFor();
      assert.equal(await pair.locator("pre").count(),2);
      assert((await pair.innerText()).includes("Changed · title"));
      for(const width of [1440,390,320]){
        await page.setViewportSize({width,height:900});
        await pair.scrollIntoViewIfNeeded();
        await pair.getByRole("button",{name:"Keep in Chat"}).click({trial:true});
        assert(await pair.evaluate(el=>el.scrollWidth<=el.clientWidth+1),"Copy comparison overflow at "+width);
        await page.screenshot({path:path.join(out,"copy-pair-"+width+".png")});
      }
      await source.getByRole("button",{name:"Cancel"}).click();
      await pair.waitFor({state:"detached"});
      await input.fill("");
      await page.setViewportSize({width:1440,height:900});
      console.log("Reviewed a native Classroom copy in three widths, cancelled, copied to Chat and preserved both originals");
    }
    await library.getByRole("button",{name:"Add skill",exact:true}).click();
    const form=library.locator("form");
    const file=form.getByLabel("Import personal Markdown");
    const md={name:"SKILL.md",mimeType:"text/markdown",buffer:Buffer.from(
      '---\nname: my-study-check\ndescription: "Compare observations and examples."\n---\n\nFirst ask which example to study.\nThen request a contrast.\n')};
    await form.getByLabel("Skill handle").fill("draft");
    const transcript=base+"/native/tutor/api/sessions/synthetic-draft?dt_workspace=";
    const outputPath="/files/outputs/workspace/chat/chat/sample/exec/notes.md";
    const pageSource='<h2>Floating ice</h2><p>Density matters.</p><label><input type="radio" name="state" value="Solid">Ice</label><button data-camus-copy="Density">Copy term</button><script>window.injected=1</script><img src="/unrequested-pixel">';
    const sourceChat=base+"/native/tutor/api/sessions/synthetic-artifacts?dt_workspace=";
    const sourceFile=base+"/native/tutor"+outputPath+"?dt_workspace=";
    let fileReads=0,pixel=0;
    const countFiles=req=>{if(req.url()===sourceFile)fileReads++;};
    if(process.env.CAMUS_CHECK_SKILL_BUILDER==="1"){
      let sent=0,loads=0;
      const track=req=>{
        if(req.method()==="POST" && /skill-library\/(review|install)/.test(req.url()))sent++;
        if(req.url()===transcript)loads++;
      };
      page.on("request",track);
      await form.getByRole("button",{name:"From a chat"}).click();
      const panel=form.getByRole("region",{name:"Choose from Chat"});
      const example=panel.getByRole("button",{name:"Draft example"});
      await example.waitFor();
      assert.equal(loads,0);
      await example.click();
      await panel.getByRole("checkbox",{name:/Give a hint/}).check();
      await panel.getByRole("checkbox",{name:/Ask for a counterexample/}).check();
      assert.equal(await panel.getByText("Hidden trace").count(),0);
      for(const width of [1440,390,320]){
        await page.setViewportSize({width,height:900});
        const area=await panel.boundingBox();
        assert(area && area.x>=0 && area.x+area.width<=width+1,"Builder width");
      }
      const replyDownload=page.waitForEvent("download");
      await panel.getByRole("button",{name:"Download selected replies"}).click();
      const exportedReply=await replyDownload;
      assert.equal(exportedReply.suggestedFilename(),"camus-replies.txt");
      assert.equal(require("node:fs").readFileSync(await exportedReply.path(),"utf8"),"Ask for a counterexample.\n");
      await exportedReply.delete();
      await panel.getByRole("button",{name:"Save selected replies",exact:true}).click();
      await panel.getByText("Saved in Skills",{exact:true}).waitFor();
      await panel.getByRole("button",{name:"Use selected text"}).click();
      await form.getByRole("button",{name:"Replace draft"}).click();
      assert.equal(await form.getByLabel("Instructions").inputValue(),"Ask for a counterexample.\n\nGive a hint.");
      await form.getByLabel("Skill handle").fill("draft");
      await form.getByLabel("Description").fill("Ask for examples.");
      await form.getByText("Preview Markdown").click();
      const incoming=page.waitForEvent("download");
      await form.getByRole("button",{name:"Download draft"}).click();
      const download=await incoming;
      const body=require("node:fs").readFileSync(await download.path(),"utf8");
      assert(body.includes("my-draft") && body.includes("Give a hint.") && !body.includes("Private example"));
      await download.delete();
      await form.getByText("Preview Markdown").click();
      await page.setViewportSize({width:1440,height:900});
      assert.equal(loads,1);
      const original=await page.evaluate(async url=>(await (await fetch(url,{cache:"no-store"})).json()).messages.map(m=>m.content),transcript);
      assert.deepEqual(original,["Private example","Ask for a counterexample.","Give a hint.","Try this later."]);
      page.off("request",track);
      page.on("request",countFiles);
      await page.route(base+"/unrequested-pixel",route=>{pixel++;return route.abort();});
      await form.getByRole("button",{name:"From a chat"}).click();
      await panel.getByRole("button",{name:"Generated example"}).click();
      await panel.getByRole("checkbox",{name:/Floating ice/}).check();
      const generated=panel.getByRole("region",{name:"Generated files and pages"});
      await generated.getByLabel("Label for Chat page.html").fill("Density");
      for(const kind of ["file","page"]){
        const saving=page.waitForRequest(r=>r.url()===base+"/gateway/skill-library/saved/save");
        await generated.getByRole("button",{name:"Link "+kind,exact:true}).click();
        const value=(await saving).postDataJSON();
        assert.equal(value.sourceId,"synthetic-artifacts");
        assert.match(value.artifactId,/^[0-9a-f]{64}$/);
        assert.equal(value.kind,kind);
        assert(!JSON.stringify(value).includes("notes.md") && !value.text);
        await generated.getByText("Saved in Skills",{exact:true}).nth(kind==="file"?0:1).waitFor();
      }
      assert.equal(fileReads,0);
      await panel.getByRole("button",{name:"Cancel selection"}).click();
      assert.equal(sent,0);
      console.log("Explicit message selection, draft review and offline Markdown export passed at three widths");
    }
    await file.setInputFiles(md);
    await form.getByRole("button",{name:"Keep draft"}).click();
    assert.equal(await form.getByLabel("Skill handle").inputValue(),"draft");
    await file.setInputFiles(md);
    await form.getByRole("button",{name:"Replace draft"}).click();
    assert.equal(await form.getByLabel("Skill handle").inputValue(),"study-check");
    assert.equal(await form.getByLabel("Instructions").inputValue(),"First ask which example to study.\nThen request a contrast.");
    assert.equal(await form.getByRole("checkbox",{name:/^(Chat|Classroom)$/,checked:true}).count(),0);
    await form.getByLabel("Description").fill("Compare observations and examples.");
    await form.getByLabel("Instructions").fill("First ask which example to study.\nThen request a contrast.");
    await form.getByLabel("Chat",{exact:true}).check();
    if(dual)await form.getByLabel("Classroom",{exact:true}).check();
    else assert(await form.getByLabel("Classroom",{exact:true}).isDisabled());
    await form.getByRole("button",{name:"Review skill"}).click();
    const confirm=form.getByRole("button",{name:"Confirm installation"});
    await confirm.waitFor();
    for(const width of [1440,390,320]){
      await page.setViewportSize({width,height:900});
      for(const field of await form.locator("input,textarea,button").all()){
        const box=await field.boundingBox();
        assert(box && box.x>=0 && box.x+box.width<=width+1,"Skill form overflow");
      }
      await page.waitForFunction(()=>{
        const button=document.querySelector("#personal-skill button[type=submit]");
        const box=button.getBoundingClientRect();
        const note=document.querySelector('#personal-skill [role="status"]').getBoundingClientRect();
        return box.top>70 && note.bottom<innerHeight-90 &&
          button.contains(document.elementFromPoint(box.x+box.width/2, box.y+box.height/2));
      });
      await confirm.click({trial:true});
      await page.screenshot({path:path.join(out,"skill-install-"+width+".png")});
    }
    await page.setViewportSize({width:1440,height:900});
    const saved=page.waitForResponse(r=>r.url()===base+"/gateway/skill-library/install");
    await confirm.click();
    const install=await saved;
    if(!install.ok())throw Error("Install "+install.status()+" "+(await install.json()).detail);
    const {versionRef}=await install.json();
    assert.match(versionRef,/^sha256:[a-f0-9]{64}$/);
    require("node:fs").writeFileSync(path.join(out,"skill-version.txt"),versionRef);
    await list.getByText(handle,{exact:true}).waitFor();
    await list.getByText("Version "+versionRef.slice(7,19),{exact:true}).waitFor();
    assert.equal(await list.getByRole("listitem").count(),1);
    if(dual){
      for(const name of ["Classroom","Chat","All"]){
        await library.getByRole("button",{name,exact:true}).click();
        assert.equal(await list.getByRole("listitem").count(),1);
      }
    }
    const download=page.waitForEvent("download");
    await list.getByRole("button",{name:"Download SKILL.md"}).click();
    const exported=await download;
    assert.equal(exported.suggestedFilename(),"SKILL.md");
    const exportedBytes=require("node:fs").readFileSync(await exported.path());
    assert.deepEqual(exportedBytes,md.buffer);
    // Only the exact synthetic export can be carried into another disposable installation.
    require("node:fs").writeFileSync(path.join(out,"transfer-fixture.md"),exportedBytes,{flag:"wx"});
    await page.screenshot({path:path.join(out,"skill-confirmed.png")});
    if(process.env.CAMUS_CHECK_SKILL_BUILDER==="1"){
      let writes=0;
      const count=req=>{if(req.method()==="POST" && /skill-library\/(install|review)/.test(req.url()))writes++;};
      page.on("request",count);
      await library.getByRole("button",{name:"Add skill",exact:true}).click();
      const transferred=exportedBytes.toString("utf8").replace("Then request a contrast.","Ask for two alternative explanations.");
      await file.setInputFiles({...md,buffer:Buffer.from(transferred)});
      const compare=form.getByRole("region",{name:"Compare imported skill"});
      const checkLocal=page.waitForRequest(r=>r.url()===base+"/gateway/skill-library/compare-transfer");
      await compare.getByRole("button",{name:"Compare local copies"}).click();
      assert.deepEqual((await checkLocal).postDataJSON(),{handle:"my-study-check"});
      const changed=compare.getByText("Different instructions",{exact:true});
      await changed.first().waitFor();
      assert.equal(await changed.count(),dual?2:1);
      await compare.getByText(/Ask for two alternative explanations/).waitFor();
      for(const width of [1440,390,320]){
        await page.setViewportSize({width,height:900});
        await compare.evaluate(el=>el.scrollIntoView({block:"center",behavior:"instant"}));
        assert(await compare.evaluate(el=>el.scrollWidth<=el.clientWidth+1),"Transfer overflow at "+width);
        await page.screenshot({path:path.join(out,"copy-transfer-"+width+".png")});
      }
      await page.setViewportSize({width:1440,height:900});
      await form.getByLabel("Chat",{exact:true}).check();
      await compare.getByRole("button",{name:"Keep both as /my-study-check-v2"}).click();
      assert.equal(await form.getByLabel("Skill handle").inputValue(),"study-check-v2");
      assert.equal(await form.getByRole("checkbox",{name:/^(Chat|Classroom)$/,checked:true}).count(),0);
      assert(await form.getByLabel(/Keep draft in this tab/).isChecked());
      assert((await form.getByLabel("Instructions").inputValue()).includes("two alternative explanations"));
      assert.equal(writes,0);
      await form.getByLabel("Skill handle").fill("");
      await form.getByLabel("Description").fill("");
      await form.getByLabel("Instructions").fill("");
      console.log("Compared an independently edited export and kept both as separate drafts without writes");
      await form.getByRole("button",{name:"New version",exact:true}).click();
      await form.getByRole("region",{name:"Choose a version"}).getByRole("button",{name:/my-study-check/}).click();
      await form.getByText("Original /my-study-check",{exact:false}).waitFor();
      assert.equal(await form.getByLabel("Skill handle").inputValue(),"study-check-v2");
      assert.equal(await form.locator("input[type=checkbox]:checked").count(),0);
      const instructions=form.getByLabel("Instructions");
      const original=await instructions.inputValue();
      assert(original.includes("First ask which example"));
      await instructions.fill("New draft.");
      await form.getByText("Original /my-study-check",{exact:false}).click();
      await form.getByRole("button",{name:"Restore original text"}).click();
      await form.getByRole("button",{name:"Keep draft"}).click();
      assert.equal(await instructions.inputValue(),"New draft.");
      await form.getByRole("button",{name:"Restore original text"}).click();
      await form.getByRole("button",{name:"Replace draft"}).click();
      assert.equal(await instructions.inputValue(),original);
      const trials=base+"/gateway/skill-library/trial/";
      let reviews=0,runs=0;
      const literal="<img src='/unused-demo'> What would change?";
      await page.route(trials+"*",route=>{
        const body=route.request().postDataJSON();
        const run=route.request().url()===trials+"run";
        const expected={instructions:"New version text.",engine:"tutor",question:"Compare these."};
        if(run){
          runs++;
          assert.deepEqual(body,{...expected,review:"approved"});
          return route.fulfill({json:{answer:literal}});
        }
        reviews++;
        assert.deepEqual(body,expected);
        return route.fulfill({json:{review:"approved",provider:"Simulated",model:"Offline"}});
      });
      const history=form.locator("details").filter({has:page.getByText(/^Trials and draft history/)}).last();
      const press=name=>form.getByRole("button",{name,exact:true}).click();
      await form.getByText(/^Trials and draft history/).click();
      await press("Save checkpoint");
      await instructions.fill("New version text.");
      await form.getByLabel("Trial question").fill("Compare these.");
      await press("Review trial");
      await form.getByText(/Simulated · Offline/).waitFor();
      await press("Cancel trial");
      assert.equal(runs,0);
      await press("Review trial");
      await press("Run once");
      await form.getByText(literal,{exact:true}).waitFor();
      assert.equal(await form.locator("img").count(),0);
      assert.equal(runs,1);assert.equal(reviews,2);
      for(const width of [1440,390,320]){
        await page.setViewportSize({width,height:900});
        for(const node of await history.locator("button:visible,textarea:visible,summary:visible,pre:visible").all()){
          const b=await node.boundingBox();
          assert(b && b.x>=0 && b.x+b.width<=width+1,"Trial width at "+width);
        }
        const result=form.getByText(literal,{exact:true});
        await result.evaluate(el=>el.scrollIntoView({block:"center",behavior:"instant"}));
        await page.screenshot({path:path.join(out,"trial-"+width+".png")});
      }
      await page.setViewportSize({width:1440,height:900});
      const downloadResult=page.waitForEvent("download");
      await press("Download result");
      const artifact=await downloadResult;
      assert.equal(artifact.suggestedFilename(),"camus-trial.txt");
      assert.equal(require("node:fs").readFileSync(await artifact.path(),"utf8"),"Compare these.\n\n"+literal+"\n");
      await artifact.delete();
      await press("Save version");
      await form.getByText("Saved in Skills",{exact:true}).waitFor();
      await press("Save answer");
      await form.getByText("Saved in Skills",{exact:true}).nth(1).waitFor();
      await form.getByText("Keep full trial",{exact:true}).click();
      await press("Save full trial");
      await form.getByText("Saved in Skills",{exact:true}).nth(2).waitFor();
      await press("Clear entry");
      await press("Confirm clear");
      await press("Restore draft");
      await press("Replace draft");
      assert.equal(await instructions.inputValue(),original);
      await library.getByText("Saved versions and outputs",{exact:true}).click();
      const savedItems=library.getByRole("region",{name:"Saved items"});
      const savedButton=name=>savedItems.getByRole("button",{name}).click();
      await savedButton(/^Files & pages$/);
      const findLink=savedItems.getByLabel("Find saved links");
      await findLink.fill("density");
      assert(!await savedItems.getByRole("button",{name:/^Generated file/}).count());
      await savedButton(/^Density/);
      const preview=savedItems.getByRole("region",{name:"Linked output"});
      await preview.getByText(/Density matters/).waitFor();
      assert(!await preview.locator("img,script,iframe").count());
      assert(!await preview.getByText(/injected/).count());
      for(const width of [1440,390,320]){
        await page.setViewportSize({width,height:900});
        const area=await preview.boundingBox();
        assert(area && area.x>=0 && area.x+area.width<=width+1,"Preview width");
        await preview.evaluate(el=>el.scrollIntoView({block:"center",behavior:"instant"}));
        await page.screenshot({path:path.join(out,"page-preview-"+width+".png")});
      }
      await page.setViewportSize({width:1440,height:900});
      const downloadOutput=async(label,name,content)=>{
        const saving=page.waitForEvent("download");
        await savedButton(label);
        const file=await saving;
        assert.equal(file.suggestedFilename(),name);
        assert.equal(require("node:fs").readFileSync(await file.path(),"utf8"),content);
        await file.delete();
      };
      await downloadOutput(/^Download page source$/,"Chat page.html.txt",pageSource);
      await savedButton(/^Open interactive page$/);
      const iframe=preview.locator("iframe");
      assert.equal(await iframe.getAttribute("sandbox"),"allow-scripts");
      const study=preview.frameLocator("iframe");
      await study.getByText("Density matters.",{exact:true}).waitFor();
      assert.equal(await study.locator("script").count(),1);
      assert.equal(await study.locator("img,iframe,a,form").count(),0);
      assert.equal(await study.locator("body").evaluate(el=>el.ownerDocument.defaultView.injected),undefined);
      await study.getByRole("button",{name:"Copy term"}).click();
      assert.equal(await preview.getByLabel("Review text to copy").inputValue(),"Density");
      await savedButton(/^Dismiss$/);
      await study.getByRole("radio").check();
      await study.getByLabel("Your response").fill("Why does ice float?");
      await savedButton(/^(Light|Dark) page$/);
      assert.equal(await study.getByLabel("Your response").inputValue(),"Why does ice float?");
      await study.getByText("Review reply").click();
      const reply=preview.getByLabel("Review your reply");
      assert.equal(await reply.inputValue(),"Solid\nWhy does ice float?");
      await reply.fill("/unwanted");
      assert(await preview.getByRole("button",{name:"Review in Chat"}).isDisabled());
      await reply.fill("Why does ice float?");
      for(const width of [1440,390,320]){
        await page.setViewportSize({width,height:900});
        const area=await iframe.boundingBox();
        assert(area && area.x>=0 && area.x+area.width<=width+1,"Interactive page width");
        await iframe.evaluate(el=>el.scrollIntoView({block:"center",behavior:"instant"}));
        await page.screenshot({path:path.join(out,"interactive-"+width+".png")});
      }
      await page.setViewportSize({width:1440,height:900});
      await page.route(sourceChat,route=>route.fulfill({status:404}));
      await savedButton(/^Review in Chat$/);
      await preview.getByText(/Couldn.t confirm the original/).waitFor();
      await page.unroute(sourceChat);
      // A separate isolated tab lets the original builder keep its draft.
      const tab=await browser.newPage({serviceWorkers:"block"});
      tab.setDefaultTimeout(16000);
      try{
        await tab.route("**/*",route=>new URL(route.request().url()).origin===base ? route.continue() : route.abort());
        await tab.goto(base+"/skills");
        await tab.getByText("Saved versions and outputs",{exact:true}).click();
        const copies=tab.getByRole("region",{name:"Saved items"});
        await copies.getByRole("button",{name:/^Density/}).click();
        await copies.getByRole("button",{name:"Open interactive page"}).click();
        const inside=copies.frameLocator("iframe");
        await inside.getByLabel("Your response").fill("Why does ice float?");
        await inside.getByText("Review reply").click();
        await copies.getByRole("button",{name:"Review in Chat"}).click();
        const offer=tab.locator("[data-camus-page-reply]:visible");
        await offer.getByText("Why does ice float?").waitFor();
        assert.equal(new URL(tab.url()).pathname,"/chat/synthetic-artifacts");
        assert(!tab.url().includes("float"));
        const composer=tab.locator("textarea:visible").first();
        assert.equal(await composer.inputValue(),"");
        await composer.fill("Continue");
        await offer.getByRole("button",{name:"Add reply to draft"}).click();
        assert.equal(await composer.inputValue(),"Continue\nWhy does ice float?");
        // A synthetic 21-row index puts the private card on the next page.
        // The separate restore check exercises real worker and vault writes.
        const card={kind:"card",channel:"partner",id:"a".repeat(64),revision:1,savedAt:"2026-01-02T03:04:05Z"};
        const prior=Array.from({length:20},(_,i)=>({...card,kind:"partner",id:String(i).padStart(64,"0")}));
        const savedUrl=base+"/gateway/skill-library/saved/";
        await tab.route(savedUrl+"list",route=>{
          const before=route.request().postDataJSON().before;
          if(before)assert.equal(before,prior.at(-1).id);
          return route.fulfill({json:before?[card]:prior});
        });
        await tab.route(savedUrl+"open",route=>{
          assert.deepEqual(route.request().postDataJSON(),{id:card.id,revision:1});
          return route.fulfill({json:{...card,text:"Make a prediction. <img src=missing>"}});
        });
        await tab.goto(base+"/skills");
        await tab.getByText("Saved versions and outputs",{exact:true}).click();
        await copies.getByLabel("Search saved history").fill("review card");
        await copies.getByRole("button",{name:"Load all earlier items"}).click();
        await copies.getByRole("button",{name:/^Review card/}).click();
        await copies.getByRole("button",{name:"Study this card"}).click();
        await inside.getByText("Reveal answer").click();
        await inside.getByText("Make a prediction. <img src=missing>",{exact:true}).waitFor();
        assert.equal(await inside.locator("img").count(),0);
        console.log("Earlier saved history and inert private review card reveal verified");
      }finally{await tab.close();}
      assert.equal(pixel,0);
      console.log("Interactive study page isolated, reviewed, rechecked and appended to original Chat draft");
      await findLink.fill("");
      await savedButton(/^Generated file/);
      await preview.getByText("Ice expands.").waitFor();
      await downloadOutput(/^Download file$/,"notes.md","Ice expands.");
      assert.equal(fileReads,2);
      let leaks=0;
      const countStale=()=>leaks++;
      page.on("download",countStale);
      await page.route(sourceFile,route=>route.fulfill({status:200,body:"Ice shrinks."}),{times:1});
      await savedButton(/^Download file$/);
      await preview.getByText("This file changed. Check again to review the new version.").waitFor();
      assert(!await preview.locator("pre").count());
      await savedButton(/^Check again$/);
      await preview.getByText("Ice expands.").waitFor();
      page.off("download",countStale);
      assert.equal(leaks,0);
      assert.equal(fileReads,4);
      assert.equal(await preview.getByRole("link",{name:"Open in Chat"}).getAttribute("href"),"/chat/synthetic-artifacts?dt_workspace=");
      await page.route(sourceChat,route=>route.fulfill({json:{id:"synthetic-artifacts",content_workspace_id:"",
        messages:[{role:"assistant",content:"Withdrawn",hidden:true}]}}));
      await savedButton(/^Check again$/);
      await preview.getByRole("alert").waitFor();
      assert(!await preview.locator("pre").count());
      assert.equal(fileReads,4);
      console.log("Changed original held for review and withdrawn reply refused before another file transfer");
      await savedButton(/^Remove$/);
      await savedButton(/^Remove link$/);
      await savedItems.getByRole("button",{name:/^Generated file/}).waitFor({state:"detached"});
      await savedButton(/^Density/);
      await preview.getByRole("alert").waitFor();
      await savedButton(/^Remove$/);
      await savedButton(/^Remove link$/);
      await savedItems.getByRole("button",{name:/^Density/}).waitFor({state:"detached"});
      await page.unroute(sourceChat);
      page.off("request",countFiles);
      assert.equal(await page.evaluate(async url=>await (await fetch(url,{cache:"no-store"})).text(),sourceFile),"Ice expands.");
      await page.unroute(base+"/unrequested-pixel");
      await savedButton(/^All saved$/);
      await savedButton(/^Full trial/);
      await savedItems.getByText("Compare these.",{exact:true}).waitFor();
      await savedItems.getByText("Trial instructions",{exact:true}).click();
      await savedItems.getByText("New version text.",{exact:true}).waitFor();
      await savedItems.getByText(literal,{exact:true}).waitFor();
      assert(!await savedItems.locator("img").count());
      await library.getByText("Session and output history",{exact:true}).click();
      const originals=library.getByRole("region",{name:"Original history"});
      await originals.getByLabel("Search originals").fill("Generated example");
      await originals.getByRole("button",{name:/^Generated example/}).click();
      await originals.getByText(/^Answer 1/).click();
      await originals.getByRole("button",{name:"Link file"}).waitFor();
      await originals.getByRole("button",{name:"Link page"}).waitFor();
      await originals.getByRole("button",{name:"Preview notes.md"}).click();
      const nativePreview=originals.getByRole("region",{name:"Linked output"});
      await nativePreview.getByText("Ice expands.",{exact:true}).waitFor();
      await originals.getByRole("button",{name:"Close notes.md"}).click();
      const workspace="ws_"+"1".repeat(32),item="wsi_"+"2".repeat(32);
      const publication="/files/workspace-items/"+workspace+"/"+item+"?dt_workspace=";
      const publicationUrl=base+"/native/tutor"+publication;
      const published="Workspace result";
      const sha256=require("node:crypto").createHash("sha256").update(published).digest("hex");
      await page.route(sourceChat,route=>route.fulfill({json:{id:"synthetic-artifacts",content_workspace_id:"",
        messages:[{role:"assistant",content:"",attachments:[{origin:"workspace",generated:true,
          filename:"Exercise.md",workspace_id:workspace,workspace_item_id:item,url:publication,sha256}]}]}}));
      let withdrawn=false;
      await page.route(publicationUrl,route=>route.fulfill(withdrawn?{status:403}:{body:published}));
      const example=originals.getByRole("button",{name:/^Generated example/});
      await example.click();await example.click();
      await originals.getByText(/^Answer 1/).click();
      await originals.getByRole("button",{name:"Preview Exercise.md"}).click();
      await nativePreview.getByText(published,{exact:true}).waitFor();
      for(const width of [1440,390,320]){
        await page.setViewportSize({width,height:900});
        assert(await originals.evaluate(el=>el.scrollWidth<=el.clientWidth+1),"History overflow at "+width);
      }
      withdrawn=true;
      await nativePreview.getByRole("button",{name:"Check again"}).click();
      await nativePreview.getByRole("alert").waitFor();
      assert(!await nativePreview.locator("pre").count());
      await page.unroute(sourceChat);
      await page.unroute(publicationUrl);
      const older=base+"/native/tutor/api/sessions?limit=32&dt_workspace=&offset=0";
      await page.route(older,route=>route.fulfill({json:{sessions:Array.from({length:15},(_,i)=>({
        id:"older"+i,title:"Earlier result "+i,content_workspace_id:"",message_count:2,updated_at:1800000000-i
      }))}}));
      await originals.getByRole("button",{name:"Refresh originals"}).click();
      await originals.getByLabel("Search originals").fill("Earlier result");
      const earlier=originals.getByRole("button",{name:/^Earlier result/});
      await earlier.first().waitFor();
      assert.equal(await earlier.count(),12);
      await originals.getByRole("button",{name:"Show more originals"}).click();
      assert.equal(await earlier.count(),15);
      await page.unroute(older);
      {
        const batch=base+"/native/tutor/api/sessions?limit=9&dt_workspace=&offset=*";
        const detail=base+"/native/tutor/api/sessions/older*";
        await page.route(batch,route=>{
          const offset=Number(new URL(route.request().url()).searchParams.get("offset"));
          return route.fulfill({json:{sessions:Array.from({length:offset?1:9},(_,i)=>({
            id:"older"+(offset+i),title:"Earlier result "+(offset+i),content_workspace_id:"",message_count:14
          }))}});
        });
        await page.route(detail,route=>{
          const id=new URL(route.request().url()).pathname.split("/").pop();
          const messages=Array.from({length:id==="older8"?14:1},(_,i)=>({
            role:"assistant",content:"Result "+id+" · passage "+(i+1)
          }));
          return route.fulfill({json:{id,content_workspace_id:"",messages}});
        });
        await originals.getByRole("button",{name:"Search across chats"}).click();
        const results=originals.getByRole("region",{name:"Outputs across chats"});
        await results.getByText("Result older7 · passage 1",{exact:true}).waitFor();
        const search=results.getByLabel("Find an answer or file");
        await search.fill("older8");
        await results.getByText("No matching answers on this page.").waitFor();
        await results.getByRole("button",{name:"Earlier chats"}).click();
        const last=results.getByText("Result older8 · passage 14",{exact:true});
        await results.getByRole("button",{name:"Show more answers"}).click();
        await last.waitFor();
        assert.equal(await search.inputValue(),"older8");
        assert.equal(await results.getByRole("button",{name:"Earlier chats"}).count(),0);
        await page.evaluate(()=>window.dispatchEvent(new Event("offline")));
        await last.waitFor({state:"detached"});
        await page.evaluate(()=>window.dispatchEvent(new Event("online")));
        await last.waitFor();
        await results.getByRole("button",{name:"Newer chats"}).click();
        await results.getByText("No matching answers on this page.").waitFor();
        assert.equal(await search.inputValue(),"older8");
        await originals.getByRole("button",{name:"Back to originals"}).click();
        await page.unroute(batch);
        await page.unroute(detail);
        console.log("Earlier and newer output pages, extended answers and offline recovery kept the search");
      }
      console.log("Published workspace preview, withdrawal and three widths passed");
      const scope=process.env.CAMUS_OUTPUT_HISTORY_SCOPE;
      if(scope){
        assert.match(scope,/^ws_[a-f0-9]{32}$/);
        const tab=await browser.newPage({serviceWorkers:"block"});
        tab.setDefaultTimeout(10000);
        const seen=[],probes=[];
        await tab.route("**/*",route=>{
          const url=new URL(route.request().url());
          if(url.origin!==base)return route.abort();
          if(url.pathname.startsWith("/native/tutor/files/workspace-items/")){
            (route.request().method()==="HEAD"?probes:seen).push(url);
          }
          return route.continue();
        });
        try{
          await tab.goto(base+"/skills?dt_workspace="+scope,{waitUntil:"domcontentloaded"});
          await tab.getByText("Session and output history",{exact:true}).click();
          const shared=tab.getByRole("region",{name:"Original history"});
          await shared.getByRole("button",{name:/^Seminar notes/}).waitFor();
          await shared.getByRole("button",{name:"Search across chats"}).click();
          const across=shared.getByRole("region",{name:"Outputs across chats"});
          await across.getByText("Survey notes ready",{exact:true}).waitFor();
          await across.getByText("Exercise ready",{exact:true}).waitFor();
          assert(!await across.getByText("Alternative exercise",{exact:true}).count());
          assert.equal(await across.getByRole("link",{name:"Open in Chat"}).count(),2);
          assert(!await across.getByText(/Generated example/).count());
          for(const width of [1440,390,320]){
            await tab.setViewportSize({width,height:900});
            await across.scrollIntoViewIfNeeded();
            assert(await across.evaluate(el=>el.scrollWidth<=el.clientWidth+1),"Workspace search overflow "+width);
            await tab.screenshot({path:path.join(out,"workspace-outputs-"+width+".png")});
          }
          await tab.setViewportSize({width:1440,height:900});
          await across.getByLabel("Find an answer or file").fill("exercise.MD");
          const types=across.getByLabel("Conversation output type");
          await types.selectOption("page");
          await across.getByText("No matching answers on this page.").waitFor();
          await types.selectOption("file");
          assert.equal(await across.getByRole("link",{name:"Open in Chat"}).getAttribute("href"),
            "/chat/synthetic-published?dt_workspace="+scope);
          await across.getByText(/^Answer 1/).click();
          await across.getByRole("button",{name:"Preview Exercise.md"}).waitFor();
          assert.equal(seen.length,0);
          assert.equal(probes.length,0);
          const denied="**/native/tutor/api/sessions/synthetic-published?*";
          const pending="**/native/tutor/api/sessions/synthetic-second?*";
          let finish;
          const held=new Promise(resolve=>{finish=resolve;});
          const pendingRead=tab.waitForRequest(pending);
          await tab.route(pending,async route=>{await held;await route.continue();});
          await tab.route(denied,route=>route.fulfill({status:403}));
          await tab.evaluate(()=>window.dispatchEvent(new Event("focus")));
          try{
            await pendingRead;
            await across.getByText("Some conversations are unavailable.").waitFor();
            assert.equal(await across.getByText("Seminar results",{exact:true}).count(),0);
            assert(!await across.getByRole("button",{name:"Preview Exercise.md"}).count());
          }finally{finish();}
          await tab.unroute(pending);
          await tab.unroute(denied);
          await shared.getByRole("button",{name:"Back to originals"}).click();
          console.log("Scoped cross-chat search, filename filters and withdrawal passed");
          await shared.getByRole("button",{name:/^Seminar results/}).click();
          assert(!await shared.getByText(/Generated example/).count());
          const findOutput=shared.getByLabel("Find an answer or file");
          const kind=shared.getByLabel("Conversation output type");
          await findOutput.fill("exercise.MD");
          await kind.selectOption("page");
          await shared.getByText("No matching answers in this conversation.").waitFor();
          await kind.selectOption("file");
          await shared.getByText(/^Answer 1/).click();
          assert.equal(seen.length,0);
          await findOutput.fill("");
          await kind.selectOption("");
          await shared.getByRole("button",{name:"Preview Exercise.md"}).click();
          await shared.getByText("Published exercise",{exact:true}).waitFor();
          const proof=shared.getByText("Verified workspace file",{exact:true});
          await proof.click();
          await shared.getByText(/^SHA-256 · [a-f0-9]{64}$/).waitFor();
          await proof.click();
          const download=tab.waitForEvent("download");
          await shared.getByRole("button",{name:"Download file"}).click();
          const exercise=await download;
          assert.equal(exercise.suggestedFilename(),"Exercise.md");
          assert.equal(require("node:fs").readFileSync(await exercise.path(),"utf8"),"Published exercise");
          assert.equal(seen.length,2);
          assert(probes.length>=2);
          assert([...seen,...probes].every(url=>url.searchParams.get("dt_workspace")===scope));
          assert(!await shared.getByRole("button",{name:/^(Link |Save )/}).count());
          assert((await shared.getByRole("link",{name:"Open in Chat"}).getAttribute("href")).endsWith("?dt_workspace="+scope));
          for(const width of [1440,390,320]){
            await tab.setViewportSize({width,height:900});
            assert(await shared.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
            await shared.getByText("Published exercise",{exact:true}).evaluate(el=>
              el.scrollIntoView({block:"center",behavior:"instant"}));
            await shared.getByRole("button",{name:"Download file"}).click({trial:true});
            await tab.screenshot({path:path.join(out,"workspace-history-"+width+".png")});
          }
          // A separate browser context uses the actual native service and its
          // own local workspace session. Only edit the freshly seeded fixture.
          const second=await browser.newPage({serviceWorkers:"block",viewport:{width:390,height:900}});
          second.setDefaultTimeout(12500);
          await second.route("**/*",route=>new URL(route.request().url()).origin===base?route.continue():route.abort());
          try{
            await second.goto(base+"/skills?dt_workspace="+scope,{waitUntil:"domcontentloaded"});
            await second.getByText("Session and output history",{exact:true}).click();
            const other=second.getByRole("region",{name:"Original history"});
            await other.getByRole("button",{name:/^Seminar results/}).click();
            await other.getByText(/^Answer 1/).click();
            await other.getByRole("button",{name:"Preview Exercise.md"}).click();
            await other.getByText("Published exercise",{exact:true}).waitFor();
            const rename=title=>second.evaluate(async ({title,scope})=>{
              const path="/native/tutor/api/sessions/synthetic-published?dt_workspace="+scope;
              const response=await fetch(path,{method:"PATCH",headers:{"Content-Type":"application/json"},
                body:JSON.stringify({title})});
              return response.status;
            },{title,scope});
            const initialDownloads=seen.length;
            assert.equal(await rename("Updated seminar"),200);
            // No focus, reconnect or synthetic refresh. The other device
            // remains on the same visible history page during both changes.
            await shared.getByRole("button",{name:/^Updated seminar/}).waitFor({timeout:30000});
            assert.equal(seen.length,initialDownloads);
            await shared.getByText("Published exercise",{exact:true}).waitFor();
            const choose=content=>second.evaluate(async ({scope,content})=>{
              const path="/native/tutor/api/sessions/synthetic-published";
              const query="?dt_workspace="+scope;
              const {messages}=await (await fetch(path+query)).json();
              const row=messages.find(item=>item.content===content);
              if(!Number.isSafeInteger(row?.parent_message_id))throw Error("Missing branch parent");
              const response=await fetch(path+"/branch-selection"+query,{method:"PUT",
                headers:{"Content-Type":"application/json"},body:JSON.stringify({
                  selected_branches:{[row.parent_message_id]:row.id}
                })});
              return response.status;
            },{scope,content});
            assert.equal(await choose("Alternative exercise"),200);
            await shared.getByText("Alternative exercise",{exact:true}).waitFor({timeout:30000});
            assert.equal(seen.length,initialDownloads);
            console.log("Two idle sessions reflected title and branch changes without a manual refresh or another file download");
            await shared.getByText("Published exercise",{exact:true}).waitFor({state:"detached"});
            assert(!await shared.getByRole("button",{name:"Download file"}).count());
            await other.getByText("Alternative exercise",{exact:true}).waitFor({timeout:30000});
            await other.getByText("Published exercise",{exact:true}).waitFor({state:"detached"});
            assert.equal(await choose("Exercise ready"),200);
            // Both previews were closed by the branch change. Reopen this
            // one explicitly before testing publication-only denial.
            await second.evaluate(()=>window.dispatchEvent(new Event("focus")));
            await other.getByRole("button",{name:"Preview Exercise.md"}).click();
            await other.getByText("Published exercise",{exact:true}).waitFor();
            await tab.evaluate(()=>window.dispatchEvent(new Event("focus")));
            await shared.getByRole("button",{name:"Preview Exercise.md"}).click();
            await shared.getByText("Published exercise",{exact:true}).waitFor();
            console.log("Native branch change on another client cleared the old publication and restored access");
            assert.equal(await rename("Seminar results"),200);
            await second.route(seen[0].href,route=>route.fulfill({status:403}));
            await second.evaluate(()=>window.dispatchEvent(new Event("focus")));
            await other.getByRole("alert").filter({hasText:"Check access in Chat."}).waitFor();
            assert(!await other.getByText("Published exercise",{exact:true}).count());
            await tab.evaluate(()=>window.dispatchEvent(new Event("online")));
            await shared.getByRole("button",{name:/^Seminar results/}).waitFor();
            await shared.getByText("Published exercise",{exact:true}).waitFor();
            console.log("Independent workspace sessions reflected native renames and isolated publication denial");
            // Revoke only the workspace catalogue in this client. Its native
            // file and transcript endpoints stay available during this check.
            const inventory=base+"/gateway/skill-library?dt_workspace="+scope;
            await second.route(inventory,route=>route.fulfill({status:403}));
            await second.evaluate(()=>window.dispatchEvent(new Event("focus")));
            await other.waitFor({state:"detached"});
            await second.getByText("Couldn’t load skills. Try refreshing.",{exact:true}).waitFor();
            await shared.getByText("Published exercise",{exact:true}).waitFor();
            await second.unroute(inventory);
            await second.evaluate(()=>window.dispatchEvent(new Event("online")));
            await second.getByText("Session and output history",{exact:true}).click();
            await other.getByRole("button",{name:/^Seminar results/}).waitFor();
            assert(!await other.getByText("Published exercise",{exact:true}).count());
            console.log("A denied inventory closed just that client's history and a fresh check restored the list");
            // Keep the same workspace and conversation IDs while the verified
            // viewer changes. The other tab should keep its own preview.
            const inventoryCopy=await second.evaluate(async url=>
              (await fetch(url,{cache:"no-store",redirect:"error"})).json(),inventory);
            assert.match(inventoryCopy.scope.historyContext,/^[0-9a-f]{64}$/);
            inventoryCopy.scope.historyContext="f".repeat(64);
            await second.route(inventory,route=>route.fulfill({json:inventoryCopy}));
            await second.evaluate(()=>window.dispatchEvent(new Event("focus")));
            await other.waitFor({state:"detached"});
            await second.getByText("Session and output history",{exact:true}).waitFor();
            await shared.getByText("Published exercise",{exact:true}).waitFor();
            console.log("A replacement viewer reset open history without changing the other client");
            await second.unroute(inventory);
            // Change the real, disposable registration from the second session.
            // Keep the publication accessible and restore the exact resource list.
            const registration="/native/tutor/api/settings/workspace/registrations";
            const resources=await second.evaluate(async ({registration,scope})=>{
              const data=await (await fetch(registration)).json();
              return data.workspaces.find(row=>row.workspace_id===scope).resources;
            },{registration,scope});
            const update=resources=>second.evaluate(async ({registration,scope,resources})=>{
              for(let attempt=0;;attempt++){
                const reply=await fetch(registration+"/"+scope,{method:"PATCH",headers:{"Content-Type":"application/json"},
                  body:JSON.stringify({resources})});
                if(reply.status!==400 || attempt===5 || !(await reply.text()).includes("Workspace data is busy."))
                  return reply.status;
                await new Promise(done=>setTimeout(done,200));
              }
            },{registration,scope,resources});
            const previous=await tab.evaluate(async url=>(await (await fetch(url)).json()).scope.historyContext,inventory);
            assert.equal(await update({...resources,skills:resources?.skills?.length===0?null:[]}),200);
            try{
              const edited=await second.evaluate(async url=>(await (await fetch(url)).json()).scope.historyContext,inventory);
              assert.match(edited,/^[a-f0-9]{64}$/);
              assert.notEqual(edited,previous);
              await tab.evaluate(()=>window.dispatchEvent(new Event("focus")));
              await shared.waitFor({state:"detached"});
            }finally{assert.equal(await update(resources),200);}
            const label=tab.getByText("Session and output history",{exact:true});
            const beforeRestore=await label.elementHandle();
            await tab.evaluate(()=>window.dispatchEvent(new Event("online")));
            await beforeRestore.waitForElementState("hidden");
            await label.click();
            await shared.getByRole("button",{name:/^Seminar results/}).click();
            await shared.getByText(/^Answer 1/).click();
            await shared.getByRole("button",{name:"Preview Exercise.md"}).click();
            await shared.getByText("Published exercise",{exact:true}).waitFor();
            console.log("Named registration edits on a second client reset history and restored the original");
          }finally{await second.close();}
          // Model access being withdrawn on a second device after the successful preview.
          await tab.route(seen[0].href,route=>route.fulfill({status:403}));
          const unexpected=[];
          tab.on("download",file=>unexpected.push(file.suggestedFilename()));
          await shared.getByRole("button",{name:"Download file"}).click();
          await shared.getByRole("alert").filter({hasText:"Check access in Chat."}).waitFor();
          assert(!await shared.getByText("Published exercise",{exact:true}).count());
          assert(!await shared.getByRole("button",{name:"Download file"}).count());
          assert.deepEqual(unexpected,[]);
          console.log("Named workspace original Chat, notebook and native publication verified");
          console.log("Publication withdrawal after preview blocked download and cleared text");
        }finally{await tab.close();}
      }
      await library.getByText("Session and output history",{exact:true}).click();
      console.log("Original output history, assistant files, pages and full trial reopening passed");
      console.log("Generated file and page links, text-only rendering, withdrawal and removal passed at three widths");
      await savedButton(/^Saved replies/);
      await savedItems.getByText("Ask for a counterexample.",{exact:true}).waitFor();
      assert.equal((await savedItems.locator("pre").textContent()).trim(),"Ask for a counterexample.");
      await savedButton(/^Chat trial/);
      await savedItems.getByText(literal,{exact:true}).waitFor();
      assert.equal(await savedItems.locator("img").count(),0);
      for(const width of [1440,390,320]){
        await page.setViewportSize({width,height:900});
        for(const node of await savedItems.locator("button:visible,pre:visible").all()){
          const b=await node.boundingBox();
          assert(b && b.x>=0 && b.x+b.width<=width+1,"Saved item width at "+width);
        }
        await savedItems.locator("pre").evaluate(el=>el.scrollIntoView({block:"center",behavior:"instant"}));
        await page.screenshot({path:path.join(out,"saved-"+width+".png")});
      }
      await page.setViewportSize({width:1440,height:900});
      await savedButton(/^Remove$/);
      await savedButton(/^Keep$/);
      await savedButton(/^Remove$/);
      await savedButton(/^Remove copy$/);
      await savedItems.getByRole("button",{name:/^Chat trial/}).waitFor({state:"detached"});
      const stages=base+"/api/stages";
      let available=true;
      await page.route(stages,route=>route.fulfill({json:{stages:available?
        [{id:"review-lesson",name:"Original lesson",sceneCount:3}]:[{id:"different",name:"Original lesson",sceneCount:3}]}}));
      await savedButton(/^Link original$/);
      await savedItems.getByText("Original lesson",{exact:true}).waitFor();
      const linked=page.waitForRequest(r=>r.url()===base+"/gateway/skill-library/saved/save");
      await savedButton(/^Link$/);
      assert.deepEqual((await linked).postDataJSON(),{kind:"lessons",sourceId:"review-lesson"});
      await savedItems.getByText("Linked",{exact:true}).waitFor();
      await savedButton(/^Close picker$/);
      const savedSearch=savedItems.getByLabel("Search saved history");
      await savedSearch.fill("Original lesson");
      await savedButton(/^Original lesson/);
      const lessonLink=savedItems.getByRole("link",{name:/^Open original/});
      await lessonLink.waitFor();
      assert.equal(await lessonLink.getAttribute("href"),"/classroom/review-lesson");
      available=false;
      await page.evaluate(()=>window.dispatchEvent(new Event("focus")));
      await savedItems.getByText("Original unavailable. Your link is still saved.",{exact:true}).waitFor();
      assert(!await lessonLink.count());
      assert(!await savedItems.getByText("Original lesson",{exact:true}).count());
      available=true;
      await savedButton(/^Check again$/);
      await lessonLink.waitFor();
      assert.equal(await savedSearch.inputValue(),"Original lesson");
      assert.equal(await lessonLink.getAttribute("href"),"/classroom/review-lesson");
      console.log("Restored link in place without choosing another lesson with the same title");
      await savedButton(/^Remove$/);
      await savedButton(/^Remove link$/);
      await savedItems.getByText("Remove just this link?").waitFor({state:"detached"});
      for(const [kind,tab,source,payload,target] of [
        ["sessions","Classroom runs","/api/agent/sessions",
          [{id:"test-run",title:"Selected original",status:"succeeded"}],"/workspace?session=test-run"],
        ["notes","Notebooks","/native/tutor/api/notebooks?dt_workspace=",
          {notebooks:[{id:"saved-note",name:"Selected original",record_count:2}]},"/notebooks/saved-note?dt_workspace="],
        ["skills","Skill chats","/gateway/skill-chats",
          {chats:[{chatId:"saved-skill",title:"Selected original"}]},"/skill-chat?id=saved-skill"],
      ]){
        const url=base+source;
        const fixture=route=>route.fulfill({json:payload});
        await page.route(url,fixture);
        await savedButton(/^Link original$/);
        await savedButton(tab);
        await savedItems.getByText("Selected original",{exact:true}).waitFor();
        const saving=page.waitForRequest(r=>r.url()===base+"/gateway/skill-library/saved/save");
        await savedButton(/^Link$/);
        assert.equal((await saving).postDataJSON().kind,kind);
        await savedItems.getByText("Linked",{exact:true}).waitFor();
        await savedButton(/^Close picker$/);
        await savedButton(/^Selected original/);
        await lessonLink.waitFor();
        assert.equal(await lessonLink.getAttribute("href"),target);
        await savedButton(/^Remove$/);
        await savedButton(/^Remove link$/);
        await savedItems.getByText("Remove just this link?").waitFor({state:"detached"});
        await page.unroute(url,fixture);
      }
      console.log("Notebook and skill conversation links opened their original destinations");
      await page.unroute(stages);
      console.log("Original lesson link checked against current access without copying the lesson");
      await savedButton(/^Versions$/);
      await savedButton(/^my-study-check-v2/);
      await savedButton(/^Use as draft$/);
      await press("Keep draft");
      assert.equal(await instructions.inputValue(),original);
      await library.getByText("Saved versions and outputs",{exact:true}).click();
      await savedButton(/^my-study-check-v2/);
      await savedButton(/^Use as draft$/);
      await press("Replace draft");
      assert.equal(await instructions.inputValue(),"New version text.");
      assert.equal(await form.locator("input[type=checkbox]:checked").count(),0);
      console.log("Saved skill versions, answer-only copies and private restore verified at three widths");
      assert.equal(writes,0);
      console.log("Trial consent, result export, clear and checkpoint restoration passed at three widths");
      page.off("request",count);
      await library.getByRole("button",{name:"Close form",exact:true}).click();
      console.log("Version draft, original comparison, cancel and restore verified without writes");
    }
    console.log("Verified personal skill, exact version, destinations, and installation at three widths");
    await page.goBack();
    await editor.waitFor();
    assert.equal(await editor.inputValue(),"Private skill navigation draft");
    await menu.locator(":scope > summary").click();
    const option=menu.getByRole("option",{name:/^my-study-check\b/i});
    const gate=()=>page.waitForResponse(r=>r.url()===base+"/gateway/skill-library/select");
    const firstCheck=gate();
    await option.click();
    const verified=await firstCheck;
    assert.equal(verified.status(),200);
    assert.equal((await verified.json()).versionRef,versionRef);
    await menu.locator('[role="option"][aria-selected="true"]').filter({hasText:handle}).waitFor();
    await option.click();
    assert.equal(await editor.inputValue(),"Private skill navigation draft");
    console.log("New skill selected and deselected in the original Chat picker");
    const second=await browser.newPage({serviceWorkers:"block"});
    await second.route("**/*",route=>new URL(route.request().url()).origin===base ? route.continue() : route.abort());
    const ready=second.waitForResponse(r=>r.url().startsWith(base+"/gateway/skill-library?") && r.status()===200);
    await second.goto(base+"/skills",{waitUntil:"domcontentloaded"});
    const available=await (await ready).json();
    assert(available.skills.some(r=>r.name===handle),"Second session missing the installed skill");
    const candidate=second.getByRole("listitem").filter({has:second.getByRole("heading",{name:handle,exact:true})});
    const nativeEdit=async (description,client=second)=>{
      const status=await client.evaluate(async ({handle,description})=>{
        const res=await fetch("/native/tutor/api/skills/"+handle+"?dt_workspace=",{
          method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify({description})
        });
        return res.status;
      },{handle,description});
      assert.equal(status,200);
    };
    second.setDefaultTimeout(14000);
    try {
      await candidate.getByRole("button",{name:"Use in Chat"}).click();
      const offer=second.locator('[data-camus-skill-offer="tutor"]:visible');
      await offer.getByText("Version "+versionRef.slice(7,19)).waitFor();
      await offer.getByLabel("Study topic").fill("Why does ice float?");
      await offer.getByText("Study options",{exact:true}).click();
      await offer.getByRole("combobox",{name:"Current level",exact:true}).selectOption("beginner");
      await second.reload({waitUntil:"domcontentloaded"});
      await second.getByTitle("Unfinished skill draft",{exact:true}).click();
      await second.getByRole("button",{name:"Resume skill draft",exact:true}).click();
      await offer.getByText("Version "+versionRef.slice(7,19)).waitFor();
      assert.equal(await offer.getByLabel("Study topic").inputValue(),"Why does ice float?");
      const level=offer.getByRole("combobox",{name:"Current level",exact:true});
      assert.equal(await level.inputValue(),"beginner");
      await level.selectOption("");
      await offer.getByText("Study options",{exact:true}).press("Enter");
      await level.waitFor({state:"hidden"});
      console.log("Personal invitation and expanded study options restored against fresh native inventory");
      const input=second.locator("textarea:visible").first();
      await input.fill("Keep existing text");
      await offer.getByLabel("Study topic").fill("/unrelated");
      await offer.getByRole("button",{name:"Add to draft"}).click();
      await offer.getByRole("alert").waitFor();
      assert.equal(await input.inputValue(),"Keep existing text");
      await offer.getByLabel("Study topic").fill("Why does ice float?");
      await offer.getByText("Study options",{exact:true}).click();
      await offer.getByRole("combobox",{name:"Activity",exact:true}).selectOption("compare");
      await offer.getByRole("button",{name:"Add to draft"}).click();
      await offer.getByRole("alert").waitFor();
      assert.equal(await input.inputValue(),"Keep existing text");
      await offer.getByLabel("Compare with").fill("oil");
      await offer.getByRole("combobox",{name:"Current level",exact:true}).selectOption("beginner");
      assert.equal(await offer.getByLabel("Draft preview").textContent(),"Why does ice float?\nActivity: Compare with oil\nLevel: Beginner");
      async function checkOffer(target,name){
        for(const width of [1440,390,320]){
          await second.setViewportSize({width,height:900});
          await target.getByLabel("Draft preview").waitFor();
          await target.getByRole("button",{name:"Add to draft"}).scrollIntoViewIfNeeded();
          const area=await target.boundingBox();
          assert(area && area.x>=-1 && area.x+area.width<=width+1,name+" launcher width "+width);
          assert(await target.evaluate(node=>node.scrollWidth<=node.clientWidth+1),name+" launcher overflow "+width);
          await second.screenshot({path:path.join(out,"launch-"+name+"-"+width+".png")});
        }
        await second.setViewportSize({width:1280,height:720});
      }
      // Edit the real disposable copy in the first session while the second
      // still has a question and study options. No submission is needed.
      const blocked=offer.getByText("This skill changed or is unavailable. Your draft is kept here.",{exact:true});
      const refreshOffer=()=>second.evaluate(()=>window.dispatchEvent(new Event("focus")));
      await nativeEdit("Another session changed this skill.",page);
      await refreshOffer();
      await blocked.waitFor();
      assert(!await offer.getByRole("button",{name:"Add to draft"}).isEnabled());
      assert.equal(await input.inputValue(),"Keep existing text");
      assert.equal(await offer.getByLabel("Compare with").inputValue(),"oil");
      await nativeEdit("Compare observations and examples.",page);
      await refreshOffer();
      await blocked.waitFor({state:"detached"});
      console.log("A native edit from another session paused the personal invitation and kept both drafts");
      await checkOffer(offer,"chat");
      assert.equal(await offer.getByLabel("Compare with").inputValue(),"oil");
      assert.equal(await offer.getByRole("combobox",{name:"Current level",exact:true}).inputValue(),"beginner");
      const next=second.waitForResponse(r=>r.url()===base+"/gateway/skill-library/select");
      await offer.getByRole("button",{name:"Add to draft"}).click();
      assert.equal((await (await next).json()).versionRef,versionRef);
      await offer.waitFor({state:"hidden"});
      assert.equal(await input.inputValue(),"Keep existing text\nWhy does ice float?\nActivity: Compare with oil\nLevel: Beginner");
      await second.locator(".camus-skill-menu:visible > summary").click();
      const picked=second.locator('.camus-skill-menu:visible [role="option"][aria-selected="true"]').filter({hasText:handle});
      await picked.waitFor();
      await picked.click();
      await second.goto(base+"/skills",{waitUntil:"domcontentloaded"});
      if(dual){
        await candidate.getByRole("button",{name:"Use in Classroom"}).click();
        await second.getByTestId("workspace-tour-skip").click();
        const draft=second.getByTestId("pro-launch-prompt");
        const confirm=second.locator('[data-camus-skill-offer="classroom"]:visible');
        await draft.fill("Keep my question /"+handle+" ");
        await confirm.getByText("Already in this draft",{exact:true}).waitFor();
        assert.equal(await confirm.getByRole("button",{name:"Add to draft"}).count(),0);
        await draft.fill("Keep my question");
        await confirm.getByLabel("Study topic").fill("What makes ice expand? --mode quiz --count 3");
        await confirm.getByLabel("Draft preview").waitFor();
        await checkOffer(confirm,"classroom");
        await confirm.getByRole("button",{name:"Add to draft"}).click();
        await draft.locator('[data-chip="skill"]').waitFor();
        assert((await draft.innerText()).includes("Keep my question"));
        assert((await draft.innerText()).includes("What makes ice expand?"));
        assert((await draft.innerText()).includes("Questions: 3"));
        await second.goto(base+"/skills",{waitUntil:"domcontentloaded"});
      }
      await candidate.waitFor();
      console.log("Skills opened the native drafts with the reviewed personal version and no automatic send");
    }catch(error){
      console.log("Synthetic draft controls",await second.evaluate(()=>({
        page:location.pathname, slots:document.querySelectorAll("[data-camus-offer-slot]").length,
        open:document.querySelectorAll(".camus-skill-menu[open]").length,
        offers:Array.from(document.querySelectorAll("[data-camus-skill-offer]"),el=>[el.dataset.camusSkillOffer,el.offsetWidth]),
        alerts:Array.from(document.querySelectorAll('[role="alert"]'),el=>el.innerText.slice(0,86))
      })).catch(()=>null));
      await second.screenshot({path:path.join(out,"handoff-failure.png")}).catch(()=>{});
      throw error;
    }
    await nativeEdit("Temporary native description.");
    await option.click();
    const useEdit=menu.getByRole("button",{name:/^Use this edit/});
    await useEdit.waitFor();
    assert.equal(await option.getAttribute("aria-selected"),"false");
    const previous=await useEdit.innerText();
    await nativeEdit("Second temporary description.");
    const newer=gate();
    await useEdit.click();
    const result=await (await newer).json();
    assert(result.confirm);
    await menu.getByRole("button",{name:"Use this edit · "+result.versionRef.slice(7,19)}).waitFor();
    assert.notEqual(await useEdit.innerText(),previous);
    assert.equal(await option.getAttribute("aria-selected"),"false");
    await useEdit.click();
    await menu.locator('[role="option"][aria-selected="true"]').filter({hasText:handle}).waitFor();
    await option.click();
    await nativeEdit("Compare observations and examples.");
    assert.equal(await editor.inputValue(),"Private skill navigation draft");
    console.log("Two changes under the open picker required a fresh decision and preserved the draft");
    if(process.env.CAMUS_CHECK_SKILL_PICKERS==="1"){
      const check=gate();
      await option.click();
      assert.equal((await (await check).json()).versionRef,versionRef);
      await menu.locator('[role="option"][aria-selected="true"]').filter({hasText:handle}).waitFor();
      await menu.locator(":scope > summary").click();
      await nativeEdit("Changed between selection and dispatch.");
      await editor.press("Enter");
      for(let i=0;i<100 && !rejected.length;i++)await page.waitForTimeout(100);
      assert.equal(sent.length,1,"Expected a single versioned native Chat command");
      assert.deepEqual(sent[0].config._camus_skill_choices,[{id:handle,layer:"account",versionRef}]);
      assert(sent[0].skills.includes(handle));
      assert(rejected.length,"Edited skill reached admission without rejection");
      await nativeEdit("Compare observations and examples.");
      console.log("Ordinary Chat carried the reviewed version and refused a late edit before model dispatch");
    }
    if(dual && process.env.CAMUS_CHECK_SKILL_PICKERS==="1"){
      const row=await page.evaluate(async handle=>{
        const response=await fetch("/api/agent/skills");
        return (await response.json()).find(r=>r.name===handle)?.id;
      },handle);
      assert(row);
      for(const width of [1440,390]){
        await page.setViewportSize({width,height:900});
        await page.goto(base+"/workspace",{waitUntil:"domcontentloaded"});
        if(width===1440){
          await page.getByTestId("workspace-tour-skip").click();
          await page.getByTestId("workspace-tour").waitFor({state:"hidden"});
        }
        const prompt=page.getByTestId("pro-launch-prompt");
        await prompt.click();
        await page.getByTestId("pro-launch-skill").click();
        const target=page.getByTestId("workbench-skill-option-"+row);
        await target.waitFor();
        const approval=gate();
        await target.click();
        const res=await approval;
        assert.equal(res.status(),200);
        assert.equal((await res.json()).versionRef,versionRef);
        await prompt.locator('[data-chip="skill"]').waitFor();
        assert((await prompt.innerText()).includes(handle));
        await page.getByTestId("workbench-skill-menu").waitFor({state:"hidden"});
        assert(await prompt.evaluate(node=>node===document.activeElement));
        const frame=await page.locator("#merge-native-content .ws-root:visible").boundingBox();
        await assertClearOfNavigation(page, frame, "Classroom");
        const chip=await prompt.locator('[data-chip="skill"]').boundingBox();
        assert(chip && chip.y>frame.y && chip.y+chip.height<frame.y+frame.height);
        await page.screenshot({path:path.join(out,"classroom-skill-"+width+".png")});
        if(width===1440){
          // A separate browser profile uses the same local owner. Exercise
          // only a new disposable skill, never an existing account's files.
          const uploaded=await second.evaluate(async()=>{
            const form=new FormData();
            const file="---\nname: my-queue-check\ntitle: Read later\ndescription: Check a changed draft.\n---\nTest just this question.\n";
            form.set("file",new File([file],"SKILL.md",{type:"text/markdown"}));
            const res=await fetch("/api/agent/skills",{method:"POST",body:form});
            const data=await res.json().catch(()=>({}));
            return {status:res.status,id:data.id,reason:data.error?.slice(0,90)};
          });
          assert.equal(uploaded.status,201,"Second session upload "+JSON.stringify(uploaded));
          const transient=uploaded.id;
          assert.match(transient||"",/^usk_[a-zA-Z0-9_-]+$/);
          const selected=await page.evaluate(async id=>{
            const csrf=(await (await fetch("/gateway/auth/csrf")).json()).csrfToken;
            const choose=confirm=>fetch("/gateway/skill-library/select",{method:"POST",
              headers:{"Content-Type":"application/json","X-CSRF-Token":csrf},
              body:JSON.stringify({engine:"classroom",workspace:"",id,layer:"user",confirm})}).then(r=>r.json());
            const review=await choose(null);
            if(!review.confirm)return null;
            const {versionRef}=await choose(review.confirm);
            return {id,versionRef};
          },transient);
          assert.match(selected?.versionRef||"",/^sha256:[0-9a-f]{64}$/);
          const command=async(url,payload)=>page.evaluate(async({url,payload})=>{
            const response=await fetch(url,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
            const {id,errorCode}=await response.json().catch(()=>({}));
            return {status:response.status,id,errorCode};
          },{url,payload});
          const draft={prompt:"/my-queue-check Check",stageId:"fixture-reopen",existingCourse:true,camusSkillChoices:[selected]};
          const created=await command("/api/agent/sessions",draft);
          assert.equal(created.status,202,"Idle Classroom admission "+JSON.stringify(created));
          assert(created.id);
          const removed=await second.evaluate(async id=>(await fetch("/api/agent/skills/"+id,{method:"DELETE"})).status,transient);
          assert.equal(removed,204);
          assert.equal((await command("/api/agent/sessions",draft)).status,409);
          assert.equal((await command("/api/agent/sessions/"+created.id+"/messages",{
            text:draft.prompt,camusSkillChoices:draft.camusSkillChoices})).status,409);
          await second.close();
          assert((await prompt.innerText()).includes(handle));
          console.log("Independent Classroom session withdrew its disposable skill. New and follow-up requests refused");
        } else {
          const submitted=page.waitForResponse(r=>r.request().method()==="POST" && r.url()===base+"/api/agent/sessions");
          await page.getByTestId("pro-launch-start").click();
          const created=await submitted;
          const body=created.request().postDataJSON();
          assert.deepEqual(body.camusSkillChoices,[{id:row,versionRef}]);
          assert.equal(created.status(),202,"Native Classroom admission failed "+created.status());
          const info=await created.json();
          assert(info.id && info.skillId===row && !JSON.stringify(info).includes(versionRef));
          console.log("Classroom picker sent its exact version into the native session without leaking it to history");
        }
      }
      console.log("Original Classroom menu selected the same version on desktop and phone");
    }
    console.log("Skills library, scoped filters, refresh, draft and three widths passed",
      inventory.skills.length,"rows",inventory.engines.classroom.status);
  } catch (error) {
    await page.screenshot({path:path.join(out,"chat-failure.png")});
    console.log("Fixture location",new URL(page.url()).pathname);
    throw error;
  } finally { await browser.close(); }
}
run(...process.argv.slice(2)).catch(err=>{console.error(err); process.exitCode=1;});
