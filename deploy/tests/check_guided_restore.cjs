// No owner browser, account, provider or installation. Disposable port only.
const assert = require("node:assert/strict");
const path = require("node:path");
const fs = require("node:fs");
const { chromium } = require(require.resolve("playwright", {paths:[__dirname, __dirname+"/../../upstream/deeptutor/web"]}));
const question="What happens to the light?";
const excerpt="Refraction through a lens";
const agents=["camus-guide","camus-reader"];

async function course(page,action,data,expected=200) {
  const result=await page.evaluate(async ({action,data})=>{
    const {csrfToken}=await (await fetch("/gateway/auth/csrf")).json();
    const response=await fetch("/gateway/study-context/materials/course/"+action,{
      method:"POST",headers:{"X-CSRF-Token":csrfToken,"Content-Type":"application/json"},
      body:JSON.stringify(data)});
    return {status:response.status,text:await response.text()};
  },{action,data});
  assert.equal(result.status,expected,action+" "+result.status);
  if(expected!==200)return;
  if(action!=="discuss")return JSON.parse(result.text);
  const events=result.text.split("\n\n").filter(Boolean).map(line=>JSON.parse(line.slice(6)));
  assert.deepEqual(events.map(x=>x.type),["agent_start","text_delta","agent_end",
    "agent_start","text_delta","agent_end","cue_user","done"]);
  assert.deepEqual([events[0].data.agentId,events[3].data.agentId],agents);
  if(data.question==="Which telescope?") {
    assert.equal(events.at(-1).data.totalActions,0);
    for(const i of [1,4]) {
      assert.match(events[i].data.content,/Source 1 · Unit 1 · Character \d+ · Edition [a-f0-9]+/);
      assert.match(events[i].data.content,/Source 2 · Unit 3 · Character \d+ · Edition [a-f0-9]+/);
    }
    assert(events[1].data.content.includes("Optical ▢ telescope"));
    assert(events[4].data.content.includes("Modern observatories telescope"));
    assert(events[4].data.content.includes("Unclear relationship"));
    const codes=text=>Array.from(text.matchAll(/Camus ref ([a-f0-9]{24})/g),match=>match[1]);
    const refs=codes(events[4].data.content);
    assert.equal(new Set(refs).size,2);
    assert.deepEqual(refs,codes(events[1].data.content));
    return refs;
  }
  assert.match(events[1].data.content,/▢ through a lens/);
  assert(events[4].data.content.includes(excerpt));
  for (const i of [1,4])assert.match(events[i].data.content,/Unit 2 · Character \d+ · Edition [a-f0-9]+/);
  assert.equal(events.at(-1).data.totalActions,0);
}

// Operates only on the synthetic restored stage in this private rehearsal.
// Submit real choice grades, then verify the review has no side effects.
async function reviewRestoredQuiz(page,scenes,out) {
  const item=page.getByTestId("scene-item").nth(scenes.length-1);
  const expand=page.getByRole("button",{name:"Expand rail",exact:true});
  // The collapsed rail keeps scene nodes mounted before its toggle in DOM order.
  await item.waitFor({state:"attached"});
  if(await expand.isVisible())await expand.click();
  await item.click();
  const start=page.getByRole("button",{name:"Start Quiz",exact:true});
  const confirm=page.getByRole("alertdialog").getByRole("button",{name:"Confirm",exact:true});
  await start.or(confirm).filter({visible:true}).first().waitFor();
  if(await confirm.isVisible())await confirm.click();
  await gradeQuiz(page,scenes,out);
}

async function gradeQuiz(page,scenes,out,retry=false) {
  if (retry) await page.getByRole("button",{name:"Retry",exact:true}).click();
  await page.getByRole("button",{name:"Start Quiz",exact:true}).click();
  const questions=scenes.at(-1).content.questions;
  assert.equal(questions.length,5);
  for (const q of questions) {
    assert(!q.question.includes("\\.") && q.question.endsWith("."));
    await page.getByText(q.question,{exact:true}).first().waitFor();
  }
  const grids=page.locator("div.grid.gap-2:visible").filter({has:page.locator("button > span.rounded-full")});
  await grids.nth(questions.length-1).waitFor();
  assert.equal(await grids.count(),questions.length);
  for(const [i,q] of questions.entries()){
    const pick=q.options.findIndex(option=>q.answer.includes(option.value)===(i!==1));
    assert(pick>=0 && q.type==="single");
    const choice=grids.nth(i).getByRole("button").nth(pick);
    assert.equal((await choice.locator("span").first().innerText()).trim(),q.options[pick].value);
    await choice.click();
  }
  await page.getByRole("button",{name:"Submit Answers",exact:true}).click();
  // On the last scene the native summary appears asynchronously and takes focus.
  const summary=page.getByTestId("course-end-card");
  if (retry) await page.locator("[data-camus-learning-review]:visible").waitFor();
  if (!retry || await summary.isVisible()) {
    await summary.waitFor();
    assert.equal((await summary.getByTestId("course-end-result").innerText()).trim(),"4 / 5 correct");
    await summary.getByTestId("course-end-close").click();
    await summary.waitFor({state:"detached"});
  }
  if (retry) return;
  const playback=page.locator('button[data-toolbar-control="play"]:visible');
  assert.equal(await playback.getAttribute("aria-label"),"Play");
  const review=page.locator("[data-camus-learning-review]:visible");
  const button=review.getByRole("button",{name:"Review attempts",exact:true});
  await button.waitFor();
  assert.equal(await button.getAttribute("aria-expanded"),"false");
  await button.press("Enter");
  await review.getByText("Question 2",{exact:true}).waitFor();
  assert.equal(await review.locator("dd").count(),1);
  await page.screenshot({path:path.join(out,"reviewed-quiz.png")});
  await button.press("Space");
  await review.locator("dd").waitFor({state:"detached"});
  assert.equal(await button.getAttribute("aria-expanded"),"false");
  assert.equal(await playback.getAttribute("aria-label"),"Play");
  console.log("Restored Classroom submitted five choice grades and isolated the single missed question");
}

async function check(base,out,phase,classroomRoot) {
  assert(["http://shell.localhost:18107","http://localhost:18107"].includes(base));
  assert(["prepare","recover","revoked","interrupt","renew","collect","reopen"].includes(phase));
  const prepare=phase==="prepare";
  const load=name=>JSON.parse(fs.readFileSync(path.join(out,name+".json"),"utf8"));
  const {chat}=load("recording"), initial=load("stage");
  const browser=await chromium.launch({executablePath:process.env.CAMUS_HEADLESS_BROWSER,headless:true,
    args:["--no-proxy-server","--disable-background-networking","--host-resolver-rules=MAP shell.localhost 127.0.0.1"]});
  try {
    const context=await browser.newContext({serviceWorkers:"block",locale:"en-US",viewport:{width:1440,height:940}});
    const page=await context.newPage();
    page.setDefaultTimeout(15500);
    await page.route("**/*",route=>new URL(route.request().url()).origin===base?route.continue():route.abort());
    const errors=[],calls=[];
    page.on("pageerror",error=>errors.push(error.message.slice(0,100)));
    page.on("response",response=>{
      const url=new URL(response.url()).pathname;
      if(url.includes("/materials/") || url.includes("/api/chat/"))calls.push([url.slice(-32),response.status()]);
    });
    const panel=page.locator("dialog .document-study:visible");
    const button=name=>panel.getByRole("button",{name,exact:typeof name==="string"});
    const launch=page.getByRole("button",{name:"Study a passage",exact:true});
    const go=async href=>{
      await page.goto(base+href,{waitUntil:"domcontentloaded"});
      await launch.waitFor();
    };
    const readStage=id=>page.evaluate(async key=>(await fetch("/api/stages/"+key)).json(),id);
    const evidence=panel.getByRole("region",{name:"Saved evidence"});
    const closeStudy=async ()=>{
      await page.keyboard.press("Escape");
      await panel.waitFor({state:"detached"});
    };
    async function inspect(phrase,book=true) {
      await evidence.locator("mark").waitFor();
      assert.equal(await evidence.locator("mark").textContent(),phrase);
      const link=evidence.getByRole("link");
      const href=await link.getAttribute("href");
      if(book) {
        const first=phrase==="Optical instruments telescope";
        assert.equal(href,"/learning/books/bk_"+(first?"4":"5").repeat(32)+"/pages/pg_"+(first?"1":"3").repeat(32)+"?dt_workspace=");
        assert(await evidence.getByText(phrase.replace(" telescope",""),{exact:true}).isVisible());
      } else assert(href.includes("/reading/materials/") && href.includes("#t="));
      assert(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
      return href;
    }
    async function checkContext(name) {
      // The three-page fixtures have one chapter per page. Even when
      // the entire book is selected, context cannot cross the heading.
      const mark=evidence.locator("mark");
      const quote=await mark.textContent();
      const length=()=>mark.evaluate(el=>el.parentElement.textContent.length);
      const short=await length();
      await button("Read more context").click();
      await button("Return to citation").waitFor();
      assert.equal(await mark.textContent(),quote);
      assert((await length())>short && (await length())<=quote.length+1924);
      assert.equal(await evidence.getByRole("button",{name:/^(Previous|Next) page$/i}).count(),0);
      assert(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
      await page.screenshot({path:path.join(out,"expanded-"+name+".png")});
      await button("Return to citation").click();
      await button("Read more context").waitFor();
      assert.equal(await length(),short);
      assert.equal(await mark.textContent(),quote);
    }
    async function connect(lesson) {
      await launch.click();
      await button(/Lens seminar/).click();
      await panel.getByText("2 of 2 segments searchable",{exact:true}).waitFor();
      await panel.getByLabel("First segment").fill("2");
      await panel.getByLabel("Search indexed pages").fill("Refraction");
      await button("Search").click();
      await button(/Refraction through a lens/).click();
      const section=panel.getByRole("region",{name:"Passage study"});
      await section.getByRole("textbox").fill(question);
      await section.getByLabel(lesson?"Save a new Classroom lesson":"Use in the chat composer").check();
      await section.getByLabel(lesson?"Include guided discussion":"Remember this passage after restart").check();
      await button("Review request").click();
      await section.getByText(/study-a/).waitFor();
      await button(lesson?"Create guided course":"Use passage").click();
      if(!lesson) {
        await button("Disconnect passage").waitFor();
        return;
      }
      if(phase==="interrupt") {
        await section.getByRole("alert").waitFor({timeout:118000});
        return;
      }
      const link=section.getByRole("link",{name:"Open new lesson"});
      await link.or(section.getByRole("alert")).waitFor({timeout:118000});
      assert(await link.isVisible(),(await section.innerText()).slice(-180));
      const href=await link.getAttribute("href");
      assert.match(href,/^\/classroom\/stage-[A-Za-z0-9_-]+$/);
      return href.split("/").pop();
    }
    try {
      if(phase==="collect" || phase==="reopen") {
        const pairFile=path.join(out,"paired.json");
        if(phase==="collect") {
          await go("/classroom/"+initial);
          const original=await readStage(initial);
          await launch.click();
          await button(/Optical instruments/).click();
          await panel.getByText("3 of 3 pages searchable",{exact:true}).waitFor();
          await panel.getByLabel("Last page").fill("1");
          await button("Compare with…").click();
          await button(/Modern observatories/).click();
          await panel.getByText("3 of 3 pages searchable",{exact:true}).nth(1).waitFor();
          // Full ranges first. Switching back to a narrower scope must drop the review.
          await panel.getByLabel("Last page").first().fill("3");
          await panel.getByText("Study across sections",{exact:true}).click();
          const lessonTopic=panel.getByLabel("Lesson topic (optional)");
          await lessonTopic.fill("Explain retrieval practice and memory in students");
          await button("Review excerpts").click();
          await panel.getByText(/Passages 1 and 3 · Look for a shared idea/).waitFor({timeout:38000});
          await panel.getByText(/Read with note 2/).waitFor();
          await panel.getByText(/Footnote 2 · Unit 1/).waitFor();
          const related=await panel.locator("details[open] blockquote").allTextContents();
          assert.equal(related.length,3);
          assert(related[1].includes("Beginners were excluded.") && related[2].includes("Active recall"));
          await button("Edit topic").scrollIntoViewIfNeeded();
          await page.screenshot({path:path.join(out,"concept-review.png")});
          await button("Edit topic").click();
          await lessonTopic.fill("Comparez le rappel actif et la mémoire des élèves");
          await button("Review excerpts").click();
          await panel.getByText(/Passages 1 and 3 · Look for a shared idea/).waitFor({timeout:38000});
          assert.deepEqual(await panel.locator("details[open] blockquote").allTextContents(),related);
          await button("Edit topic").scrollIntoViewIfNeeded();
          await page.screenshot({path:path.join(out,"cross-language-review.png")});
          await button("Edit topic").click();
          await lessonTopic.fill("Lenswork");
          await button("Review excerpts").click();
          const create=button("Create section lesson");
          await create.waitFor({timeout:38000});
          const quotes=await panel.locator("details[open] blockquote").allTextContents();
          assert.equal(quotes.length,5);
          assert.equal(await panel.getByLabel("Use this incomplete sample").count(),0);
          assert.equal(await panel.getByText(/Check for a revision/).count(),0);
          assert(await create.isEnabled());
          for(const width of [390,1440]) {
            await page.setViewportSize({width,height:940});
            await create.scrollIntoViewIfNeeded();
            assert(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
            await page.screenshot({path:path.join(out,"sections-"+width+".png")});
          }
          await create.click();
          const completed=panel.getByRole("link",{name:"Open section lesson"});
          await completed.waitFor({timeout:48000});
          const synthesis=(await completed.getAttribute("href")).split("/").pop();
          assert.notEqual(synthesis,initial);
          const whole=await readStage(synthesis);
          assert.deepEqual(whole.scenes.map(s=>s.type),[...Array(5).fill("slide"),"quiz"]);
          assert.equal(whole.scenes[5].content.questions.length,5);
          for(const [i,quote] of quotes.entries()) {
            const elements=whole.scenes[i].content.canvas.elements;
            assert(elements[1].content.includes(quote));
            assert(elements[3].content.includes("3/3 indexed"));
            if(i)assert(elements[2].content.includes("Compare with passage 1"));
          }
          fs.writeFileSync(path.join(out,"synthesis.json"),JSON.stringify({synthesis,quotes,scenes:whole.scenes}));
          await panel.getByLabel("Last page").first().fill("1");
          await completed.waitFor({state:"detached"});
          await panel.getByLabel("First page").nth(1).fill("3");
          await panel.getByLabel("Search indexed pages").fill("telescope");
          await button("Compare").click();
          await button("Verify comparison").click();
          const section=panel.getByRole("region",{name:"Compare evidence"});
          await section.getByLabel("Save a lesson from both passages").check();
          await section.getByRole("textbox").fill("Which telescope?");
          await button("Review paired lesson").click();
          await button("Create paired lesson").waitFor();
          for(const width of [1440,390]) {
            await page.setViewportSize({width,height:900});
            await button("Create paired lesson").scrollIntoViewIfNeeded();
            assert(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
            await page.screenshot({path:path.join(out,"paired-review-"+width+".png")});
          }
          await page.setViewportSize({width:1440,height:940});
          await button("Create paired lesson").click();
          const link=section.getByRole("link",{name:"Open paired lesson"});
          await link.waitFor({timeout:38000});
          const href=await link.getAttribute("href");
          assert.match(href,/^\/classroom\/stage-[A-Za-z0-9_-]+$/);
          const id=href.split("/").pop();
          assert.notEqual(id,initial);
          const paired=await readStage(id);
          assert.deepEqual(paired.scenes.map(s=>s.type),["slide","slide","quiz"]);
          assert(paired.outline.generationComplete);
          assert.equal(paired.scenes[2].content.questions.length,2);
          const sources=paired.stage.description.split("\n");
          assert.equal(sources.length,2);
          for(const [i,phrase] of ["Optical instruments telescope","Modern observatories telescope"].entries()) {
            const slide=paired.scenes[i].content.canvas.elements;
            assert(slide[1].content.includes(phrase));
            assert(slide[2].content.includes("Source "+(i+1)+" · Unit "+(i?3:1)));
            assert.match(sources[i],/^Source [12] · Edition [a-f0-9]{64} · Passage [a-f0-9]{64}$/);
            assert(slide[2].content.includes(sources[i].split("Edition ")[1].slice(0,12)));
          }
          assert.deepEqual((await readStage(initial)).scenes,original.scenes);
          await button("Another question").click();
          await section.getByLabel("Include guided discussion").check();
          await button("Review paired course").click();
          await button("Create paired course").click();
          await link.waitFor({timeout:118000});
          const guided=(await link.getAttribute("href")).split("/").pop();
          assert(guided!==id && guided!==initial);
          const created=await readStage(guided);
          assert.deepEqual(created.stage.agentIds,agents);
          assert.deepEqual(created.scenes.map(s=>s.content),paired.scenes.map(s=>s.content));
          assert(created.outline.generationComplete);
          assert.equal(created.scenes[1].actions[0].elementId,"passage-2");
          const status=await course(page,"status",{stage:guided});
          assert(status.bound && status.paired);
          const refs=await course(page,"discuss",{stage:guided,agents,question:"Which telescope?"});
          assert.deepEqual((await readStage(initial)).scenes,original.scenes);
          if(process.env.CAMUS_CHECK_TEACHING==="1")
            await require("./check_learner_settings.cjs").beforeRestart(page,out);
          fs.writeFileSync(pairFile,JSON.stringify({id,scenes:paired.scenes,
            description:paired.stage.description,guided,status,refs}));
        } else {
          const {synthesis,quotes,scenes}=load("synthesis");
          await go("/classroom/"+synthesis);
          assert.deepEqual((await readStage(synthesis)).scenes,scenes);
          await launch.click();
          const {capturePrint}=require("./print_citations.cjs");
          await capturePrint(page,button("Print lesson sources"),path.join(out,"lesson-sources.pdf"),quotes);
          for(const [i,quote] of quotes.entries()) {
            await evidence.getByRole("button",{name:"Passage "+(i+1),exact:true}).click();
            await evidence.locator("mark").filter({hasText:quote}).waitFor();
            assert.equal(await evidence.locator("mark").textContent(),quote);
            if(i===0)await checkContext("classroom");
            assert((await evidence.getByRole("link").getAttribute("href")).includes("bk_"+(i<3?"4":"5").repeat(32)));
          }
          await closeStudy();
          if(process.env.CAMUS_CHECK_LEARNING_REVIEW==="1")await reviewRestoredQuiz(page,scenes,out);
          if(process.env.CAMUS_CHECK_TEACHING==="1")
            await require("./check_learner_settings.cjs").check(page,out,closeStudy,chat,()=>gradeQuiz(page,scenes,out,true));
          const saved=load("paired");
          await go("/classroom/"+saved.id);
          const paired=await readStage(saved.id);
          assert.deepEqual(paired.scenes,saved.scenes);
          assert.equal(paired.stage.description,saved.description);
          const {checkExports,exportsAfterEdit}=require("./check_cited_exports.cjs");
          const {ids:exportedIds,line}=await checkExports(page,classroomRoot);
          const originals=[];
          await launch.click();
          await evidence.getByText(/The relationship is unclear/).waitFor();
          for(const [i,phrase] of ["Optical instruments telescope","Modern observatories telescope"].entries()) {
            await evidence.getByRole("button",{name:"Passage "+(i+1),exact:true}).click();
            await evidence.locator("mark").filter({hasText:phrase}).waitFor();
            originals.push(await inspect(phrase));
          }
          assert.notEqual(originals[0],originals[1]);
          const opener=panel.getByText("Open a Camus reference",{exact:true});
          await opener.click();
          await panel.getByLabel("Camus reference").fill(line);
          await button("Check source").click();
          const restored=panel.getByLabel("Camus reference").locator("xpath=ancestor::details[1]").locator("mark");
          await restored.waitFor();
          assert.equal(await restored.textContent(),"Modern observatories telescope");
          // An already open lesson may fill the dialog. The newly requested
          // quote must be visible even when the opener started at the bottom.
          await page.waitForFunction(mark=>{
            return document.activeElement?.textContent==="Check source" &&
              Array.from(mark.getClientRects()).some(r=>
                document.elementFromPoint((r.left+r.right)/2,(r.top+r.bottom)/2)===mark);
          },await restored.elementHandle());
          await page.screenshot({path:path.join(out,"exported-reference.png")});
          await closeStudy();
          // Revise the disposable copy without altering the source or guided course.
          await page.goto(base+"/",{waitUntil:"domcontentloaded"});
          const edit=structuredClone(paired);
          edit.scenes[1].content.canvas.elements[1].content="<p>Revised by the learner</p>";
          assert.equal(await page.evaluate(async doc=>(await fetch("/api/stages/"+doc.stage.id,
            {method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify(doc)})).status,edit),200);
          await go("/classroom/"+saved.id);
          await launch.click();
          await evidence.getByText(/This lesson has changed/).waitFor();
          const partial=await capturePrint(page,button("Print lesson sources"),path.join(out,"edited.pdf"),
            ["Optical instruments telescope"],1);
          assert(!partial.includes("Modern observatories") && !partial.includes("Revised by the learner"));
          await button("Passage 2 · edited").click();
          assert.equal(await inspect("Modern observatories telescope"),originals[1]);
          await page.screenshot({path:path.join(out,"lesson-sources-edited.png")});
          await closeStudy();
          await exportsAfterEdit(page,exportedIds);
          assert.deepEqual((await readStage(saved.id)).scenes,edit.scenes);
          const stage=saved.guided;
          assert.deepEqual(await course(page,"status",{stage}),saved.status);
          assert.deepEqual(await course(page,"discuss",{stage,agents,question:"Which telescope?"}),saved.refs);
          await course(page,"revoke",{stage,revision:saved.status.revision});
          await course(page,"discuss",{stage,agents,question:"Which telescope?"},409);
          assert.deepEqual((await readStage(stage)).scenes.map(s=>s.content),saved.scenes.map(s=>s.content));
          await go("/classroom/"+stage);
          await launch.getByText("Sources",{exact:true}).waitFor();
          await launch.click();
          await button("Passage 1").click();
          assert.equal(await inspect("Optical instruments telescope"),originals[0]);
          const shortcuts=evidence.getByRole("button",{name:/^Unit /});
          assert.equal(await shortcuts.count(),2);
          await shortcuts.last().click();
          await evidence.getByText("Discussion source",{exact:true}).waitFor();
          assert((await evidence.locator("mark").textContent()).includes("Modern observatories telescope"));
          await button("Passage 1").click();
          await evidence.getByText("Discussion source",{exact:true}).waitFor({state:"detached"});
          await panel.getByText("Open a Camus reference",{exact:true}).click();
          await panel.getByLabel("Camus reference").fill("Camus ref "+saved.refs[1]);
          await button("Check source").click();
          const source=evidence.filter({has:page.getByText("Discussion source",{exact:true})});
          await source.locator("mark").waitFor();
          const phrase=await source.locator("mark").textContent();
          assert(phrase.includes("Modern observatories telescope"));
          const download=page.waitForEvent("download");
          const discussion=await capturePrint(page,source.getByRole("button",{name:"Print / PDF"}),
            path.join(out,"discussion.pdf"),[phrase]);
          assert(discussion.includes("Discussion evidence.") && discussion.includes(saved.refs[1]));
          await source.getByRole("button",{name:"Export citation"}).click();
          const file=await download;
          assert.equal(file.suggestedFilename(),"camus-"+saved.refs[1]+".txt");
          const text=fs.readFileSync(await file.path(),"utf8");
          assert(text.includes(phrase) && text.includes("Camus ref "+saved.refs[1]));
          const notebook=await page.evaluate(async()=>{
            const reply=await fetch("/native/tutor/api/notebooks?dt_workspace=",{
              method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({name:"Evidence"})});
            if(!reply.ok)throw Error("Notebook create "+reply.status);
            return (await reply.json()).notebook.id;
          });
          await source.getByRole("button",{name:"Save to notebook"}).click();
          await source.getByLabel("Destination notebook").selectOption(notebook);
          await source.getByRole("button",{name:"Save passage"}).click();
          await source.getByRole("link",{name:"Open saved note"}).waitFor();
          const notes=await page.evaluate(async key=>(await fetch("/native/tutor/api/notebooks/"+key+"?dt_workspace=")).json(),notebook);
          assert.equal(notes.records.length,1);
          assert.equal(notes.records[0].metadata.camusReference,saved.refs[1]);
          assert(notes.records[0].output.includes(text.trimEnd()));
          const second=await page.evaluate(async ({notebook,reference})=>{
            const {csrfToken}=await (await fetch("/gateway/auth/csrf")).json();
            const r=await fetch("/gateway/study-context/materials/citation/note",{
              method:"POST",headers:{"X-CSRF-Token":csrfToken,"Content-Type":"application/json"},
              body:JSON.stringify({target:{reference},notebook,workspace:""})});
            return (await r.json()).reference;
          },{notebook,reference:saved.refs[0]});
          assert.equal(second,saved.refs[0]);
          const bulk=await page.evaluate(async key=>{
            const resp=await fetch("/native/tutor/api/notebooks/"+key+"/export?dt_workspace=");
            if(!resp.ok)throw Error("Notebook export "+resp.status);
            return resp.text();
          },notebook);
          assert(bulk.includes("Camus ref "+second) && bulk.includes("Optical instruments telescope"));
          assert(bulk.includes("Camus ref "+saved.refs[1]) && bulk.includes(text.trimEnd()));
          await require("./check_cited_exports.cjs").checkNoteCopies(page,classroomRoot,bulk,saved.refs);
          await page.screenshot({path:path.join(out,"discussion-reference.png")});
          await closeStudy();
          assert(!(await course(page,"status",{stage})).bound);
        }
        await go("/chat/"+chat+"?dt_workspace=");
        await launch.click();
        if(phase==="collect") {
          const add=async (name, field, value)=>{
            await button(name).click();
            await panel.getByText("3 of 3 pages searchable",{exact:true}).waitFor();
            await panel.getByLabel(field).fill(value);
            await button("Add range to chat collection").click();
          };
          await add(/Modern observatories/,"First page","3");
          await add(/Optical instruments/,"Last page","1");
          await button("Move up Optical instruments").click();
          await panel.getByLabel("Remember this collection after restart").check();
          await button("Review collection").click();
          await button("Use collection").waitFor();
          for(const width of [1440,390]) {
            await page.setViewportSize({width,height:900});
            await button("Use collection").scrollIntoViewIfNeeded();
            assert(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
            await page.screenshot({path:path.join(out,"collection-review-"+width+".png")});
          }
          await page.setViewportSize({width:1440,height:940});
          await button("Use collection").click();
        }
        await button("Disconnect collection").waitFor();
        const text=await panel.getByRole("region",{name:"Connected collection"}).innerText();
        assert(text.includes("1. Optical instruments") && text.includes("2. Modern observatories"));
        assert(text.includes("Units 1–1") && text.includes("Units 3–3"));
        await page.keyboard.press("Escape");
        await panel.waitFor({state:"detached"});
        const composer=page.locator('#merge-native-content textarea:visible, #merge-native-content [contenteditable="true"]:visible').first();
        // A restored collection can be visible before the previous turn
        // and the controlled editor are ready. Keep the keyboard path and
        // wait for the real Send control. Never retry a submission.
        const index=phase==="collect"?0:1;
        if(index) await page.getByText(/Source 2 · unit 3 · character/).first().waitFor();
        const ask = async question => {
          await composer.fill(question);
          await page.locator('#merge-native-content button[aria-label="Send"]:enabled:visible').first().waitFor();
          await composer.press("Enter");
        };
        await ask("Which telescope?");
        await page.getByText(/Source 1 · unit 1 · character/).nth(index).waitFor({timeout:38000});
        await page.getByText(/Source 2 · unit 3 · character/).nth(index).waitFor();
        await page.getByText(/Unclear relationship between excerpts 1 and 2/).nth(index).waitFor();
        if(phase==="reopen"){
          const address=page.url();
          await composer.fill("Preserve this draft");
          let exported;
          // Use the previous turn's links after a real gateway restart.
          for(const [i,phrase] of ["Optical instruments telescope","Modern observatories telescope"].entries()) {
            await page.setViewportSize({width:i?390:1440,height:900});
            const link=page.getByText(new RegExp("Source "+(i+1)+" · unit")).first().getByRole("link",{name:"View source"});
            exported="[View source]("+await link.getAttribute("href")+")";
            await link.click();
            await inspect(phrase);
            await checkContext("chat-"+i);
            await page.screenshot({path:path.join(out,"chat-citation-"+i+".png")});
            await closeStudy();
            assert.equal(page.url(),address);
            assert(await composer.evaluate(el=>(el.value||el.textContent).includes("Preserve this draft")));
          }
          await page.setViewportSize({width:1440,height:940});
          await ask("Summarize the telescope across sources");
          await page.getByText("Section summaries",{exact:true}).waitFor({timeout:38000});
          await page.getByText(/Source 2 · unit 3 · character/).nth(2).waitFor();
          await page.getByText(/Source 2 · unit 3 · character/).nth(2).getByRole("link",{name:"View source"}).click();
          await evidence.locator("mark").waitFor();
          assert((await evidence.locator("mark").textContent()).includes("Modern observatories telescope."));
          await closeStudy();
          assert.equal(page.url(),address);
          await ask("Explain retrieval practice and memory in students");
          await page.getByText("Possible connections",{exact:true}).waitFor({timeout:38000});
          await page.getByText(/Footnote to excerpt 1/).waitFor();
          await page.getByText(/Active recall helped pupils/).waitFor();
          await page.getByText(/2 of 2 passages selected · 2 cited/).waitFor();
          const footnote=page.getByText(/Source 1 · unit 1 · character/).last().getByRole("link",{name:"View source"});
          await footnote.click();
          await evidence.locator("mark").filter({hasText:"Beginners were excluded."}).waitFor();
          await page.screenshot({path:path.join(out,"cited-footnote.png")});
          await closeStudy();
          assert.equal(page.url(),address);
          await ask("Explica la recuperación activa y la memoria en estudiantes");
          await page.getByText("Possible connections",{exact:true}).nth(1).waitFor({timeout:38000});
          await page.getByText(/Footnote to excerpt 1/).nth(1).waitFor();
          await page.getByText(/Active recall helped pupils/).nth(1).waitFor();
          await page.getByText(/2 of 2 passages selected · 2 cited/).nth(1).waitFor();
          await page.screenshot({path:path.join(out,"cross-language-chat.png")});
          await launch.click();
          await button("Disconnect collection").click();
          await button("Disconnect collection").waitFor({state:"detached"});
          await panel.getByText("Open a Camus reference",{exact:true}).click();
          await panel.getByLabel("Camus reference").fill(exported);
          await button("Check source").click();
          await inspect("Modern observatories telescope");
          await page.screenshot({path:path.join(out,"markdown-reference.png")});
          const markdown=await require("./print_citations.cjs").capturePrint(page,button("Print / PDF"),
            path.join(out,"markdown-reference.pdf"),["Modern observatories telescope"]);
          assert(markdown.includes(exported.match(/camus-source-([a-f0-9]{64})/)[1]));
          assert.equal(await button("Disconnect collection").count(),0);
        }
        assert.deepEqual(errors,[]);
        console.log("Conversation collection",phase);
        return;
      }
      const fixture=prepare?{}:load("guided");
      await go("/classroom/"+initial);
      const original=await readStage(initial);
      if(phase==="interrupt") {
        await connect(true);
        return;
      }
      if(phase==="renew") {
        await launch.click();
        await button("Review draft").click();
        await button("Allow and resume").waitFor();
        const draft=panel.getByRole("region",{name:"Interrupted lesson"});
        assert((await draft.innerText()).includes("1 saved scene"));
        assert((await draft.innerText()).includes(excerpt));
        await page.screenshot({path:path.join(out,"draft-review.png")});
        await button("Cancel").click();
        await button("Review draft").click();
        await button("Allow and resume").click();
        const link=draft.getByRole("link",{name:"Open resumed lesson"});
        await link.waitFor({timeout:118000});
        const stage=(await link.getAttribute("href")).split("/").pop();
        assert.notEqual(stage,initial);
        assert.notEqual(stage,fixture.stage);
        const doc=await readStage(stage);
        assert.deepEqual(doc.scenes.map(s=>s.type),["slide","quiz"]);
        assert.deepEqual((await readStage(initial)).scenes,original.scenes);
        assert((await course(page,"status",{stage})).bound);
        assert(!(await course(page,"status",{stage:initial})).drafts);
        assert.deepEqual(errors,[]);
        return;
      }
      if(prepare) {
        fixture.stage=await connect(true);
        assert.notEqual(fixture.stage,initial);
        assert.deepEqual((await readStage(initial)).scenes,original.scenes);
      }
      const {stage}=fixture;
      await go("/classroom/"+stage);
      await page.getByText(excerpt,{exact:true}).filter({visible:true}).first().waitFor();
      const doc=await readStage(stage);
      assert.deepEqual(doc.stage.agentIds,agents);
      assert.deepEqual(doc.scenes.map(s=>s.type),["slide","quiz"]);
      assert(doc.outline.generationComplete);
      assert.deepEqual(doc.scenes.flatMap(s=>s.actions||[]).map(a=>a.type),["spotlight"]);
      assert(!/HiddenSolution|PrivateQuestion|Separate background/.test(JSON.stringify(doc.scenes)));
      // Send native requests directly, without the continuous client's dispatch
      // or roster. Neither a cold restore nor revocation opens ordinary model access.
      const legacy=await page.evaluate(async id=>{
        const results=[];
        for (const [url,body] of [
          ["/api/chat/pi",{messages:[],config:{agentIds:["default-1"]},storeState:{stage:{id},scenes:[]}}],
          ["/api/agent/sessions",{stageId:id,existingCourse:true}],
          ["/api/agent/sessions",{prompt:"Use this course",courseRefs:[{stageId:id,title:"Study",kind:"course"}]}],
        ]) {
          const result=await fetch(url,{method:"POST",headers:{"Content-Type":"application/json"},
            body:JSON.stringify(body)});
          results.push([result.status,(await result.text()).includes("Guide or Reader")]);
        }
        return results;
      },stage);
      assert.deepEqual(legacy,[[409,true],[409,true],[409,true]]);
      const directRequests=calls.filter(([route])=>route.includes("/api/chat/pi")).length;
      assert.equal(directRequests,1);
      const status=await course(page,"status",{stage});
      if(phase==="revoked") {
        assert(!status.bound);
        assert.deepEqual(doc.scenes,fixture.scenes);
        await course(page,"discuss",{stage,agents,question},409);
        await require("./check_cited_exports.cjs").checkExports(
          page,classroomRoot,[excerpt],"Transcribed audio · 0:01:13");
        const pending=page.waitForResponse(r=>r.url().endsWith("/materials/chat/status") &&
          r.request().postDataJSON().recipient.reference.id===chat);
        await go("/chat/"+chat+"?dt_workspace=");
        const chatStatus=await pending;
        assert.equal(chatStatus.status(),200);
        assert.equal((await chatStatus.json()).bound,false);
        await page.getByText(/Selected passage · unit 2/).nth(2).waitFor();
        await page.getByRole("link",{name:"View source",exact:true}).last().click();
        assert((await inspect(excerpt,false)).endsWith("#t=73"));
        const printed=await require("./print_citations.cjs").capturePrint(page,button("Print / PDF"),
          path.join(out,"transcript.pdf"),[excerpt]);
        assert(printed.includes("Transcribed audio · 0:01:13") && !printed.includes("Opening remarks"));
        const saving=page.waitForEvent("download");
        await button("Export citation").click();
        const transcript=fs.readFileSync(await (await saving).path(),"utf8");
        assert(transcript.includes("Transcribed audio · 0:01:13") && transcript.includes(excerpt));
        assert(!transcript.includes("Opening remarks") && printed.includes(transcript.match(/Camus ref [a-f0-9]+/)[0]));
        await closeStudy();
        await launch.click();
        await button(/Lens seminar/).waitFor();
        assert.equal(await button("Disconnect passage").count(),0);
        assert.deepEqual(errors,[]);
        console.log("Revocation and saved work survive service replacement");
        return;
      }
      assert(status.bound);
      if(prepare) {
        fixture.status=status;
        fixture.scenes=doc.scenes;
      } else {
        assert.deepEqual(status,fixture.status);
        assert.deepEqual(doc.scenes,fixture.scenes);
      }
      if(!prepare) {
        // Only edit the freshly generated synthetic stage, never the source.
        const save=async value=>assert.equal(await page.evaluate(async doc=>{
          const response=await fetch("/api/stages/"+doc.stage.id,{method:"PUT",
            headers:{"Content-Type":"application/json"},body:JSON.stringify(doc)});
          return response.status;
        },value),200);
        const changed=structuredClone(doc);
        changed.outline.outlines[0].title="Revised learning goal";
        await save(changed);
        assert.equal((await readStage(stage)).outline.outlines[0].title,"Revised learning goal");
        await course(page,"discuss",{stage,agents,question},409);
        await save(doc);
        assert.deepEqual((await readStage(stage)).scenes,fixture.scenes);
      }
      await course(page,"revoke",{stage,revision:"stale"},409);
      await course(page,"discuss",{stage,agents,question});
      await page.getByRole("button",{name:"Study a passage",exact:true}).getByText("Passage").waitFor();
      assert(await launch.evaluate(el=>el.clientHeight>=36 && el.scrollWidth<=el.clientWidth+1 &&
        getComputedStyle(el).display.includes("flex")));
      await page.screenshot({path:path.join(out,"guided-"+phase+".png")});
      if(!prepare) {
        // Use the real native roundtable shortcut, input and dispatch path.
        await page.keyboard.press("t");
        const box=page.locator("#merge-native-content textarea:visible").last();
        await box.fill(question);
        const response=page.waitForResponse(r=>r.url().endsWith("/materials/course/discuss"));
        await box.press("Enter");
        const reply=await response;
        assert.equal(reply.status(),200);
        assert.equal(reply.request().postDataJSON().stage,stage);
        const messages=(await reply.text()).split("\n\n").filter(Boolean).map(line=>JSON.parse(line.slice(6)));
        const texts=messages.filter(m=>m.type==="text_delta").map(m=>m.data.content);
        assert(texts.length && texts.every(text=>text.includes("Unit 2 · Character")));
        assert.equal(texts[0].split("\n")[0],"Which term completes this sentence? ▢ through a lens");
        assert.equal(calls.filter(([route])=>route.includes("/api/chat/pi")).length,directRequests);
        await page.getByText(/Which term completes this sentence\? ▢ through a lens/).filter({visible:true}).first().waitFor()
          .catch(()=>errors.push("Guide's question was not visible in the roundtable"));
        await page.screenshot({path:path.join(out,"guided-roundtable.png")});
        await go("/classroom/"+stage);
        await launch.click();
        await button("Revoke passage access").click();
        await button("Revoke passage access").waitFor({state:"detached"});
        assert.equal((await course(page,"status",{stage})).bound,false);
        await course(page,"discuss",{stage,agents,question},409);
        assert.deepEqual((await readStage(stage)).scenes,fixture.scenes);
      }
      await go("/chat/"+chat+"?dt_workspace=");
      if(prepare) {
        await connect(false);
        fs.writeFileSync(path.join(out,"guided.json"),JSON.stringify(fixture),{flag:"wx"});
      } else {
        const citations=page.getByText(/Selected passage · unit 2/);
        await citations.nth(1).waitFor();
        await launch.click();
        await panel.getByText(/Remembered on this device/).waitFor();
        await page.keyboard.press("Escape");
        await panel.waitFor({state:"detached"});
        const composer=page.locator('#merge-native-content textarea:visible, #merge-native-content [contenteditable="true"]:visible').first();
        await composer.fill(question);
        await composer.press("Enter");
        await citations.nth(2).waitFor();
        await launch.click();
        await button("Disconnect passage").click();
        await button("Disconnect passage").waitFor({state:"detached"});
        await page.reload({waitUntil:"domcontentloaded"});
        await citations.nth(2).waitFor();
        await launch.click();
        await button(/Lens seminar/).waitFor();
        assert.equal(await button("Disconnect passage").count(),0);
        await go("/classroom/"+stage);
        await course(page,"discuss",{stage,agents,question},409);
      }
      assert.deepEqual(errors,[]);
      console.log("Guided course and Chat permissions",phase);
    } catch (error) {
      await page.screenshot({path:path.join(out,"guided-failure.png")});
      console.log("Guided fixture",phase,errors,calls.slice(-8),(await panel.allTextContents()).join("").slice(-220));
      throw error;
    } finally {await page.close();}
  } finally {await browser.close();}
}
check(...process.argv.slice(2)).catch(error=>{console.error(error);process.exitCode=1;});
