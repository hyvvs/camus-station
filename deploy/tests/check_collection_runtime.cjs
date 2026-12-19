// The disposable ten-service stack on port 18107 only. No user browser state.
const assert = require("node:assert/strict");
const path = require("node:path");
const fs = require("node:fs");
const {chromium} = require(require.resolve("playwright", {paths:[__dirname, __dirname+"/../../upstream/deeptutor/web"]}));

async function check(base,out,phase) {
  assert(["http://shell.localhost:18107","http://localhost:18107"].includes(base));
  assert(["before","after"].includes(phase));
  const {material, sha}=JSON.parse(fs.readFileSync(path.join(out,"recording.json"),"utf8"));
  const browser=await chromium.launch({executablePath:process.env.CAMUS_HEADLESS_BROWSER,headless:true,
    args:["--no-proxy-server","--disable-background-networking","--host-resolver-rules=MAP shell.localhost 127.0.0.1"]});
  const page=await browser.newPage({serviceWorkers:"block", viewport:{width:phase==="before"?1440:390,height:900}});
  page.setDefaultTimeout(16000);
  await page.route("**/*",route=>new URL(route.request().url()).origin===base?route.continue():route.abort());
  const panel=page.locator(".document-study:visible");
  const button=name=>panel.getByRole("button",{name,exact:typeof name==="string"});
  const errors=[];
  page.on("pageerror",error=>errors.push(error.message.slice(0,100)));
  const api=(url,data,method=data?"POST":"GET")=>page.evaluate(async({url,data,method})=>{
    const response=await fetch(url,{method,headers:{"Content-Type":"application/json"},body:JSON.stringify(data),cache:"no-store"});
    if(!response.ok)throw Error(method+" "+url+" "+response.status);
    return response.json();
  },{url,data,method});
  try {
    await page.goto(base+"/",{waitUntil:"domcontentloaded"});
    await panel.waitFor();
    const before=await api("/gateway/study-context/materials");
    const root="/native/tutor/api/reading";
    const list=()=>api(root+"/workspaces?dt_workspace=");
    const stages=()=>api("/api/stages");
    const file=path.join(out,"stage.json");
    const generated=fs.existsSync(file) && JSON.parse(fs.readFileSync(file,"utf8"));
    const stage=(await stages()).stages.find(row=>generated?row.id===generated:row.name==="Optics lesson");
    assert(stage);
    if(generated) {
      const doc=await api("/api/stages/"+encodeURIComponent(stage.id));
      assert.deepEqual(doc.scenes.map(s=>s.id),["scene-o1","scene-o2","scene-o3"]);
      assert.equal(doc.scenes[1].actions[0].text,"Say Body");
    }
    if(phase==="before") {
      const {folder}=await api("/api/folders",{name:"Seminars"});
      await api("/api/folders/members",{stageId:stage.id,folderId:folder.id});
      await api(root+"/workspaces?dt_workspace=",{title:"Seminars",material_ids:[material]});
    }
    const group=(await list()).workspaces.find(row=>row.title==="Seminars");
    assert(group.tabs.some(tab=>tab.material.material_id===material));
    assert((await stages()).stages.find(row=>row.id===stage.id).folderId);
    await panel.locator("summary").click();
    if (process.argv[5]==="registered") {
      await button(/CamusVault/).click();
      await panel.getByLabel("Search connected source").fill("violet");
      await button("Search").click();
      await button(/Observation/).click();
      await panel.locator(".pdf-page").filter({hasText:"violet beam"}).waitFor();
      await panel.getByLabel("Study method").selectOption(phase==="before"?"tutor":"classroom");
      await panel.getByLabel("Question for this passage").fill("Which beam?");
      await button("Review").click();
      await button("Send once").click();
      if(phase==="after") {
        await panel.getByText(/A ▢ beam/).waitFor();
        await panel.getByText("Reveal answer").click();
        assert((await panel.locator("details[open] summary").filter({hasText:"Reveal answer"}).locator("..").innerText()).includes("violet"));
      } else {
        await panel.getByText("A violet beam",{exact:true}).waitFor();
      }
      await page.screenshot({path:path.join(out,"connected-"+phase+".png")});
      await button("End access").click();
      assert.equal(await panel.getByText(/violet beam/).count(),0);
      await button(/CamusOptics/).click();
      await button(/Bench notes/).click();
      if(phase==="before")await button("Index document").click();
      await panel.getByText(/of 1 section searchable/).waitFor();
      await panel.getByLabel("Search indexed pages").fill("prism");
      await button("Search").click();
      await button(/Section 1/).click();
      assert.match(await panel.locator("mark").textContent(),/prism splits/);
      const link=panel.getByRole("link",{name:"Download original"});
      const href=await link.getAttribute("href");
      assert.match(href,/^\/native\/tutor\/api\/knowledge-bases\/[^/]+\/files\/Lenses\/Bench%20notes.txt\?dt_workspace=$/);
      assert.equal(await page.evaluate(async url=>(await fetch(url)).text(),href),
        "The prism splits the beam. A glass lens refracts the light.");
      assert(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
      await page.screenshot({path:path.join(out,"knowledge-"+phase+".png")});
      await button("Sources").click();
    }
    const groups=panel.getByRole("combobox",{name:"Collection"});
    await groups.selectOption({label:"Seminars · Lessons"});
    const entry=panel.locator(".pdf-list button").filter({hasText:stage.name});
    await entry.waitFor();
    assert.equal(await panel.locator(".pdf-list button").count(),1);
    if(generated) {
      await entry.click();
      if(phase==="before")await button("Index lesson").click();
      await panel.getByText("3 of 3 scenes searchable",{exact:true}).waitFor();
      await panel.getByLabel("Search indexed pages").fill("Body");
      await button("Search").click();
      await button(/Say Body/).click();
      const open=panel.getByRole("link",{name:"Open lesson"});
      await open.waitFor();
      assert.equal(await open.getAttribute("href"),"/classroom/"+stage.id);
      await button("Sources").click();
    }
    await groups.selectOption({label:"Seminars · Reading"});
    await button(/Lens seminar/).waitFor();
    assert.equal(await panel.locator(".pdf-list button").count(),1);
    assert(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
    await page.screenshot({path:path.join(out,"collections-"+phase+".png")});
    await button(/Lens seminar/).click();
    if(phase==="before")await button("Index document").click();
    await panel.getByText("2 of 2 segments searchable",{exact:true}).waitFor();
    await panel.getByLabel("First segment").fill("2");
    await panel.getByLabel("Search indexed pages").fill("Refraction");
    await button("Search").click();
    await button(/Refraction through a lens/).click();
    const link=panel.getByRole("link",{name:"Play from 1:13"});
    const href=await link.getAttribute("href");
    assert.equal(href,root+"/materials/"+material+"/raw?dt_workspace=#t=73");
    // Use the browser's loopback resolver for both runtime hostnames.
    const original=await page.evaluate(async url=>{
      const response=await fetch(url,{redirect:"error",cache:"no-store"});
      if(response.status!==200)throw Error("Recording unavailable");
      const bytes=await crypto.subtle.digest("SHA-256",await response.arrayBuffer());
      return Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,"0")).join("");
    },href.split("#")[0]);
    assert.equal(original,sha);
    const start=await page.evaluate(url=>new Promise((resolve,reject)=>{
      const audio=new Audio();
      const timer=setTimeout(()=>reject(Error("Recording seek timed out")),8500);
      audio.muted=true;
      audio.onerror=()=>reject(Error("Browser could not decode the recording"));
      audio.onseeked=()=>{clearTimeout(timer);resolve(audio.currentTime);audio.pause();};
      audio.src=url;
      audio.load();
    }),href);
    assert(Math.abs(start-73)<0.2);
    if(phase==="after") {
      await api(root+"/workspaces/"+group.workspace_id+"/materials/"+material+"?dt_workspace=",undefined,"DELETE");
      await api("/api/folders/members",{stageId:stage.id,folderId:null});
      await button("Sources").click();
      await button(/Lens seminar/).waitFor();
      await entry.waitFor();
      assert(!(await list()).workspaces.find(row=>row.workspace_id===group.workspace_id)?.tabs.length);
      assert(!(await stages()).stages.find(row=>row.id===stage.id).folderId);
      await button(/Lens seminar/).click();
      await panel.getByText("2 of 2 segments searchable",{exact:true}).waitFor();
    }
    assert.deepEqual(await api("/gateway/study-context/materials"),before);
    assert.deepEqual(errors,[]);
    console.log("Collections and recording seek passed",phase);
  } catch(error) {
    await page.screenshot({path:path.join(out,"collection-failure.png")});
    console.log("Collection fixture", (await panel.allTextContents()).join("").slice(0,410),errors);
    throw error;
  } finally {await browser.close();}
}
check(...process.argv.slice(2)).catch(error=>{console.error(error);process.exitCode=1;});
