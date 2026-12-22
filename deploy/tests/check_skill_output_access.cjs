// Two disposable contexts, synthetic native responses and in-memory clipboards.
// No network service, real user, system clipboard or file content required.
const assert=require("node:assert/strict");
const path=require("node:path");
const crypto=require("node:crypto");
const root=path.resolve("apps/shell");
const {chromium}=require(require.resolve("playwright",{paths:["./upstream/deeptutor/web"]}));
const esbuild=require(require.resolve("esbuild",{paths:[root]}));
const scope="ws_"+"3".repeat(32), id="seminar", query="?dt_workspace="+scope;
const body="<h1>Seminar exercise</h1>";
const workspace_id="ws_"+"1".repeat(32),workspace_item_id="wsi_"+"2".repeat(32);
const url="/files/workspace-items/"+workspace_id+"/"+workspace_item_id+query;
const published={generated:true,origin:"workspace",filename:"Study.html",workspace_id,workspace_item_id,
  data_workspace_id:scope,url,sha256:crypto.createHash("sha256").update(body).digest("hex")};
const draft={id,content_workspace_id:scope,messages:[{role:"assistant",content:"",attachments:[published]}]};
const source=`
  import {createRoot} from "react-dom/client";
  import {ArtifactViewer} from "./components/skill-artifacts.jsx";
  import {artifacts} from "./lib/skill-artifacts.mjs";
  import {draftMessages} from "./lib/personal-skill-file.mjs";
  const draft=${JSON.stringify(draft)},scope=draft.content_workspace_id;
  artifacts(draftMessages(draft,draft.id,scope),null,scope).then(([record])=>{
    const item={kind:record.kind,sourceId:draft.id,scope,artifactId:record.artifactId};
    createRoot(document.getElementById("root")).render(<ArtifactViewer history item={item}/>);
  });`;
const build=esbuild.buildSync({stdin:{contents:source,resolveDir:root,loader:"jsx"},jsx:"automatic",
  bundle:true,loader:{".css":"local-css"},define:{"process.env.NODE_ENV":'"production"'},outdir:"out",write:false});
const script=build.outputFiles.find(file=>file.path.endsWith(".js")).text;

async function viewer(browser,width){
  const page=await browser.newPage({serviceWorkers:"block",viewport:{width,height:800}});
  const fixture={page,allow:true,withdrawOnFile:false,files:0,copies:[],unexpected:[]};
  page.setDefaultTimeout(7500);
  page.on("pageerror",error=>fixture.unexpected.push(error.message));
  page.on("download",()=>fixture.unexpected.push("download"));
  await page.exposeFunction("recordFixtureCopy",text=>{fixture.copies.push(text);});
  await page.addInitScript(()=>Object.defineProperty(navigator,"clipboard",{value:{writeText:window.recordFixtureCopy}}));
  await page.route("**/*",route=>{
    const request=new URL(route.request().url()), target=request.pathname+request.search;
    if(request.origin==="http://fixture.localhost"){
      if(target==="/")return route.fulfill({contentType:"text/html",body:'<!doctype html><meta charset="utf-8"><div id="root"></div>'});
      if(target==="/native/tutor/api/sessions/"+id+query){
        return route.fulfill(fixture.allow?{json:draft}:{status:403});
      }
      if(target==="/native/tutor"+url){
        fixture.files++;
        if(!fixture.allow)return route.fulfill({status:403});
        if(fixture.withdrawOnFile)fixture.allow=false;
        return route.fulfill({body});
      }
    }
    fixture.unexpected.push(target);
    return route.abort();
  });
  await page.goto("http://fixture.localhost/");
  await page.addScriptTag({content:script});
  await page.getByText("Seminar exercise",{exact:true}).waitFor();
  return fixture;
}

async function main(){
  const browser=await chromium.launch({executablePath:process.env.CAMUS_HEADLESS_BROWSER,
    headless:true,args:["--disable-background-networking"]});
  try{
    const [left,right]=await Promise.all([viewer(browser,320),viewer(browser,1440)]);
    const click=(view,name)=>view.page.getByRole("button",{name,exact:true}).click();
    left.withdrawOnFile=true;
    await Promise.all([left,right].map(actor=>click(actor,"Copy source")));
    await left.page.getByRole("alert").waitFor();
    await right.page.getByText("Source copied.").waitFor();
    assert.equal(left.files,2);
    assert.deepEqual(left.copies,[]);
    assert.deepEqual(right.copies,[body]);
    assert(!await left.page.locator("pre").count());
    assert(await right.page.locator("pre").count());
    left.allow=true;
    left.withdrawOnFile=false;
    await click(left,"Check again");
    await left.page.getByText("Seminar exercise",{exact:true}).waitFor();
    left.allow=false;
    await click(left,"Download page source");
    await left.page.getByRole("alert").waitFor();
    assert.equal(left.files,3,"denied transcript must stop before another file read");
    assert.deepEqual(left.copies,[]);
    for(const actor of [left,right])assert.deepEqual(actor.unexpected,[]);
    console.log("Independent previews, revoked in-flight copy, restore and denied download passed");
  }finally{await browser.close();}
}
main().catch(error=>{console.error(error);process.exitCode=1;});
