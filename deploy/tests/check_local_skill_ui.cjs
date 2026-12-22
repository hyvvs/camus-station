// Invoked by check_local_skill_ui.py. No server, personal profile or external URLs.
const assert=require("node:assert/strict");
const path=require("node:path");
const root=path.resolve("apps/shell");
const {chromium}=require(require.resolve("playwright",{paths:["./upstream/deeptutor/web"]}));
const esbuild=require(require.resolve("esbuild",{paths:[root]}));
const lines=require("node:readline").createInterface({input:process.stdin});
const pending=new Map(), actions=[];
let select, sequence=0;
const selected=new Promise(resolve=>{select=resolve;});
lines.on("line",line=>{
  const data=JSON.parse(line);
  if(!data.id)return select(data);
  pending.get(data.id)(data);
  pending.delete(data.id);
});

async function respond(route){
  const request=route.request(), url=new URL(request.url());
  if(url.origin!=="http://trial.localhost")return route.abort();
  const target=url.pathname;
  if(target==="/")return route.fulfill({contentType:"text/html",body:'<!doctype html><meta charset="utf-8"><div id="root"></div>'});
  if(target==="/gateway/auth/mode")return route.fulfill({json:{mode:"local-workspace"}});
  if(target==="/gateway/auth/csrf")return route.fulfill({json:{csrfToken:"fixture"}});
  if(request.method()!=="POST"||request.headers()["x-csrf-token"]!=="fixture")return route.abort();
  if(target==="/gateway/workspace/open")return route.fulfill({json:{refreshAfter:Date.now()/1000+120}});
  const id=++sequence, reply=new Promise(resolve=>pending.set(id,resolve));
  actions.push(target.split("/").at(-1));
  console.log(JSON.stringify({id,path:target,body:request.postDataJSON()}));
  const result=await reply;
  await route.fulfill({status:result.status,json:result.body});
}

async function main(){
  const source='import {createRoot} from "react-dom/client"; import PackageImport from "./components/skill-import.jsx";'+
    'createRoot(document.getElementById("root")).render(<PackageImport installed={'+JSON.stringify(await selected)+'} onDone={()=>{}}/>);';
  const build=esbuild.buildSync({stdin:{contents:source,resolveDir:root,loader:"jsx"},jsx:"automatic",
    bundle:true,loader:{".css":"local-css"},define:{"process.env.NODE_ENV":'"production"'},outdir:"out",write:false});
  const browser=await chromium.launch({headless:true,executablePath:process.env.CAMUS_HEADLESS_BROWSER,
    args:["--disable-background-networking"]});
  try{
    const page=await browser.newPage({serviceWorkers:"block"});
    page.setDefaultTimeout(15000);
    page.on("pageerror",error=>console.error(error.message));
    await page.route("**/*",respond);
    await page.goto("http://trial.localhost/");
    await page.addStyleTag({content:"*{box-sizing:border-box} body{font:15px/1.5 system-ui;color:#eee;background:#182027;--quiet:#283442;--rim:#526273;max-width:740px;margin:12px auto;padding:10px;color-scheme:dark}"+
      build.outputFiles.find(file=>file.path.endsWith(".css")).text});
    await page.addScriptTag({content:build.outputFiles.find(file=>file.path.endsWith(".js")).text});
    await page.getByText("Package contents and origin",{exact:true}).click();
    await page.getByRole("button",{name:"Review installed files"}).click();
    const panel=page.getByRole("region",{name:"Local skill trial"});
    const press=name=>panel.getByRole("button",{name,exact:true}).click();
    await panel.getByLabel("Text for this run").fill("Study");
    await press("Choose a saved result");
    await panel.getByLabel("Saved text").selectOption({index:1});
    async function check(width,stage){
      await page.setViewportSize({width,height:820});
      assert(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1&&el.getBoundingClientRect().right<=innerWidth+1));
      await panel.screenshot({path:".phase0-artifacts/trial98-"+stage+"-"+width+".png"});
    }
    await check(320,"edit");
    await press("Review input");
    await panel.getByText("Private answer",{exact:true}).waitFor();
    await press("Edit input");
    await press("Review input");
    await panel.getByText("Private answer",{exact:true}).waitFor();
    assert(!actions.includes("run"));
    assert(actions.includes("cancel"));
    for(const width of [320,390,1440])await check(width,"review");
    await press("Run once");
    await panel.getByText("<b>Study / Private answer</b>",{exact:true}).waitFor();
    assert.equal(await panel.locator("b").count(),0);
    assert(!actions.includes("save"));
    await press("Save private reply");
    await panel.getByText("Saved in Skills.",{exact:true}).waitFor();
    await check(390,"saved");
    await press("New trial");
    assert.equal(await panel.getByLabel("Text for this run").inputValue(),"");
    for(const action of ["run","save"])assert.equal(actions.filter(a=>a===action).length,1);
  }finally{await browser.close();}
}
main().catch(error=>{console.error(error);process.exitCode=1;}).finally(()=>{lines.close();process.stdin.unref();});
