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

exports.beforeRestart = async page => {
  const initial = await teaching(page,"inspect");
  assert.equal(initial.revision,0);
  assert.equal(initial.accessRevision,0);
  const scope = {subject:"",name:"",accessRevision:0};
  await teaching(page,"save",{...scope,revision:0,values:{pace:"step",support:"hint"}});
  await teaching(page,"save",{...scope,revision:1,values:{pace:"step"}});
  console.log("Prepared explicit learner correction before gateway restart");
};

exports.check = async (page, out, closeStudy, chat) => {
  const editor = await page.context().newPage();
  const origin = new URL(page.url()).origin;
  await editor.route("**/*",route=>new URL(route.request().url()).origin===origin ? route.continue() : route.abort());
  editor.setDefaultTimeout(12500);
  const control = (root, name) => root.getByRole("button",{name,exact:true});
  const profile = editor.locator("details").filter({has:editor.locator("summary",{hasText:"Learner profile"})});
  const section = page.locator("dialog .document-study:visible");
  const turn = async (owner, action, fn) => {
    const [response] = await Promise.all([
      owner.waitForResponse(r=>new URL(r.url()).pathname==="/gateway/study-context/teaching/"+action,{timeout:12500}),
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
    assert.deepEqual(initial.general,{pace:"step"});
    assert.equal(initial.revision,2);
    await field("Start with").selectOption("example");
    await field("Pace").selectOption("concise");
    assert.equal((await save()).enabled,false);
    assert((await switchAll()).enabled);
    await button("Add subject").click();
    await profile.getByLabel("Subject name").fill("Geometry");
    await field("Start with").selectOption("principle");
    const {focus} = await save();
    assert(focus);
    await profile.getByText("Guidance saved.",{exact:true}).waitFor();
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
    await switchAll();
    await button("Clear teaching choices").click();
    await turn(editor,"clear",()=>button("Confirm clear").click());
    const final = await open();
    assert.equal(final.enabled,false);
    assert.deepEqual(final.general,{});
    assert.deepEqual(final.subjects,{});
    assert.deepEqual(errors,[]);
    console.log("Restored learner settings, guidance, corrections and independent pauses passed");
  } catch(error) {
    await editor.screenshot({path:path.join(out,"teaching-editor-failure.png")}).catch(()=>{});
    await page.screenshot({path:path.join(out,"teaching-panel-failure.png")}).catch(()=>{});
    throw error;
  } finally { await editor.close(); }
};
