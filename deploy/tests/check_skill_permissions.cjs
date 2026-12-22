// Only for the disposable starter installed in check_fresh_runtime.
const {chromium}=require(require.resolve("playwright",{paths:[__dirname,__dirname+"/../../upstream/deeptutor/web"]}));
const assert=require("node:assert/strict");
const path=require("node:path");
async function run(base,out,sid){
  assert(["http://shell.localhost:18107","http://localhost:18107"].includes(base));
  assert.match(sid,/^camus_[a-f0-9]{32}$/);
  const browser=await chromium.launch({headless:true,executablePath:process.env.CAMUS_HEADLESS_BROWSER,
    args:["--no-proxy-server","--disable-background-networking","--host-resolver-rules=MAP shell.localhost 127.0.0.1"]});
  const page=await browser.newPage({serviceWorkers:"block",viewport:{width:1440,height:900}});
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
  async function checkLayout(panel,name){
    for(const width of [1440,390,320]){
      await page.setViewportSize({width,height:900});
      if(name==="chat"){
        // The native layout mounts a different toolbar at the phone breakpoint.
        await page.reload({waitUntil:"domcontentloaded"});
        const menu=page.locator(".camus-skill-menu:visible");
        await status(menu.locator(":scope > summary"),"Blocked");
        await menu.locator(":scope > summary").click();
        await panel.locator(":scope > summary").click();
        await status(panel,"Blocked here");
      }
      const controls=panel.locator("summary:visible,button:visible");
      const target=name==="search"?panel.getByLabel("Public GitHub search"):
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
    await importer.getByText("Find skills on GitHub",{exact:true}).click();
    const search=importer.getByLabel("Public GitHub search");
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
    await importer.locator("input[accept^='.zip']").setInputFiles(path.join(out,"sample.zip"));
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
    await checkLayout(importer,"import");
    await button(importer,"Install package");
    await status(page,"study-sample · Installed off in General.");
    await page.getByText(/^Package · Off in General/).click();
    await page.getByText("Package contents and origin",{exact:true}).click();
    await button(page,"Review installed files");
    await status(page,"Local ZIP");
    await button(page,"Add skill");
    const bytes=require("node:fs").readFileSync(path.join(out,"change.zip")).toString("base64");
    await importer.getByText(/^Drop one ZIP/).evaluate((area,body)=>{
      const dataTransfer=new DataTransfer();
      dataTransfer.items.add(new File([Uint8Array.from(atob(body),ch=>ch.charCodeAt(0))],"change.zip",{type:"application/zip"}));
      area.dispatchEvent(new DragEvent("drop",{dataTransfer,bubbles:true,cancelable:true}));
    },bytes);
    await importer.getByLabel("MIT",{exact:true}).check();
    await importer.getByLabel(/I verified the origin/).check();
    await button(importer,"Stage update");
    await status(page,"study-sample · Update staged for review.");
    const open=async()=>{
      const toggle=page.getByText(/^Package · Off in General/);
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
    await button(page,"Apply update");
    await status(page,"study-sample · Version changed. Enable it when you’re ready.");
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
    await button(page,"Enable in General");
    await status(page,"study-sample · Enabled in General.");
    const general=page.locator("#skill-permissions:visible");
    await general.locator(":scope > summary").click();
    await button(general,"Allow instructions");
    await button(general,"Confirm");
    const entry=page.getByRole("listitem").filter({has:page.getByRole("heading",{name:"study-sample",exact:true})});
    await entry.getByRole("button",{name:"Use in Chat",exact:true}).waitFor();
    assert.equal(await entry.getByRole("button",{name:"Use in Classroom",exact:true}).count(),
      process.env.CAMUS_TEST_PACKAGE_CLASSROOM==="1"?1:0);
    await button(entry,"Use in Chat");
    const invitation=page.locator('[data-camus-skill-offer="tutor"]:visible');
    const gate=()=>page.waitForResponse(r=>r.url()===base+"/gateway/skill-library/select");
    await invitation.getByRole("combobox",{name:"Skill action"}).selectOption("review");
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
    await invitation.waitFor({state:"hidden"});
    assert((await page.locator("textarea:visible").first().inputValue()).includes(prompt));
    const choices=page.locator(".camus-skill-menu:visible");
    await choices.locator(":scope > summary").click();
    const active=choices.getByRole("option",{name:/^study-sample/});
    await choices.getByRole("option",{name:/^study-sample/,selected:true}).waitFor();
    await active.click();
    await choices.getByRole("option",{name:/^study-sample/,selected:false}).waitFor();
    const picked=gate();
    await active.click();
    const decision=await (await picked).json();
    assert.equal(decision.review,"package-instructions");
    assert.deepEqual(decision,original);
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
      await button(entry,"Use in Classroom");
      await page.getByTestId("workspace-tour-skip").click();
      const draft=page.getByTestId("pro-launch-prompt");
      const offer=page.locator('[data-camus-skill-offer="classroom"]:visible');
      await offer.getByLabel("Study topic").fill("/review --chapter 4 --focus Practice");
      await offer.getByLabel("Draft preview").filter({hasText:"Focus: Practice"}).waitFor();
      assert.equal(await offer.getByLabel("Draft preview").textContent(),prompt);
      await button(offer,"Dismiss");
      await draft.fill("A short study session");
      await page.getByTestId("pro-launch-skill").click();
      const approval=gate();
      await page.getByTestId("workbench-skill-option-"+decision.id).click();
      assert.equal((await (await approval).json()).versionRef,decision.versionRef);
      const chip=draft.locator('[data-chip="skill"]');
      await chip.waitFor();
      assert((await chip.innerText()).includes("study-sample"));
      assert(!(await draft.innerText()).includes(decision.id));
      const submit=page.waitForResponse(r=>r.request().method()==="POST" && r.url()===base+"/api/agent/sessions");
      await page.getByTestId("pro-launch-start").click();
      const created=await submit;
      assert.deepEqual(created.request().postDataJSON().camusSkillChoices,[{id:decision.id,versionRef:decision.versionRef}]);
      assert.equal(created.status(),202);
      console.log("Imported instructions reached Classroom admission at the Chat version");
      await go("/skills");
    }
    await general.locator(":scope > summary").click();
    const card=general.locator("div").filter({has:page.getByText("study-sample",{exact:true})})
      .filter({has:page.getByRole("button",{name:"Revoke access",exact:true})}).last();
    await button(card,"Revoke access");
    await button(card,"Confirm");
    await status(general,"Blocked in General");
    await entry.waitFor();
    assert(!await entry.getByRole("button",{name:"Use in Chat"}).count());
    await entry.getByText(/^Package · On in General/).click();
    console.log("Reviewed package picked in Chat, revoked and removed from launch choices");
    await button(entry,"Remove package");
    await button(page,"Confirm removal");
    await status(page,"study-sample · Package removed.");
    console.log("Package inspection, selection, staged drop, rollback and removal verified");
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
      await button(panel,"Allow in Telegram");
      await button(panel,"Confirm");
      await panel.getByText("Prepare a Telegram question",{exact:true}).click();
      await panel.getByLabel("Telegram question",{exact:true}).fill("Direct question");
      assert.match(await panel.getByText(/^@cs-telegram-/).innerText(),/^@cs-telegram-[0-9a-f]{20} Direct question$/);
      for(const channel of ["Slack","Mattermost","Feishu","NapCat","WhatsApp","Zulip","Teams","WeCom","QQ","DingTalk"]){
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
        await button(panel,"Revoke for "+channel);
        await button(panel,"Confirm");
        await panel.getByRole("button",{name:"Allow in "+channel,exact:true}).waitFor();
        assert(!await panel.getByRole("button",{name:"Revoke saving from "+channel}).count());
      }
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
    await button(access,"Allow");
    await status(access,"Allowed here");
    await page.reload({waitUntil:"domcontentloaded"});
    await menu.locator(":scope > summary").getByText("Socratic tutor",{exact:true}).waitFor();
    await menu.locator(":scope > summary").click();
    await access.locator(":scope > summary").click();
    await status(access,"Allowed here");
    console.log("Verified Skills, Settings and Chat grants, withdrawal, cancellation and reload at three widths");
  }catch(error){
    await page.screenshot({path:path.join(out,"permissions-failure.png")}).catch(()=>{});
    throw error;
  }finally{await browser.close();}
}
run(...process.argv.slice(2)).catch(e=>{console.error(e);process.exitCode=1;});
