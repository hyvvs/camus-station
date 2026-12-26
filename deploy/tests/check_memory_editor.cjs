// Only called after a cold restore of the synthetic method review fixture.
const assert=require("node:assert/strict");
const path=require("node:path");
const {chromium}=require(require.resolve("playwright",{paths:[__dirname+"/../../upstream/deeptutor/web"]}));
const [origin,output]=process.argv.slice(2);
assert(["http://shell.localhost:18107","http://localhost:18107"].includes(origin));
assert.equal(path.dirname(output),path.resolve(".phase0-artifacts"));
assert.match(path.basename(output),/^camus-runtime-smoke-[0-9a-f]{10}$/);

async function main(){
  const browser=await chromium.launch({executablePath:process.env.CAMUS_HEADLESS_BROWSER,headless:true,
    args:["--no-proxy-server","--disable-background-networking","--host-resolver-rules=MAP shell.localhost 127.0.0.1"]});
  const pages=[],errors=[];
  const button=(p,name)=>p.getByRole("button",{name,exact:true});
  const editor=p=>p.locator('[data-camus-memory="workbench"]').getByRole("textbox",{name:"Edit raw",exact:true});
  async function visit(){
    const context=await browser.newContext({serviceWorkers:"block",locale:"en-US",viewport:{width:1440,height:900}});
    await context.route("**/*",route=>new URL(route.request().url()).origin===origin ? route.continue() : route.abort());
    const p=await context.newPage();
    pages.push(p);
    p.setDefaultTimeout(15500);
    p.on("pageerror",e=>errors.push(e.name));
    await p.goto(origin+"/memory/l3/profile",{waitUntil:"domcontentloaded"});
    await button(p,"Edit raw").click();
    assert.equal(await editor(p).inputValue(),"");
    return p;
  }
  async function save(p,status){
    const [reply]=await Promise.all([
      p.waitForResponse(r=>r.request().method()==="PUT" && r.url().includes("/api/memory/doc/L3/profile/checked")),
      button(p,"Save").click()
    ]);
    assert.equal(reply.status(),status);
    assert.match(reply.headers()["cache-control"],/no-store/);
    if(status===200) await button(p,"Edit raw").waitFor();
  }
  try{
    // Establish the initial study context before another browser joins.
    const a=await visit(), b=await visit();
    await editor(b).fill("An unfinished example");
    await editor(a).fill("# Current version");
    await save(a,200);
    await save(b,409);
    const conflict=b.getByRole("alert").filter({hasText:"Memory changed elsewhere"});
    await conflict.getByText("# Current version").waitFor();
    assert(await button(b,"Save").isDisabled());
    assert.equal(await editor(b).inputValue(),"An unfinished example");
    assert.equal(await b.evaluate(()=>JSON.stringify(localStorage).includes("An unfinished example")),false);
    await b.screenshot({path:path.join(output,"memory-conflict.png")});
    await button(b,"Keep my draft and edit against this version").click();
    assert.equal(await editor(b).inputValue(),"An unfinished example");
    await editor(b).fill("# Current version with example");
    await save(b,200);
    await a.reload({waitUntil:"domcontentloaded"});
    await button(a,"Edit raw").click();
    assert.equal(await editor(a).inputValue(),"# Current version with example");
    await editor(a).fill("Uncommitted");
    await button(a,"Cancel").click();
    await button(a,"Edit raw").click();
    assert.equal(await editor(a).inputValue(),"# Current version with example");
    assert.deepEqual(errors,[]);
    console.log("Independent Memory editors preserved latest correction, unsaved draft, deliberate merge and cancel");
  } catch(e) {
    for(const [i,p] of pages.entries()) await p.screenshot({path:path.join(output,"memory-failure-"+i+".png")}).catch(()=>{});
    throw e;
  } finally {await browser.close();}
}
main().catch(e=>{console.error(e);process.exitCode=1;});
