// Private restored project only. This check creates and clears its own synthetic teaching choices.
const assert = require("node:assert/strict");
const path = require("node:path");

async function teaching(page, action, data={}) {
  const result = await page.evaluate(async ({action,data})=>{
    const {csrfToken}=await (await fetch("/gateway/auth/csrf")).json();
    const response=await fetch("/gateway/study-context/teaching/"+action,{
      method:"POST",headers:{"X-CSRF-Token":csrfToken,"Content-Type":"application/json"},
      body:JSON.stringify(data)});
    return {status:response.status, result:await response.json()};
  },{action,data});
  assert.equal(result.status,200,action);
  return result.result;
}

const fs = require("node:fs");
const pathNames=out=>path.join(out,"review-paths.private.json");

exports.beforeRestart = async (page,out) => {
  const initial = await teaching(page,"inspect");
  assert.equal(initial.revision,0);
  assert.equal(initial.accessRevision,0);
  const scope = {subject:"",name:"",accessRevision:0};
  await teaching(page,"save",{...scope,revision:0,values:{pace:"step",support:"hint"}});
  await teaching(page,"save",{...scope,revision:1,values:{pace:"step",goal:"remember",interest:"music"}});
  await teaching(page,"enable",{enabled:true,accessRevision:0});
  const report={recipient:{reference:{engine:"tutor",kind:"workspace",id:""},workspace:null},fingerprint:"a".repeat(64)};
  const {revision,accessRevision,proof,subject}=await teaching(page,"review",report);
  await teaching(page,"decline",{...report,revision,accessRevision,proof,subject});
  const enable=async recommendations=>{
    const {reviewRevision,accessRevision}=await teaching(page,"inspect");
    await teaching(page,"recommendations",{recommendations,accessRevision,reviewRevision});
  };
  await enable(true);
  const win=await teaching(page,"window",{recipient:report.recipient});
  await teaching(page,"dismiss",{...report,window:win.window});
  await enable(false);
  // Named, synthetic topics in this disposable installation avoid AI naming.
  const paths=await page.evaluate(async()=>{
    const ids=[];
    for(const name of ["Geometry","Ethics"]) {
      const result=await fetch("/native/tutor/api/mastery-paths/topics?dt_workspace=",{
        method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({name,goal:"Practice "+name,
          ...(name==="Geometry" ? {
            sources:[{kind:"book",label:"First book",source_id:"bk_"+"4".repeat(32),client_ref:"first",
                      metadata:{content_workspace_id:""}}],
            modules:[{name:"Foundations",knowledge_points:[
              {name:"From the first book",topic_source_refs:["first"]},{name:"A different topic"}]}]
          } : {})})});
      if(!result.ok)throw Error("Create test path "+result.status);
      ids.push((await result.json()).path_id);
    }
    return ids;
  });
  assert(paths[0] && paths[1] && paths[0]!==paths[1]);
  const first={pathId:paths[0],recipient:report.recipient};
  assert((await teaching(page,"state",first)).pathVersion);
  const paused=await teaching(page,"pause",{...first,paused:true,accessRevision:1});
  assert(paused.paused);
  fs.writeFileSync(pathNames(out),JSON.stringify(paths));
  await teaching(page,"enable",{enabled:false,accessRevision:paused.accessRevision});
  console.log("Prepared explicit learner correction and decline before gateway restart");
};

exports.check = async (page, out, closeStudy, chat, retryQuiz) => {
  const editor = await page.context().newPage();
  const origin = new URL(page.url()).origin;
  await editor.route("**/*",route=>new URL(route.request().url()).origin===origin ? route.continue() : route.abort());
  editor.setDefaultTimeout(12500);
  const control = (root, name) => root.getByRole("button",{name,exact:true});
  const profile = editor.locator("details").filter({has:editor.locator("summary",{hasText:"Learner profile"})});
  const section = page.locator("dialog .document-study:visible");
  const turn = async (owner, action, fn) => {
    const [response] = await Promise.all([
      owner.waitForResponse(r=>new URL(r.url()).pathname==="/gateway/study-context/teaching/"+action,{timeout:action==="compare"?38000:12500}),
      fn()
    ]);
    assert.equal(response.status(),200,action);
    return response.json();
  };
  const button = name=>control(profile,name);
  const field = name=>profile.getByRole("combobox",{name:new RegExp("^"+name)});
  const toggle = profile.getByRole("switch",{name:"Personalize guided study"});
  const errors = [];
  editor.on("pageerror",error=>errors.push(error.name));
  const open = async () => {
    await editor.goto(origin+"/settings/progress",{waitUntil:"domcontentloaded"});
    await editor.getByRole("heading",{name:"Learning progress",exact:true}).first().waitFor();
    return turn(editor,"inspect",()=>profile.locator("summary").first().click());
  };
  const start = async () => {
    await control(page,"Study a passage").click();
    return turn(page,"state",()=>section.locator("summary",{hasText:"Personalization"}).click());
  };
  const save = ()=>turn(editor,"save",()=>button("Save guidance").click());
  const switchAll = ()=>turn(editor,"enable",()=>toggle.click());
  const capture = async (width) => {
    await editor.setViewportSize({width,height:960});
    await profile.scrollIntoViewIfNeeded();
    assert(await profile.evaluate(el=>el.scrollWidth <= el.clientWidth+1 && el.getBoundingClientRect().right<=innerWidth+1));
    await editor.screenshot({path:path.join(out,"teaching-"+width+".png")});
  };
  try {
    await editor.setViewportSize({width:1366,height:960});
    const initial = await open();
    assert.equal(initial.enabled,false);
    assert.deepEqual(initial.subjects,{});
    assert.deepEqual(initial.general,{pace:"step",goal:"remember",interest:"music"});
    assert.equal(await field("Learning goal").inputValue(),"remember");
    assert.equal(await field("Examples about").inputValue(),"music");
    await field("Learning goal").selectOption("");
    await field("Examples about").selectOption("");
    assert.equal(initial.revision,3);
    assert.equal(initial.history[0].action,"decline");
    assert.deepEqual(initial.history[1].changes.support,["hint",null]);
    await field("Start with").selectOption("example");
    await field("Pace").selectOption("concise");
    assert.equal((await save()).enabled,false);
    assert((await switchAll()).enabled);
    const report={recipient:{reference:{engine:"tutor",kind:"workspace",id:""},workspace:null},fingerprint:"a".repeat(64)};
    assert((await teaching(page,"review",report)).handled);
    const setting=profile.getByRole("switch",{name:"Study recommendations"});
    assert.equal(await setting.getAttribute("aria-checked"),"false");
    await turn(editor,"recommendations",()=>setting.click());
    const win=await teaching(page,"window",{recipient:report.recipient});
    assert.equal((await teaching(page,"recommend",{...report,window:win.window})).available,false);
    await turn(editor,"recommendations",()=>setting.click());
    console.log("Explicit review dismissal survived a gateway restart");
    await button("Add subject").click();
    await profile.getByLabel("Subject name").fill("Geometry");
    await field("Start with").selectOption("principle");
    const {focus} = await save();
    assert(focus);
    await profile.getByText("Guidance saved.",{exact:true}).waitFor();
    const [geometry,ethics]=JSON.parse(fs.readFileSync(pathNames(out),"utf8"))
      .map(pathId=>({pathId,recipient:report.recipient}));
    const stopped=await teaching(page,"state",geometry);
    assert(stopped.paused && !stopped.values);
    assert.equal((await teaching(page,"state",ethics)).paused,false);
    await teaching(page,"pause",{...geometry,paused:false,accessRevision:stopped.accessRevision});
    const {revision,accessRevision,pathVersion}=await teaching(page,"state",geometry);
    const bound=await teaching(page,"select",{...geometry,revision,accessRevision,pathVersion,subject:focus});
    assert.equal(bound.values.approach,"principle");
    assert.equal((await teaching(page,"state",ethics)).values.approach,"example");
    await open();
    await field("Guidance for").selectOption(focus);
    console.log("Independent native paths retained separate subjects and pause through restart");
    for(const width of [1366,390,320])await capture(width);
    await editor.setViewportSize({width:1366,height:960});
    assert.equal((await start()).subject,"");
    const choose = section.getByRole("combobox",{name:/Subject for this lesson/});
    const selected = await turn(page,"select",()=>choose.selectOption(focus));
    assert.deepEqual(selected.values,{approach:"principle",pace:"concise"});
    await section.getByText("A principle · A concise overview",{exact:true}).waitFor();
    await page.screenshot({path:path.join(out,"teaching-lesson.png")});
    // A real, second destination must not inherit the active lesson subject.
    const chatPage = await page.context().newPage();
    try {
      chatPage.setDefaultTimeout(15500);
      await chatPage.route("**/*",route=>new URL(route.request().url()).origin===origin ? route.continue() : route.abort());
      await chatPage.goto(origin+"/chat/"+encodeURIComponent(chat)+"?dt_workspace=",{waitUntil:"domcontentloaded"});
      await control(chatPage,"Study a passage").click();
      const chatPanel = chatPage.locator("dialog .document-study:visible");
      const chatState = await turn(chatPage,"state",()=>chatPanel.locator("summary",{hasText:"Personalization"}).click());
      assert.equal(chatState.subject,"");
      assert.deepEqual(chatState.values,{approach:"example",pace:"concise"});
      await chatPanel.getByText("An example · A concise overview",{exact:true}).waitFor();
      // No shared browser storage, focus event or manual refresh. A general
      // correction must reach both destinations and respect their overrides.
      const independent=await page.context().browser().newContext({serviceWorkers:"block",locale:"en-US"});
      try {
        await independent.route("**/*",route=>new URL(route.request().url()).origin===origin ? route.continue() : route.abort());
        const peer=await independent.newPage();
        await peer.goto(origin+"/settings/progress",{waitUntil:"domcontentloaded"});
        await peer.getByRole("heading",{name:"Learning progress",exact:true}).first().waitFor();
        const previous=await teaching(peer,"inspect",{watchChanges:true});
        assert.notEqual(previous.viewId,(await teaching(page,"inspect")).viewId);
        const corrected=await teaching(peer,"save",{
          viewId:previous.viewId,revision:previous.revision,accessRevision:previous.accessRevision,
          subject:"",name:"",values:{...previous.general,goal:"remember",interest:"music"}});
        const inherited=async suffix=>{
          await Promise.all([[chatPanel,"An example"],[section,"A principle"]].map(([panel,approach])=>
            panel.getByText(approach+" · A concise overview"+suffix,{exact:true}).waitFor({timeout:28500})));
        };
        await inherited(" · Remember key ideas · Music");
        assert.deepEqual((await teaching(page,"state",geometry)).values,
          {...corrected.general,approach:"principle"});
        assert.deepEqual((await teaching(page,"state",ethics)).values,corrected.general);
        const undo=await teaching(peer,"undo",{viewId:previous.viewId,accessRevision:corrected.accessRevision,
          revision:corrected.revision});
        assert.deepEqual(undo.general,previous.general);
        await inherited("");
        assert.deepEqual((await teaching(page,"state",geometry)).values,bound.values);
        console.log("Independent correction and undo reached active Chat, Classroom and two Mastery paths");
      } finally {await independent.close();}
      await turn(chatPage,"pause",()=>control(chatPanel,"Pause for this chat").click());
      await control(chatPanel,"Resume for this chat").waitFor();
      await chatPage.screenshot({path:path.join(out,"teaching-chat.png")});
      await turn(chatPage,"pause",()=>control(chatPanel,"Resume for this chat").click());
      await control(chatPanel,"Pause for this chat").waitFor();
      await section.getByText("A principle · A concise overview",{exact:true}).waitFor();
      console.log("Concurrent Chat and Classroom destinations retained independent guidance");
    } finally { await chatPage.close(); }
    await turn(page,"pause",()=>control(section,"Pause for this lesson").click());
    await control(section,"Resume for this lesson").waitFor();
    await closeStudy();
    assert.equal((await open()).subjects[focus].name,"Geometry");
    assert.equal((await switchAll()).enabled,false);
    assert.equal((await switchAll()).enabled,true);
    assert.equal((await start()).paused,true);
    await turn(page,"pause",()=>control(section,"Resume for this lesson").click());
    await section.getByText("A principle · A concise overview",{exact:true}).waitFor();
    await field("Guidance for").selectOption(focus);
    await profile.getByLabel("Subject name").fill("Euclidean geometry");
    await field("Start with").selectOption("");
    await field("Help").selectOption("hint");
    await save();
    await section.getByText("An example · A concise overview · A hint first",{exact:true}).waitFor();
    await profile.locator("summary",{hasText:"Move a preference"}).click();
    const moved = await turn(editor,"move",()=>button("Move").click());
    assert.equal(moved.general.support,"hint");
    assert.deepEqual(moved.subjects[focus].values,{});
    await field("Guidance for").selectOption(focus);
    await button("Remove subject").click();
    await turn(editor,"forget",()=>button("Confirm removal").click());
    await section.locator('select:has(option:checked[value=""])').first().waitFor();
    await closeStudy();
    const area=page.locator("[data-camus-learning-review]:visible");
    await control(area,"Review attempts").click();
    const proposal=()=>turn(page,"review",()=>control(area,"Review teaching suggestion").click());
    const before = await proposal();
    assert.equal(before.subject,"");
    // The restored grade predates the lesson pause and the global opt-out.
    // Review remains available, but this grade cannot preselect a preference.
    await area.getByText(/Take a fresh check before relying on these results/).waitFor();
    assert.equal(await area.getByRole("combobox",{name:/^Start with/}).inputValue(),"");
    assert(await control(area,"Save preference").isDisabled());
    assert.equal(await area.getByText(/Some answers were correct/).count(),0);
    await area.getByText(/One quiz · 4 of 5 correct/).waitFor();
    await area.getByRole("combobox",{name:/^Start with/}).selectOption("principle");
    await control(area,"Not now").click();
    assert.equal((await proposal()).revision,before.revision);
    await area.getByRole("combobox",{name:"Preference to change"}).selectOption("challenge");
    assert(await control(area,"Save preference").isDisabled());
    const corrected=before.values.challenge==="transfer"?"foundation":"transfer";
    await area.getByRole("combobox",{name:/^Emphasis/}).selectOption(corrected);
    await page.screenshot({path:path.join(out,"review-suggestion.png")});
    await turn(page,"apply",()=>control(area,"Save preference").click());
    await area.getByText("Saved in your learner profile.",{exact:true}).waitFor();
    await profile.locator("summary",{hasText:"Correction history"}).click();
    await profile.getByText("Suggestion saved · General",{exact:true}).waitFor();
    await button("Undo last edit").scrollIntoViewIfNeeded();
    await editor.screenshot({path:path.join(out,"correction-history.png")});
    const undone=await turn(editor,"undo",()=>button("Undo last edit").click());
    assert.equal(undone.general.approach,"example");
    assert.deepEqual(undone.general,before.values);
    assert.deepEqual(undone.history[0].changes.challenge,[corrected,before.values.challenge??null]);
    assert((await proposal()).handled);
    await area.getByText("Question 2",{exact:true}).waitFor();
    await control(area,"Review attempts").click();
    console.log("Restored private decline, quiz suggestion, ignore, edit, apply, undo and replay passed");
    const rec = profile.getByRole("switch",{name:"Study recommendations"});
    await turn(editor,"recommendations",()=>rec.click());
    for (let attempt=1; attempt<=2; attempt++) {
      await retryQuiz();
      await control(area,"Review attempts").click();
      await turn(page,"window",()=>control(area,"Compare attempts").click());
      if (attempt===1) await area.getByText(/Complete two new graded sessions/).waitFor();
    }
    await area.getByText(/Across 2 attempts/).waitFor();
    await control(area,"Start practice").click();
    const temporary=area.getByRole("combobox",{name:/^Help for this exercise/});
    await temporary.selectOption("worked");
    await area.getByText(/Follow a worked example/).waitFor();
    await temporary.selectOption("try");
    await area.getByText(/Try one step on your own/).waitFor();
    assert.deepEqual((await teaching(page,"inspect")).general,undone.general);
    await control(area,"Review attempts").click();
    await control(area,"Review attempts").click();
    await turn(page,"compare",()=>control(area,"Compare with a path").click());
    const comparison=area.getByRole("combobox",{name:"Learning path",exact:true});
    await comparison.waitFor();
    assert((await comparison.locator("option").allTextContents()).includes("Geometry"));
    const preview=await turn(page,"compare",()=>comparison.selectOption({label:"Geometry"}));
    assert.deepEqual(preview.goals.map(x=>x.name),["From the first book"]);
    const matchResult=await turn(page,"compare",()=>area.getByRole("combobox",{name:"Objective",exact:true})
      .selectOption({label:"From the first book"}));
    assert(matchResult.additional && matchResult.books.length===1 && !matchResult.after);
    await area.getByText(/First complete an independent check/).waitFor();
    await page.screenshot({path:path.join(out,"restored-transfer.png")});
    console.log("Restored book path and cited two-book quiz matched, missing independent baseline respected");
    await control(area,"Back to review").click();
    await turn(page,"window",()=>control(area,"Compare attempts").click());
    await area.getByText(/This item needed another look/).waitFor();
    await control(area,"Start practice").click();
    await area.getByRole("textbox").fill("Private practice");
    await page.screenshot({path:path.join(out,"quiz-retries.png")});
    // Another device cannot rely on this browser's session or channel.
    // Wait for the real visibility-aware poll, without a reload or focus event.
    const device = await page.context().browser().newContext({serviceWorkers:"block"});
    try {
      await device.route("**/*",route=>new URL(route.request().url()).origin===origin ? route.continue() : route.abort());
      const peer = await device.newPage();
      await peer.goto(origin+"/settings/progress",{waitUntil:"domcontentloaded"});
      await peer.getByRole("heading",{name:"Learning progress",exact:true}).first().waitFor();
      const before = await teaching(page,"inspect",{watchChanges:true});
      const independent = await teaching(peer,"inspect",{watchChanges:true});
      assert.notEqual(before.viewId,independent.viewId);
      assert.notEqual(before.changeId,independent.changeId);
      assert.deepEqual(before.general,independent.general);
      assert(independent.recommendations);
      await teaching(peer,"recommendations",{recommendations:false,
        accessRevision:independent.accessRevision,reviewRevision:independent.reviewRevision});
      await area.getByRole("textbox").waitFor({state:"detached",timeout:28000});
      await profile.getByRole("switch",{name:"Study recommendations",checked:false}).waitFor({timeout:28000});
      const after = await teaching(page,"inspect",{watchChanges:true});
      assert.notEqual(after.changeId,before.changeId);
      assert.deepEqual(after.history,before.history);
      assert.deepEqual(after.general,before.general);
      console.log("Independent device opt-out closed Classroom practice and refreshed the profile without changing guidance");
    } finally { await device.close(); }
    await control(area,"Compare attempts").click();
    await area.getByText(/Enable guided study/).waitFor();
    await control(area,"Review attempts").click();
    console.log("Restored classroom two completed retries, prior result exclusion and practice opt-out passed");
    await switchAll();
    await button("Clear teaching choices").click();
    await turn(editor,"clear",()=>button("Confirm clear").click());
    const final = await open();
    assert.equal(final.enabled,false);
    assert.deepEqual(final.general,{});
    assert.deepEqual(final.subjects,{});
    assert.deepEqual(final.history,[]);
    assert.deepEqual(errors,[]);
    console.log("Restored learner settings, guidance, corrections and independent pauses passed");
  } catch(error) {
    await editor.screenshot({path:path.join(out,"teaching-editor-failure.png")}).catch(()=>{});
    await page.screenshot({path:path.join(out,"teaching-panel-failure.png")}).catch(()=>{});
    throw error;
  } finally { await editor.close(); }
};
