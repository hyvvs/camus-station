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
      await controls.last().evaluate(button=>button.scrollIntoView({block:"center",behavior:"instant"}));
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
    await importer.locator("input[accept^='.zip']").setInputFiles(path.join(out,"sample.zip"));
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
    await button(page,"Apply update");
    await status(page,"study-sample · Version changed. Enable it when you’re ready.");
    await open();
    await button(page,"Review rollback");
    const refreshed=page.waitForResponse(r=>r.request().method()==="GET" && r.url().includes("/skill-library?"));
    await button(page,"Roll back");
    await refreshed;
    await open();
    await button(page,"Review update");
    await button(page,"Cancel");
    await button(page,"Remove package");
    await button(page,"Confirm removal");
    await status(page,"study-sample · Package removed.");
    console.log("Package inspection, selection, staged drop, rollback and removal verified");
    await go("/skills");
    const panel=page.locator("#skill-permissions:visible");
    await panel.locator(":scope > summary").click();
    await status(panel,"Approved starter");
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
