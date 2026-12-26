// Run only with check_fresh_runtime.py. No desktop browser, owner data or providers.
const {chromium}=require(require.resolve("playwright",{paths:[process.cwd()+"/upstream/deeptutor/web"]}));
const assert=require("node:assert/strict");
const path=require("node:path");
const [base,out]=process.argv.slice(2);
const sizes=[1440,2000,1024,851,768,390,320];
async function run(){
  assert(["http://shell.localhost:18107","http://localhost:18107"].includes(base));
  const browser=await chromium.launch({headless:true,executablePath:process.env.CAMUS_HEADLESS_BROWSER,
    args:["--no-proxy-server","--disable-background-networking","--host-resolver-rules=MAP shell.localhost 127.0.0.1"]});
  try {
    const page=await browser.newPage({serviceWorkers:"block",locale:"en-US",reducedMotion:"reduce"});
    const errors=[];
    page.on("pageerror",error=>errors.push(error.name));
    await page.route("**/*",route=>new URL(route.request().url()).origin===base?route.continue():route.abort());
    page.setDefaultTimeout(12000);
    const visible=selector=>page.locator(selector+":visible").first();
    const settle=async()=>{
      await page.evaluate(()=>document.fonts.ready);
      await page.waitForTimeout(360);
    };
    const resize=async width=>{
      await page.mouse.move(2,2);
      await page.setViewportSize({width,height:width<500?844:900});
      await settle();
    };
    const save=async name=>{
      const {width}=page.viewportSize();
      if(width===1440||width===390)await page.screenshot({path:path.join(out,"research-"+name+"-"+width+".png")});
    };
    const load=async (url,selector)=>{
      await page.goto(base+url,{waitUntil:"domcontentloaded"});
      await visible(selector).waitFor();
      await settle();
    };
    const fit=async()=>{
      const issues=await page.evaluate(()=>{
        const issues=[];
        if(document.documentElement.scrollWidth>innerWidth+1)issues.push("document overflow");
        for(const node of document.querySelectorAll(".desktop-header a,.desktop-header button,.desktop-dock .dock-item")){
          const r=node.getBoundingClientRect();
          if(!r.width||!r.height)continue;
          if(r.left< -1||r.right>innerWidth+1||r.bottom>innerHeight+1||r.top< -1)issues.push("edge "+node.getAttribute("aria-label"));
          if(!node.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2)))issues.push("covered "+node.getAttribute("aria-label"));
        }
        return issues;
      });
      assert.deepEqual(issues,[],page.url()+" at "+page.viewportSize().width+" "+issues.join(", "));
    };
    await resize(1440);
    await load("/",'.home-dashboard[data-chats-loaded="true"]');
    assert(await page.evaluate(()=>["Space Grotesk","IBM Plex Mono"].every(font=>
      [...document.fonts].some(f=>f.family.replaceAll('"','')===font && f.status==="loaded"))),"Both local fonts load");
    assert(await page.evaluate(()=>document.querySelector('link[href="/desktop/station.css"]').sheet?.cssRules.length>10));
    for(const width of sizes){
      await resize(width);
      await fit();
      await page.waitForFunction(()=>{
        const c=document.querySelector(".terrain-study canvas");
        return c?.width>0 && c.getContext("2d").getImageData(0,0,c.width,c.height).data.some((v,i)=>i%4===3&&v>120);
      });
      await save("home");
    }
    await resize(1440);
    for(const name of ["Impact basin","Wave interference","Ridged terrain"]){
      await page.getByRole("button",{name:"Next figure"}).click();
      await page.locator("figcaption",{hasText:name}).waitFor();
      await settle();
      if(name==="Impact basin")await save("basin");
    }
    const nav=key=>'[data-settings-id="'+key+'"]';
    const current=key=>nav(key)+'[aria-current="page"]';
    const inspect=async(key,box)=>{
      await page.locator(current(key)).first().waitFor({state:"attached"});
      const result=[];
      for(const width of sizes){
        await resize(width);
        await save(key);
        await fit();
        const panel=await visible(box).boundingBox();
        const search=await visible(".workspace-settings-nav .settings-search").boundingBox();
        const heading=await visible(".workspace-settings-nav .settings-nav-heading").boundingBox();
        result.push([panel.x,panel.width,panel.y,panel.height,heading.x,heading.y,search.x,search.y,search.width]);
        const clipped=await visible(box).evaluate(el=>Array.from(el.querySelectorAll("button,input,select")).filter(n=>{
          const rect=n.getBoundingClientRect();return rect.width>0 && rect.height>0 && rect.right>innerWidth+1 &&
            !n.closest(".overflow-x-auto,.overflow-auto,[hidden]");
        }).length);
        assert.equal(clipped,0,"controls outside viewport "+key+" "+width+" "+clipped);
        if(key==="connections"){
          assert(await visible(".workspace-settings-content").evaluate(el=>{
            el.scrollTop=100;
            const moved=el.scrollHeight<=el.clientHeight || el.scrollTop>0;
            el.scrollTop=0;return moved;
          }),"Settings editor can scroll "+width);
        }
      }
      await resize(1440);
      return result;
    };
    await load("/settings/connections","[data-connections-ready=true]");
    const reference=await inspect("connections",".workspace-settings");
    for(const [key,panel] of [["tutor-connections","[data-settings-shell]"],["classroom-providers","[data-camus-settings=true]"]]){
      await visible(nav(key)).click();
      const next=await inspect(key,panel);
      next.forEach((rect,i)=>rect.forEach((n,j)=>assert(Math.abs(n-reference[i][j])<=1,
        key+" "+sizes[i]+" axis "+j+" got "+n+" expected "+reference[i][j])));
    }
    console.log("Settings geometry and navigation agree at",sizes.join(", "));
    await visible(nav("connections")).click();
    await visible("[data-connections-ready=true]").waitFor();
    await load("/settings/provider-profiles",current("tutor-connections"));
    await load("/classroom#settings/providers",current("classroom-providers"));
    await load("/classroom","[data-testid=pro-workspace-home]");
    const skip=page.getByTestId("workspace-tour-skip");
    if(await skip.isVisible())await skip.click();
    await page.locator(".station-lesson-heading").waitFor();
    await settle();await fit();await save("classroom");
    for(const [url,selector,name] of [["/chat",".dt-composer-surface textarea","chat"],["/learning",".dt-page-grid","library"],["/skills","#skills-title","skills"]]){
      await load(url,selector);
      for(const w of [1440,390,320]){
        await resize(w);await fit();await save(name);
      }
      await resize(1440);
    }
    await load("/settings/appearance",".interface-setting select");
    await save("appearance");
    const selector=visible(".interface-setting select");
    const snapshot=()=>page.evaluate(async()=>(await (await fetch("/gateway/desktop")).json()).appearance);
    const previous=await snapshot();
    await selector.selectOption("classic");
    await page.reload({waitUntil:"domcontentloaded"});
    await visible('html[data-camus-design="classic"] .interface-setting select').waitFor();
    assert.equal(await selector.inputValue(),"classic");
    await save("classic");
    await selector.selectOption("research");
    await page.waitForSelector('html[data-camus-design="research"]');
    assert.deepEqual(await snapshot(),previous);
    assert.deepEqual(errors,[]);
    console.log("Production UI, fonts, figures, native routes and device rollback verified");
  } finally {await browser.close();}
}
run().catch(error=>{console.error(error.stack?.slice(0,950));process.exitCode=1;});
