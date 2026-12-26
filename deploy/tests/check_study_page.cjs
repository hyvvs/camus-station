// Run from the repository root. This profile has no real network or user data.
const fs=require("node:fs"), assert=require("node:assert/strict");
const pw=require(require.resolve("playwright",{paths:["./upstream/deeptutor/web"]}));
(async()=>{
  const b=await pw.chromium.launch({executablePath:process.env.CAMUS_HEADLESS_BROWSER,headless:true,args:["--disable-background-networking"]});
  try{
    for(const mode of ["allow","block"]){
      const p=await b.newPage({serviceWorkers:mode,offline:true});
      p.setDefaultTimeout(5000);
      const errors=[],requests=[];
      p.on("pageerror",error=>errors.push(error.message.slice(0,128)));
      await p.route("**/*",route=>{requests.push(route.request().resourceType());return route.abort()});
      // Intercept the simulated secure context locally, before opening it.
      await p.route("http://localhost:18109/",route=>route.fulfill({contentType:"text/html",body:"<!doctype html><body></body>"}));
      await p.goto("http://localhost:18109/");
      const sourceModule=fs.readFileSync("apps/shell/lib/study-page.mjs").toString("base64");
      await p.evaluate(async code=>{
        const {pageRequest,studyDocument}=await import("data:text/javascript;base64,"+code);
        const frame=document.createElement("iframe");
        frame.sandbox="allow-scripts";frame.referrerPolicy="no-referrer";
        const source='<h2>Check</h2><form><label>Pick<select><option>Alpha</option><option>Beta</option></select></label>'+
          '<label>Count<input type=number min=1 value=1></label><label>Read<input type=checkbox value="Read"></label>'+
          '<details><summary>More</summary><p>Details</p></details></form>';
        const doc=studyDocument(source,false,true);
        window.reviews=[];
        window.addEventListener("message",e=>{const val=pageRequest(e,frame.contentWindow,doc.token);if(val)reviews.push(val)});
        frame.srcdoc=doc.html; document.body.append(frame);
      },sourceModule);
      const f=p.frameLocator("iframe");
      await f.getByLabel("Pick").selectOption("Beta");
      await f.getByLabel("Count").fill("3");
      await f.getByLabel("Read").check();
      await f.getByText("More").click();
      await f.getByText("Details").waitFor();
      await f.getByText("Review reply").click();
      await p.waitForFunction(()=>window.reviews.length===1);
      assert.equal(await p.evaluate(()=>reviews[0].text),"Beta\n3\nRead");
      assert.deepEqual(requests,[]);
      // The automation blocker itself may touch the disabled API in an opaque frame.
      if(mode==="allow")assert.deepEqual(errors,[]);
      else for(const message of errors)assert.match(message,/serviceWorker.*context is sandboxed/i);
      console.log(mode,"viewer controls pass",requests.length,"requests",errors);
      await p.close();
    }
  }finally{await b.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
