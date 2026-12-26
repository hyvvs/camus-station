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
  import {OriginalHistory} from "./components/skill-history.jsx";
  import {SavedItems} from "./components/saved-skills.jsx";
  import {ArtifactViewer,WorkspaceHistoryContext} from "./components/skill-artifacts.jsx";
  import {artifacts} from "./lib/skill-artifacts.mjs";
  import {draftMessages} from "./lib/personal-skill-file.mjs";
  const draft=${JSON.stringify(draft)},scope=draft.content_workspace_id;
  artifacts(draftMessages(draft,draft.id,scope),null,scope).then(([record])=>{
    const item={kind:record.kind,sourceId:draft.id,scope,artifactId:record.artifactId};
    createRoot(document.getElementById("root")).render(
      window.historyMode==="saved" ? <SavedItems/> :
      window.historyMode ? <WorkspaceHistoryContext.Provider value="original">
        <OriginalHistory scope={scope}/>
      </WorkspaceHistoryContext.Provider> : <ArtifactViewer history item={item}/>);

  });`;
const build=esbuild.buildSync({stdin:{contents:source,resolveDir:root,loader:"jsx"},jsx:"automatic",
  bundle:true,loader:{".css":"local-css"},define:{"process.env.NODE_ENV":'"production"'},outdir:"out",write:false});
const script=build.outputFiles.find(file=>file.path.endsWith(".js")).text;

async function viewer(browser,width,history=false){
  const page=await browser.newPage({serviceWorkers:"block",viewport:{width,height:800}});
  const fixture={page,allow:true,withdrawOnFile:false,files:0,probes:0,copies:[],unexpected:[]};
  page.setDefaultTimeout(7500);
  page.on("pageerror",error=>fixture.unexpected.push(error.message));
  page.on("download",()=>fixture.unexpected.push("download"));
  await page.exposeFunction("recordFixtureCopy",text=>{fixture.copies.push(text);});
  await page.addInitScript(mode=>{window.historyMode=mode;},history);
  await page.addInitScript(()=>Object.defineProperty(navigator,"clipboard",{value:{writeText:window.recordFixtureCopy}}));
  await page.route("**/*",route=>{
    const request=new URL(route.request().url()), target=request.pathname+request.search;
    if(request.origin==="http://fixture.localhost"){
      if(target==="/")return route.fulfill({contentType:"text/html",body:'<!doctype html><meta charset="utf-8"><div id="root"></div>'});
      if(history && target==="/native/tutor/api/sessions?limit=32&dt_workspace="+scope+"&offset=0"){
        const sessions=fixture.removed?[]:[{id,content_workspace_id:scope,title:fixture.title || "Seminar chat",message_count:2}];
        return route.fulfill(fixture.allow?{json:{sessions}}:{status:403});
      }
      if(history && target==="/gateway/skill-library"+query){
        return route.fulfill(fixture.denyScope?{status:403}:{json:{
          scope:{id:scope,historyContext:fixture.changed?"replaced":"original"},engines:{tutor:{status:"ready"}}
        }});
      }
      if(history && target==="/native/tutor/api/notebooks"+query){
        return route.fulfill(fixture.allow?{json:{notebooks:[]}}:{status:403});
      }
      if(target==="/native/tutor/api/sessions/"+id+query){
        const messages=fixture.hidden?[]:[{...draft.messages[0],content:"Review only"}];
        return route.fulfill(fixture.allow?{json:history?{...draft,messages}:draft}:{status:403});
      }
      if(target==="/native/tutor"+url){
        if(route.request().method()==="HEAD"){
          fixture.probes++;
          return route.fulfill({status:fixture.allow && !fixture.unpublished?200:403});
        }
        fixture.files++;
        if(fixture.changeDuringTransfer)fixture.changed=true;
        if(!fixture.allow || fixture.unpublished)return route.fulfill({status:403});
        if(fixture.withdrawOnFile)fixture.allow=false;
        if(fixture.unpublishOnFile)fixture.unpublished=true;
        return route.fulfill({body});
      }
    }
    fixture.unexpected.push(target);
    return route.abort();
  });
  await page.goto("http://fixture.localhost/");
  await page.addScriptTag({content:script});
  if(history){
    await page.getByText("Session and output history").click();
    await page.getByRole("button",{name:/Seminar chat/}).click();
    await page.getByText(/^Answer 1/).click();
    await page.getByRole("button",{name:/Preview Study/}).click();
  }
  await page.getByText("Seminar exercise",{exact:true}).waitFor();
  return fixture;
}

async function savedChannels(browser){
  const page=await browser.newPage({serviceWorkers:"block",viewport:{width:320,height:800}});
  const labels={partner:"Partner",telegram:"Telegram",slack:"Slack",mattermost:"Mattermost",feishu:"Feishu",
    napcat:"NapCat",whatsapp:"WhatsApp",zulip:"Zulip",msteams:"Teams",wecom:"WeCom",qq:"QQ",dingtalk:"DingTalk"};
  const rows=Object.keys(labels).flatMap(channel=>["partner","card"].map(kind=>({channel,kind})))
    .map((row,i)=>({...row,id:String(i).padStart(64,"0"),revision:1,savedAt:"2026-01-02T03:04:05Z"}));
  const cursors=[],unexpected=[];
  const lesson={id:"lesson",name:"Optics",sceneCount:1};
  let stages=null;
  page.setDefaultTimeout(7500);
  page.on("pageerror",error=>unexpected.push(error.message));
  await page.route("**/*",route=>{
    const url=new URL(route.request().url());
    if(url.origin==="http://fixture.localhost"){
      if(url.pathname==="/")return route.fulfill({contentType:"text/html",
        body:'<!doctype html><meta charset="utf-8"><div id="root"></div><script>window.historyMode="saved"</script>'});
      if(url.pathname==="/gateway/auth/mode")return route.fulfill({json:{mode:"local-workspace"}});
      if(url.pathname==="/gateway/auth/csrf")return route.fulfill({json:{csrfToken:"fixture"}});
      if(url.pathname==="/gateway/workspace/open")return route.fulfill({json:{refreshAfter:Date.now()/1000+120}});
      if(url.pathname==="/api/stages")return route.fulfill(stages?{json:{stages}}:{status:503});
      if(url.pathname==="/gateway/skill-library/saved/list"){
        const {before}=route.request().postDataJSON();
        cursors.push(before);
        return route.fulfill({json:before?rows.slice(20):rows.slice(0,20)});
      }
    }
    unexpected.push(url.pathname);
    return route.abort();
  });
  await page.goto("http://fixture.localhost/");
  await page.addScriptTag({content:script});
  await page.getByText("Saved versions and outputs").click();
  const search=page.getByLabel("Search saved history");
  await search.fill("DingTalk");
  await page.getByText("No matches here. Load earlier items to continue.").waitFor();
  await page.getByRole("button",{name:"Load all earlier items"}).click();
  await page.getByText("DingTalk answer",{exact:true}).waitFor();
  assert.equal(await search.inputValue(),"DingTalk");
  assert.deepEqual(cursors,[undefined,rows[19].id]);
  await search.fill("");
  for(const [id,label] of Object.entries(labels)){
    await page.getByText(label+" answer",{exact:true}).waitFor();
    await page.getByText("Review card · "+label+(id==="partner"?"":" answer"),{exact:true}).waitFor();
  }
  await page.getByRole("button",{name:"Link original"}).click();
  await page.getByText("List unavailable.").waitFor();
  stages=[lesson,{...lesson,name:"Other title"},{...lesson,id:"stable",name:"Physics"}];
  await page.getByRole("button",{name:"Check again"}).click();
  await page.getByText("Physics",{exact:true}).waitFor();
  assert.equal(await page.getByRole("button",{name:"Link",exact:true}).count(),1);
  const find=page.getByLabel("Find original");
  await find.fill("Optics");
  await page.getByText("No matching items.").waitFor();
  await page.evaluate(()=>window.dispatchEvent(new Event("offline")));
  await page.getByText("List unavailable.").waitFor();
  stages=[lesson];
  await page.evaluate(()=>window.dispatchEvent(new Event("online")));
  await page.getByText("Optics",{exact:true}).waitFor();
  assert.equal(await find.inputValue(),"Optics");
  assert.deepEqual(cursors,[undefined,rows[19].id]);
  await page.getByText("DingTalk answer",{exact:true}).waitFor();
  assert.deepEqual(unexpected,[]);
  await page.close();
  console.log("Original picker recovered after outage and reconnect, ambiguous identity skipped and search retained");
  console.log("All 24 private answer and card labels passed across two pages with the active search retained");
}

async function main(){
  const browser=await chromium.launch({executablePath:process.env.CAMUS_HEADLESS_BROWSER,
    headless:true,args:["--disable-background-networking"]});
  try{
    await savedChannels(browser);
    const [left,right]=await Promise.all([viewer(browser,320),viewer(browser,1440)]);
    const click=(view,name)=>view.page.getByRole("button",{name,exact:true}).click();
    for(const action of ["Copy source","Download page source"]){
      const view=await viewer(browser,390,true);
      view.changeDuringTransfer=true;
      await click(view,action);
      await view.page.getByRole("alert").waitFor();
      assert.equal(view.files,2);
      assert.equal(await view.page.getByText("Seminar exercise",{exact:true}).count(),0);
      assert.deepEqual(view.copies,[]);
      view.changed=false;
      view.denyScope=true;
      await click(view,"Check again");
      await view.page.getByRole("alert").waitFor();
      assert.equal(await view.page.getByText("Seminar exercise",{exact:true}).count(),0);
      assert.deepEqual(view.unexpected,[]);
      await view.page.close();
    }
    console.log("Registration replacement during transfer and subsequent denial released no copy or download");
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
    const notify=(fixture,event)=>fixture.page.evaluate(name=>window.dispatchEvent(new Event(name)),event);
    const reads=right.files;
    right.unpublished=true;
    await notify(right,"focus");
    await right.page.getByRole("alert").waitFor();
    assert(!await right.page.locator("pre").count());
    assert(right.probes>0);
    assert.equal(right.files,reads);
    assert.deepEqual(right.copies,[body]);
    const removed=await viewer(browser,390);
    removed.unpublishOnFile=true;
    await click(removed,"Copy source");
    await removed.page.getByRole("alert").waitFor();
    assert.equal(removed.files,2);
    assert.deepEqual(removed.copies,[]);
    assert(!await removed.page.locator("pre").count());
    assert.deepEqual(removed.unexpected,[]);
    await removed.page.close();
    console.log("Publication withdrawn during transfer blocked release with the chat still available");
    const [tablet,desktop]=await Promise.all([viewer(browser,390,true),viewer(browser,1440,true)]);
    const preview=fixture=>fixture.page.getByText("Seminar exercise",{exact:true});
    const search=tablet.page.getByLabel("Search originals");
    await search.fill("Seminar");
    await tablet.page.getByRole("button",{name:/Seminar chat/}).click();
    await tablet.page.getByText(/^Answer 1/).click();
    await tablet.page.getByRole("button",{name:/Preview Study/}).click();
    await preview(tablet).waitFor();
    tablet.title="Seminar revised";
    await notify(tablet,"pageshow");
    await tablet.page.getByText("Seminar revised").waitFor();
    assert.equal(await search.inputValue(),"Seminar");
    await preview(tablet).waitFor();
    tablet.hidden=true;
    await notify(tablet,"focus");
    await tablet.page.getByText("No visible answers yet.").waitFor();
    assert(!await preview(tablet).count());
    assert(await preview(desktop).isVisible());
    tablet.allow=false;
    await notify(tablet,"online");
    await tablet.page.getByText(/^Unavailable/).waitFor();
    await tablet.page.getByText("Seminar revised").waitFor({state:"detached"});
    tablet.allow=true;
    await notify(tablet,"online");
    await tablet.page.getByText("Seminar revised").waitFor();
    assert.equal(await search.inputValue(),"Seminar");
    desktop.removed=true;
    await notify(desktop,"camus:skills-refresh");
    await desktop.page.getByText("No matching originals here.").waitFor();
    assert(!await preview(desktop).count());
    // The device that stays open must also see a remote withdrawal, even
    // without focus or visibility events. Advance only this disposable clock.
    const passive=await viewer(browser,390,true);
    await passive.page.clock.install();
    const probe=passive.page.waitForResponse(response=>response.request().method()==="HEAD");
    await notify(passive,"online");
    await probe;
    await passive.page.waitForLoadState("networkidle");
    const before=passive.probes;
    passive.unpublished=true;
    await passive.page.clock.fastForward(16000);
    await passive.page.getByRole("alert").waitFor();
    assert(passive.probes>before);
    assert(!await preview(passive).count());
    assert.equal(passive.files,1);
    // A disconnected history is removed. Returning online must read the
    // current list, rather than bringing the old selection back from cache.
    await notify(passive,"offline");
    await passive.page.getByRole("button",{name:/^Seminar chat/}).waitFor({state:"detached"});
    passive.title="Current seminar";
    await notify(passive,"focus");
    await passive.page.clock.fastForward(65000);
    await passive.page.waitForLoadState("networkidle");
    assert.equal(await passive.page.getByRole("button",{name:/^Current seminar/}).count(),0);
    await notify(passive,"online");
    await passive.page.getByRole("button",{name:/^Current seminar/}).waitFor();
    assert(!await preview(passive).count());
    const background=await viewer(browser,390,true);
    const visibility=hidden=>background.page.evaluate(value=>{
      Object.defineProperty(document,"hidden",{value,configurable:true});
      document.dispatchEvent(new Event("visibilitychange"));
    },hidden);
    await visibility(true);
    await preview(background).waitFor({state:"detached"});
    background.allow=false;
    await visibility(false);
    await background.page.getByText(/^Unavailable/).waitFor();
    assert(!await background.page.getByText("Seminar chat").count());
    assert(!await preview(background).count());
    background.allow=true;
    await notify(background,"online");
    await background.page.getByRole("button",{name:/^Seminar chat/}).waitFor();
    assert(!await preview(background).count());
    for(const actor of [left,right,tablet,desktop,passive,background])assert.deepEqual(actor.unexpected,[]);
    console.log("Visible idle withdrawal and offline recovery without a stale preview passed");
    console.log("Workspace rename, unpublished preview, hidden reply, denial, recovery and independent histories passed");
    console.log("Independent previews, revoked in-flight copy, restore and denied download passed");
  }finally{await browser.close();}
}
main().catch(error=>{console.error(error);process.exitCode=1;});
