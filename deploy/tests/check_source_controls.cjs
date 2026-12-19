// Local component acceptance. Never connects to an app, a profile or a provider.
const assert=require("node:assert/strict"),path=require("node:path"),fs=require("node:fs");
const root=path.resolve(__dirname,"../.."),shell=path.join(root,"apps/shell");
const {chromium}=require(require.resolve("playwright",{paths:[path.join(root,"upstream/deeptutor/web")]}));
const {buildSync}=require(require.resolve("esbuild",{paths:[shell]}));

async function check(){
  const output=fs.mkdtempSync(path.join(root,".phase0-artifacts","study-controls-"));
  const app=buildSync({bundle:true,write:false,jsx:"automatic",platform:"browser",define:{"process.env.NODE_ENV":'"production"'},
    stdin:{resolveDir:shell,loader:'jsx',contents:`
    import {createRoot} from "react-dom/client";
    import PassageTurn from "./components/passage-turn.jsx";
    import {ComparePassages} from "./components/document-study.jsx";
    const view=createRoot(document.querySelector("main"));
    const mark={page:4,start:0,quote:"Light travels through a lens.",citationId:"a".repeat(64)};
    const items=[{name:"Optics",pointer:"one"},{name:"Refraction",pointer:"two"}];
    const proofs=items.map((_,i)=>({sourceId:"src"+i,versionId:"v"+i,sha256:"a".repeat(64),
      citation:i?{...mark,quote:"A lens bends a ray of light."}:mark}));
    window.operations=[];
    const run={
      async turn(action,options){
        window.operations.push([action,options]);
        return action.endsWith("-review")?{provider:"Fixture",model:"Reading",scope:"once"}:
          action==="course"?{lessonId:"stage-guided"}:{bound:true};
      },
      async comparison(action,partner,doc){
        window.operations.push([action,doc]);
        return action==="review"?{provider:"Fixture",model:"Reading",scope:"once"}:{
          relation:"qualifies",claims:proofs.map(p=>({...p,...p.citation,excerpt:p.citation.quote,focus:"lens"}))};
      }
    };
    const source={run,range:{first:1,last:9},sha256:"a".repeat(64)};
    window.render=kind=>{
      const recipient={reference:{engine:kind==="chat"?"tutor":"classroom"}};
      view.render(kind==="pair"?<ComparePassages recipient={recipient} scopes={[source,source]} items={items} proofs={proofs}
        query="What changes when light passes through a lens?"/>:
        <PassageTurn key={kind} recipient={recipient} mark={mark} source={source}/>);
    };
  `}}).outputFiles[0].text;
  const browser=await chromium.launch({executablePath:process.env.CAMUS_HEADLESS_BROWSER,headless:true,
    args:["--disable-background-networking","--no-proxy-server"]});
  try {
    for(const width of [390,1440]){
      const page=await browser.newPage({viewport:{width,height:width===390?844:900}});
      const errors=[];
      page.setDefaultTimeout(4000);
      page.on("pageerror",error=>errors.push(error.message));
      await page.route("**/*",route=>route.abort());
      await page.setContent('<style>body{background:#172331;color:#eff4ff;font:15px system-ui}main{max-width:640px;margin:auto}</style><main class="pdf-work"></main>');
      await page.addStyleTag({path:path.join(shell,"app/globals.css")});
      await page.addScriptTag({content:app});
      const show=k=>page.evaluate(k=>window.render(k),k);
      const click=name=>page.getByRole("button",{name,exact:true}).click();
      const capture=async name=>{
        assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
        await page.locator("main").screenshot({path:path.join(output,name+"-"+width+".png")});
      };
      await show("course");
      await page.getByLabel("Save a new Classroom lesson").check();
      await page.getByLabel("Include guided discussion").check();
      await page.getByLabel("Topic to practise").fill("Light and lenses");
      await capture("course");
      await click("Review request");await click("Create guided course");
      assert.equal(await page.getByRole("link").getAttribute("href"),"/classroom/stage-guided");
      await show("chat");
      await page.getByLabel("Use in the chat composer").check();
      assert.equal(await page.getByLabel("Remember this passage after restart").isChecked(),false);
      await page.getByLabel("Remember this passage after restart").check();
      await click("Review request");await capture("remember");await click("Use passage");
      await page.getByText("Passage connected.",{exact:false}).waitFor();
      await show("pair");
      await click("Review comparison");await click("Compare passages");
      await page.getByText("One passage may qualify the other").waitFor();
      await capture("pair");
      const calls=await page.evaluate(()=>window.operations);
      assert.deepEqual(calls.map(c=>c[0]),["course-review","course","pin-review","pin","review","compare"]);
      assert.equal(calls[3][1].remember,true);
      assert.equal(calls[5][1].items.length,2);
      assert.deepEqual(errors,[]);
      await page.close();
    }
    console.log("Verified private component captures:",output);
  } finally {await browser.close();}
}
check().catch(error=>{console.error(error);process.exitCode=1;});
