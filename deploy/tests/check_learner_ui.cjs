// Synthetic repeated visits through the real gateway app with no server ports or external requests.
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {spawn}=require("node:child_process");
const root=path.resolve(__dirname,"../..");
process.chdir(root);
const python=process.env.CAMUS_TEST_PYTHON || (process.platform==="win32"
  ? path.resolve(".venv-deeptutor/Scripts/python.exe") : "python3");
const app=path.resolve("apps/shell");
const {chromium}=require(require.resolve("playwright",{paths:[path.resolve("upstream/deeptutor/web")]}));
const esbuild=require(require.resolve("esbuild",{paths:[app]}));
const service = `
import json,sys
from test_learner_settings import TeachingTests
case=TeachingTests()
case.setUp()
from test_teaching_handoffs import Handoffs
other = Handoffs()
other.f = case.f
device = other.device()
import httpx
version=7
attempts,evidence,notes=[],[],{}
def topic(request):
    key=request.url.path.split("/")[-1]
    if request.url.path.endswith("/topics/index"):
        return httpx.Response(200,json=dict(topics=[dict(path_id=k,name=k.title()) for k in ["geometry","ethics"]]))
    assert key in ("geometry","ethics")
    if "/progress/" in request.url.path:
        reports=notes if key=="geometry" else {k:dict(n,outcome="helped") for k,n in notes.items()}
        graded,records=attempts,evidence
        if key=="ethics" and attempts:
            graded=[dict(attempts[0],question_id="case"+str(i),timestamp=attempts[0]["timestamp"]+i*.01,
                         is_correct=False,error_type="deviation") for i in range(2)]
            records=[dict(evidence[0],question_id=r["question_id"],timestamp=r["timestamp"],
                          session_id="case-"+str(i),result="incorrect") for i,r in enumerate(graded)]
        return httpx.Response(200,json=dict(book_id=key,version=version,
            modules=[dict(knowledge_points=[dict(id="point",name="Similar triangles"),
                         dict(id="scale",name="Scale drawings",prerequisite_ids=["point"])])],
            learner_profile=dict(teaching_observations=reports),quiz_attempts=graded,learning_evidence=records))
    assert request.url.path=="/api/mastery-paths/topics/"+key
    assert request.url.params["dt_workspace"]=="study"
    return httpx.Response(200,json=dict(path_id=key,path_revision=version,
        learner_profile=dict(preferences="Start with a question.",notes="private intake",
            teaching_preferences={"a":{"text":"Use worked examples."},"b":{"text":"Go step by step."}})))
case.f.app.state.material_resolution.transport=httpx.MockTransport(topic)
try:
 for line in sys.stdin:
    action,data=json.loads(line)
    if action=="fixture.example":
        import time
        version+=1
        profile=case.post("inspect")
        focus=case.post("save",accessRevision=profile["accessRevision"],revision=profile["revision"],
                        subject=None,name="Ethics",values=dict(pace="step"))["focus"]
        peer=dict(recipient=case.f.pointer("tutor","workspace","study",None),pathId="ethics")
        state=case.post("state",**peer)
        case.post("select",subject=focus,**peer,**{k:state[k] for k in ("revision","accessRevision","pathVersion")})
        start=time.time()-0.05
        notes["private-key"]=dict(knowledge_point_id="point",strategy="analogy",updated_at=start-0.01,
            text="private observation",session_id="teach",turn_id="turn",basis="learner_report",
            evidence="private source",outcome="not_helped")
        for index, key in enumerate(("point","scale","scale")):
            item=dict(knowledge_point_id=key,question_id="demo"+str(index),timestamp=start+index*0.01)
            attempts.append(dict(item,is_correct=index<2,independent=True))
            evidence.append(dict(item,result="correct" if index<2 else "partial",
                                 hints_used=0,source="mastery_path",assessment_type="quiz",
                                 session_id="check"+str(index)))
        print(json.dumps([200,{}]),flush=True)
        continue
    if action=="fixture.quiz":
        from test_teaching_transfer import Transfer
        from unittest.mock import patch
        case.doCleanups()
        case=Transfer()
        case.setUp()
        case.enterContext(patch("teaching_transfer.inspect_source"))
        case.lesson()
        print(json.dumps([200,case.stage["reference"]["id"]]),flush=True)
        continue
    if action=="fixture.datedEdition":
        case.date_books()
        case.books[0].update(revision=4,updated_at=90000)
        print(json.dumps([200,{}]),flush=True)
        continue
    if action=="fixture.newCheck":
        case.grade(1.05,"fresh-check")
        print(json.dumps([200,{}]),flush=True)
        continue
    if action=="fixture.changeEdition":
        case.books[0]["revision"]+=1
        print(json.dumps([200,{}]),flush=True)
        continue
    if action=="fixture.pathRevision":
        version+=1
        print(json.dumps([200,{}]),flush=True)
        continue
    if action.startswith("device."):
        response=device(action[7:], **data)
    else:
        response=case.f.client.post("/gateway/study-context/teaching/"+action,headers=case.f.headers,json=data)
    print(json.dumps([response.status_code,response.json()]),flush=True)
finally:
 other.doCleanups()
 case.doCleanups()
`;
async function main(){
 const files=(await esbuild.build({
    platform:"browser",bundle:true,write:false,outdir:"profile",jsx:"automatic",
    define:{"process.env.NODE_ENV":'"production"'},
    stdin:{resolveDir:app,loader:"jsx",contents:`
      import {createRoot} from "react-dom/client";
      import {Activity} from "react";
      import {flushSync} from "react-dom";
      import {LearnerSettings,Personalization} from "./components/learner-settings.jsx";
      const chat={reference:{engine:"tutor",kind:"conversation",id:"chat-1"},workspace:{engine:"tutor",kind:"workspace",id:"study"}};
      import LearningReview from "./continuous/learning-review.jsx";
      const events=["incorrect","correct","correct"];
      const report={id:"point",gate:"quantitative",attempts:events.map((result,i)=>({
        question_id:"q"+i,at:i+1,independent:true,is_correct:result==="correct",answer:"private answer"})),
        evidence:events.map((result,i)=>({question_id:"q"+i,timestamp:i+1,source:"mastery_path",assessment_type:"quiz",
          knowledge_point_id:"point",evidence_id:"",result,hints_used:0}))};
      window.activeReport=structuredClone(report);
      window.practice=()=>{
        for (const r of [report,window.activeReport]){
          r.name="Similar triangles";
          r.evidence.forEach((e,i)=>{
            e.session_id="session-"+i;
            e.timestamp=r.attempts[i].at=(Date.now()-10+i)/1000;
          });
        }
        window.activeReport=structuredClone(report);
      };
      import {quizVersion} from "./continuous/quiz-version.mjs";
      window.freshQuiz=async stageId=>{
        const questions=["1","2"].map(id=>({id,type:"single",question:"Recall "+id+"?"}));
        const current={version:await quizVersion(questions),sessionId:"latest",phase:"reviewed",
          submittedAt:new Date(Date.now()-60000).toISOString(),reviewedAt:new Date(Date.now()-30000).toISOString(),
          answers:{"1":["a"],"2":["b"]},results:[
            {questionId:"1",correct:true,earned:1,status:"correct"},
            {questionId:"2",correct:false,earned:0,status:"incorrect"}]};
        const quiz={...current,phase:"reviewing",questions,stageId,sceneId:"quiz",attemptId:"quiz"};
        const container=document.createElement("article");
        document.querySelector("main").replaceChildren(container);
        createRoot(container).render(<LearningReview quiz={quiz} readCurrent={async()=>current}/>);
      };
      window.reviewQuiz=async (stageId,explanation=false)=>{
        const questions=[{id:"1",type:"single",question:"Recall?",
          ...(explanation ? {analysis:"The original quiz explanation."} : {})}];
        const version=await quizVersion(questions);
        const item=(id,t,correct)=>({id,first:t,last:t,version,phase:"reviewed",sessionId:id,
          answers:{"1":["a"]},results:[{questionId:"1",correct,earned:correct?1:0,status:correct?"correct":"incorrect"}]});
        const older=item("prior",80000000,false);
        const early=item("early",90000000,false);
        const later=item("later",92000000,true);
        const latest=item("latest",190000000,false);
        window.correctPrior=()=>{early.results[0]={questionId:"1",correct:true,earned:1,status:"correct"};};
        const quiz={...latest,phase:"reviewing",questions,stageId,sceneId:"quiz",attemptId:"quiz"};
        const container=document.createElement("article");
        document.querySelector("main").replaceChildren(container);
        createRoot(container).render(<LearningReview quiz={quiz} readCurrent={async()=>latest}
          readHistory={async()=>{
            if (window.holdQuiz) await new Promise(resolve=>window.releaseQuiz=resolve);
            return [older,early,later,latest];
          }}/>);
      };
      const readCurrent=async()=>({workspace:"study",report:window.activeReport});
      const root=createRoot(document.querySelector("main"));
      const work=<><LearnerSettings/><Personalization recipient={chat}/>
        <LearningReview report={report} workspace="study" pathId="geometry" readCurrent={readCurrent}/></>;
      window.route=mode=>flushSync(()=>root.render(<Activity mode={mode}>{work}</Activity>));
      window.route("visible");
    `}
 })).outputFiles;
 const browser=await chromium.launch({executablePath:process.env.CAMUS_HEADLESS_BROWSER,headless:true,
    args:["--no-proxy-server","--disable-background-networking"]});
 const serviceJob=spawn(python,["-B","-u","-c",service],
   {stdio:["pipe","pipe","inherit"],windowsHide:true,env:{...process.env,
     PYTHONPATH:["packages/contracts/python","services/gateway","services/gateway/tests"].join(path.delimiter)}});
 const queue=[];
 require("node:readline").createInterface({input:serviceJob.stdout}).on("line",s=>queue.shift()(JSON.parse(s)));
 fs.mkdirSync(".phase0-artifacts",{recursive:true});
 const out=fs.mkdtempSync(path.resolve(".phase0-artifacts","teaching-ui-"));
 console.log(path.basename(out));
 const context=await browser.newContext({serviceWorkers:"block"});
 const page=await context.newPage();
 context.setDefaultTimeout(4500);
 const errors=[];
 let opened=0,unreachable=false,remote,daysAhead=0;
 const writes=[];
 try{
   await context.route("**/*",async route=>{
     const req=route.request(),u=new URL(req.url());
     if(u.origin!=="https://teaching.invalid")return route.abort();
     if(u.pathname==="/")return route.fulfill({contentType:"text/html",body:"<main></main>"});
     if(u.pathname==="/gateway/auth/mode")return route.fulfill({json:{mode:"account"}});
     if(u.pathname==="/gateway/auth/csrf")return route.fulfill({json:{csrfToken:"test"}});
     if(!u.pathname.startsWith("/gateway/study-context/teaching/"))return route.abort();
     assert.doesNotMatch(req.postData(),/private answer|private scratch|Similar triangles|session-0|incorrect|mastery_path/);
     if(u.pathname.endsWith("/compare"))
       assert.doesNotMatch(req.postData(),/answers|earned|results|sessionId|recurringItem|hints_used/);
     if(req.postData().includes('point"') && !u.pathname.endsWith("/compare")) {
       // Only the native objective locator may cross for the session
       // consent check. Never include a grade, transcript or session ID.
       const body=req.postDataJSON();
       assert(["state","window","method-choice"].includes(u.pathname.split("/").pop()));
       assert.equal(body.pathId,"geometry");
       assert.equal(u.pathname.endsWith("/state") ? body.reviewObjective : body.objective,"point");
       assert.doesNotMatch(req.postData(),/session_id|question_id|feedback|attempts|evidence|hints_used/);
     }
     if (unreachable) return route.abort("connectionfailed");
     if (!["state","inspect","window","review","recommend","compare","changes"].includes(u.pathname.split("/").pop()))
       writes.push(u.pathname);
     opened++;
     const [status,json]=await new Promise(resolve=>{
       queue.push(resolve);
       const device=req.frame().page()===remote ? "device." : "";
       serviceJob.stdin.write(JSON.stringify([device+u.pathname.split("/").pop(),req.postDataJSON()])+"\n");
     });
     assert.doesNotMatch(JSON.stringify(json),/private-key|private observation|private source/);
     if (daysAhead && u.pathname.endsWith("/window") && json.available) json.now+=daysAhead*86400000;
     return route.fulfill({status,json});
   });
   const setup=async p=>{
     p.on("pageerror",error=>errors.push(String(error).slice(0,200)));
     await p.goto("https://teaching.invalid/");
     await p.addStyleTag({content:"*{box-sizing:border-box} body{font-family:system-ui;margin:16px;background:Canvas;color:CanvasText} main{max-width:640px;margin:auto}"});
     await p.addStyleTag({content:files.find(f=>f.path.endsWith(".css")).text});
     await p.addScriptTag({content:"window.process={env:{NODE_ENV:'production'}}"});
     await p.addScriptTag({content:files.find(f=>f.path.endsWith(".js")).text});
     const summary=p.locator("summary").first();
     await summary.waitFor();
     return summary;
   };
   // Run foreground timers without tab visibility events or a 30 s sleep.
   await page.addInitScript(()=>{
     const checks=new Map(),add=window.setInterval.bind(window),remove=window.clearInterval.bind(window);
     window.setInterval=(cb,ms,...args)=>{
       const id=add(cb,ms,...args);
       if (ms===30000) checks.set(id,cb);
       return id;
     };
     window.clearInterval=id=>{checks.delete(id);remove(id);};
     window.pollEvidence=async()=>{
       if (!checks.size) throw Error("No active evidence watcher");
       await Promise.all([...checks.values()].map(callback=>callback()));
     };
   });
   const pollEvidence=()=>page.evaluate(()=>window.pollEvidence());
   const head=await setup(page);
   assert.equal(opened,0);
   await head.focus();
   await page.keyboard.press("Enter");
   const field=(root,name)=>root.getByRole("combobox",{name:new RegExp("^"+name)});
   const control=(root,name)=>root.getByRole("button",{name,exact:true});
   const save=async p=>{await control(p,"Save guidance").click();await p.getByText("Guidance saved.",{exact:true}).waitFor();};
   const toggle=page.getByRole("switch",{name:"Personalize guided study"});
   await toggle.click();
   await page.getByText(/On for guided study/).waitFor();
   await field(page,"Pace").selectOption("concise");
   await save(page);
   await control(page,"Add subject").click();
   await page.getByLabel("Subject name").fill("Geometry");
   const notify=type=>page.evaluate(name=>window.dispatchEvent(new Event(name)),type);
   const writesBefore=writes.length;
   unreachable=true;
   await notify("offline");
   await page.getByRole("alert").waitFor();
   assert.equal(await page.getByLabel("Subject name").count(),0);
   unreachable=false;
   await notify("online");
   await page.getByLabel("Subject name").waitFor();
   assert.equal(await page.getByLabel("Subject name").inputValue(),"Geometry");
   assert.equal(writes.length,writesBefore);
   await field(page,"Start with").selectOption("principle");
   await save(page);
   await page.getByText("Personalization",{exact:true}).click();
   await field(page,"Subject for this chat").selectOption({label:"Geometry"});
   await page.getByText("A principle · A concise overview",{exact:true}).waitFor();
   for(const dark of [true,false]){
     await page.evaluate(value=>document.documentElement.style.colorScheme=value,dark?"dark":"light");
     for(const width of [320,390,1366]){
       await page.setViewportSize({width,height:920});
       assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth &&
         Array.from(document.querySelectorAll("details[open]")).every(d=>d.scrollWidth<=d.clientWidth+1)));
       await page.screenshot({path:path.join(out,(dark?"dark":"light")+width+".png"),fullPage:true});
     }
   }
   await control(page,"Pause for this chat").click();
   await control(page,"Resume for this chat").waitFor();
   const other=await context.newPage();
   await (await setup(other)).click();
   await field(other,"Help").selectOption("worked");
   await field(page,"Help").selectOption("hint");
   await save(page);
   await other.getByRole("alert").waitFor();
   await control(other,"Save guidance").click();
   await other.getByText(/Reload them before trying again/).waitFor();
   await control(other,"Discard edits and reload").click();
   await other.locator("select:has(option:checked[value=concise])").waitFor();
   await other.close();
   await control(page,"Resume for this chat").click();
   await page.getByText("A principle · A concise overview · A hint first",{exact:true}).waitFor();
   // A second authenticated session has neither cookies nor BroadcastChannel
   // in common with the first. Advance only its teaching poll, without focus.
   remote=await context.newPage();
   await remote.addInitScript(()=>{
     Object.defineProperty(window,"BroadcastChannel",{value:undefined});
     const interval=window.setInterval.bind(window);
     window.setInterval=(callback,ms,...rest)=>{
       if (ms===12000) window.pollTeaching=callback;
       return interval(callback,ms,...rest);
     };
   });
   await (await setup(remote)).click();
   await field(remote,"Pace").selectOption("step");
   const remoteReview=remote.locator("[data-camus-learning-review]");
   await control(remoteReview,"Review attempts").click();
   await control(remoteReview,"Review teaching suggestion").click();
   await control(remoteReview,"Save preference").waitFor();
   await toggle.click();
   await page.getByText(/Paused everywhere/).waitFor();
   const beforePoll=writes.length;
   await remote.evaluate(()=>window.pollTeaching());
   await remoteReview.getByText(/The review changed/).waitFor();
   await remote.getByRole("alert").waitFor();
   assert.equal(await remote.getByRole("switch",{name:"Personalize guided study"}).isChecked(),false);
   assert.equal(await field(remote,"Pace").inputValue(),"step");
   assert.equal(await control(remoteReview,"Save preference").count(),0);
   assert.equal(writes.length,beforePoll);
   await control(remote,"Discard edits and reload").click();
   await remote.locator("select:has(option:checked[value=concise])").waitFor();
   await toggle.click();
   await page.getByText(/On for guided study/).waitFor();
   await remote.evaluate(()=>window.pollTeaching());
   await remote.getByRole("switch",{name:"Personalize guided study",checked:true}).waitFor();
   await remote.close();
   const review=page.locator("[data-camus-learning-review]");
   await control(review,"Review attempts").click();
   const preview=()=>control(review,"Review teaching suggestion").click();
   const previewWrites=writes.length;
   await preview();
   await control(review,"Save preference").waitFor();
   await pollEvidence();
   await control(review,"Save preference").waitFor();
   await page.evaluate(()=>window.activeReport.evidence[0].voided=true);
   await pollEvidence();
   await review.getByText(/The review changed/).waitFor();
   await page.evaluate(()=>delete window.activeReport.evidence[0].voided);
   await preview();
   await control(review,"Save preference").waitFor();
   await new Promise(resolve=>{
     queue.push(resolve);
     serviceJob.stdin.write(JSON.stringify(["fixture.pathRevision",{}])+"\n");
   });
   await pollEvidence();
   await review.getByText(/The review changed/).waitFor();
   assert.equal(writes.length,previewWrites);
   await preview();
   await review.getByText(/Take a fresh check/).waitFor();
   assert(await control(review,"Save preference").isDisabled());
   await review.getByText(/Separate sessions couldn’t be verified/).waitFor();
   await field(review,"Preference to change").selectOption("pace");
   assert.equal(await control(review,"Save preference").isDisabled(),true);
   await field(review,"Pace").selectOption("step");
   assert.equal(await control(review,"Save preference").isEnabled(),true);
   const viewport=page.viewportSize();
   for(const width of [320,1366]){
     await page.setViewportSize({width,height:900});
     const positions=await Promise.all(["Save preference for","Preference to change","Pace"]
       .map(name=>field(review,name).boundingBox()));
     assert(positions.every(r=>r && r.x>=0 && r.x+r.width<=width));
     const [a,b,c]=positions;
     if(width===320) assert(a.y+a.height<=b.y && b.y+b.height<=c.y);
     else assert(a.x+a.width<=b.x && b.x+b.width<=c.x && Math.abs(a.y-c.y)<2);
     await review.screenshot({path:path.join(out,"correct-preference-"+width+".png")});
   }
   await page.setViewportSize(viewport);
   await page.evaluate(()=>{window.route("hidden");window.route("visible");});
   await review.getByText(/The review changed/).waitFor();
   assert.equal(await control(review,"Save preference").count(),0);
   await preview();
   await field(review,"Save preference for").selectOption({label:"Geometry"});
   await review.getByText("Current choice · A principle",{exact:true}).waitFor();
   assert(await control(review,"Save preference").isDisabled());
   await page.screenshot({path:path.join(out,"objective-proposal.png"),fullPage:true});
   await field(review,"Start with").selectOption("question");
   await page.evaluate(()=>window.activeReport.evidence[0].voided=true);
   await control(review,"Save preference").click();
   await review.getByText(/The review changed/).waitFor();
   await page.evaluate(()=>window.activeReport.evidence[0].voided=false);
   await preview();
   await control(review,"Decline").click();
   await review.getByText(/Declined/).waitFor();
   await preview();
   await review.getByText(/Already reviewed/).waitFor();
   await page.getByText("Correction history",{exact:true}).click();
   await page.getByText("Suggestion declined",{exact:true}).waitFor();
   await page.getByText("A principle · A concise overview · A hint first",{exact:true}).waitFor();
   await review.getByText("Path preferences",{exact:true}).click();
   await field(review,"Subject for this path").selectOption({label:"Geometry"});
   await review.getByText("Saved for this path.").waitFor();
   await review.getByText(/Some path and profile choices differ/).waitFor();
   await control(review,"Pause for this path").click();
   await control(review,"Resume for this path").click();
   await field(review,"Subject for this path").waitFor();
   assert.equal(await field(review,"Subject for this path").locator("option:checked").innerText(),"Geometry");
   const compare=()=>control(review,"Compare sessions").click();
   await compare();
   await review.getByText(/Enable guided study/).waitFor();
   const rec=page.getByRole("switch",{name:"Study recommendations"});
   await rec.click();
   await page.getByText(/On for new results/).waitFor();
   await control(review,"Check linked objectives").click();
   await review.getByText(/Leads to · Scale drawings/).waitFor();
   await review.getByText(/No clear sequence yet/).waitFor();
   await control(review,"Back to review").click();
   await new Promise(resolve=>{
     queue.push(resolve);
     serviceJob.stdin.write(JSON.stringify(["fixture.example",{}])+"\n");
   });
   await control(review,"Check linked objectives").click();
   await review.getByText(/Later sessions · 2.*Correct without help · 1.*Missed or partial · 1.*Revisit/).waitFor();
   for (const width of [1440,320]) {
     await page.setViewportSize({width,height:900});
     assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
     await review.screenshot({path:path.join(out,"linked-"+width+".png")});
   }
   await control(review,"Back to review").click();
   const methods=()=>control(review,"Compare methods").click();
   await methods();
   await control(review,"Compare subjects").click();
   await field(review,"Compare with").selectOption("ethics");
   await field(review,"Objective").selectOption("point");
   await review.getByText(/These paths differ/).waitFor();
   await review.getByText(/Results belong to each path/).waitFor();
   await review.getByText("Geometry · Didn’t help",{exact:true}).waitFor();
   await review.getByText("Ethics · Helped",{exact:true}).waitFor();
   await review.getByText(/Flagged for review in 2 sessions · Interpreting the idea/).waitFor();
   for(const width of [1440,320]){
     await page.setViewportSize({width,height:900});
     assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
     await review.screenshot({path:path.join(out,"subjects-"+width+".png")});
   }
   await control(review,"Close comparison").click();
   await review.getByText(/The results and your feedback differ/).waitFor();
   await review.locator("summary").filter({hasText:"Review feedback"}).click();
   await review.getByRole("combobox",{name:"Feedback",exact:true}).selectOption("helped");
   await review.getByText("Analogy · Helped",{exact:true}).waitFor();
   assert.equal(await review.getByText(/The results and your feedback differ/).count(),0);
   assert(await control(review,"Exclude report").isDisabled());
   await control(review,"Reset preview").click();
   await review.getByText(/The results and your feedback differ/).waitFor();
   for (const width of [320,1440]) {
     await page.setViewportSize({width,height:900});
     assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
     await review.screenshot({path:path.join(out,"methods-"+width+".png")});
   }
   await control(review,"Exclude report").click();
   await review.getByText("Report excluded.",{exact:true}).waitFor();
   await control(review,"Back to review").click();
   await methods();
   await review.locator("summary").filter({hasText:"Review feedback"}).click();
   assert.equal(await review.getByText(/Analogy ·/).count(),0);
   await control(review,"Restore report").click();
   await review.getByText("Report restored.",{exact:true}).waitFor();
   await review.getByText("Analogy · Didn’t help",{exact:true}).waitFor();
   unreachable=true;
   await notify("offline");
   await review.getByText(/Feedback is hidden/).waitFor();
   assert(!(await review.getByText("Analogy · Didn’t help",{exact:true}).isVisible()));
   unreachable=false;
   await notify("online");
   await review.getByText("Analogy · Didn’t help",{exact:true}).waitFor();
   await review.locator("summary").filter({hasText:"Review feedback"}).click();
   await review.getByRole("combobox",{name:"Method",exact:true}).selectOption("worked");
   await review.getByText("Worked example · Didn’t help",{exact:true}).waitFor();
   await page.emulateMedia({media:"print"});
   assert(!(await review.isVisible()));
   await page.emulateMedia({media:"screen"});
   const beforeChange=writes.length;
   unreachable=true;
   await notify("offline");
   await review.getByText(/Feedback is hidden/).waitFor();
   await new Promise(resolve=>{
     queue.push(resolve);
     serviceJob.stdin.write(JSON.stringify(["fixture.pathRevision",{}])+"\n");
   });
   unreachable=false;
   await notify("online");
   await review.getByText(/results or settings changed/).waitFor();
   assert.equal(await review.getByRole("combobox",{name:"Method",exact:true}).count(),0);
   assert.equal(writes.length,beforeChange);
   assert.doesNotMatch(await page.evaluate(()=>JSON.stringify([localStorage,sessionStorage])),
     /private source|not_helped|analogy|private observation|private-key|method-choice/);
   await methods();
   await review.getByText("Analogy · Didn’t help",{exact:true}).waitFor();
   await control(review,"Back to review").click();
   await compare();
   await review.getByText(/Complete two new graded sessions/).waitFor();
   await field(page,"Guidance for").selectOption({label:"Geometry"});
   await field(page,"Learning goal").selectOption("explain");
   await field(page,"Examples about").selectOption("music");
   await save(page);
   await page.getByText(/A principle · A concise overview · A hint first · Explain in my own words · Music/).first().waitFor();
   await page.evaluate(()=>window.practice());
   await compare();
   await review.getByText(/Across 3 sessions.*2 were fully correct without help/).waitFor();
   await review.getByText(/last 2 sessions correctly without help/).waitFor();
   await review.getByText(/Which approach should this exercise use/).waitFor();
   assert.equal(await control(review,"Start practice").count(),0);
   await review.getByRole("button",{name:/^Path · A question/}).click();
   await review.getByText(/What would you predict.*worked example.*one step at a time/).waitFor();
   await control(review,"Change approach").click();
   await review.getByRole("button",{name:/^Profile · A principle/}).click();
   await review.getByText(/Read the rule.*one hint.*one sentence/).waitFor();
   await control(review,"Start practice").click();
   await review.getByRole("textbox").fill("private scratch");
   await review.getByText(/Explain the connection in your own words.*about music/).waitFor();
   const count=writes.length;
   const tempHelp=field(review,"Help for this exercise");
   await tempHelp.selectOption("worked");
   await review.getByText(/Follow a worked example/).waitFor();
   assert.equal(await review.getByRole("textbox").inputValue(),"private scratch");
   assert.equal(writes.length,count);
   // A route change suspends React effects even though the tab stays visible.
   assert(await page.evaluate(()=>{
     window.route("hidden");
     window.route("visible");
     const draft=document.querySelector("[data-camus-learning-review] textarea");
     return draft && !draft.getClientRects().length;
   }));
   await review.getByRole("textbox").waitFor();
   assert.equal(await review.getByRole("textbox").inputValue(),"private scratch");
   assert.equal(writes.length,count);
   unreachable=true;
   await notify("offline");
   await review.getByText(/Practice is hidden/).waitFor();
   assert.equal(await review.getByRole("textbox").count(),0);
   assert.equal(await page.getByText("Subject name",{exact:true}).count(),0);
   unreachable=false;
   await notify("online");
   await review.getByRole("textbox").waitFor();
   assert.equal(await review.getByRole("textbox").inputValue(),"private scratch");
   assert.equal(writes.length,count);
   await field(review,"Subject for this path").waitFor();
   await page.setViewportSize({width:320,height:900});
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   await page.screenshot({path:path.join(out,"practice.png"),fullPage:true});
   const visible=async on=>page.evaluate(show=>{
     Object.defineProperty(document,"hidden",{value:!show,configurable:true});
     document.dispatchEvent(new Event("visibilitychange"));
   },on);
   await visible(false);
   await review.getByRole("textbox").waitFor({state:"hidden"});
   await visible(true);
   await review.getByRole("textbox").waitFor();
   assert.equal(await review.getByRole("textbox").inputValue(),"private scratch");
   // The server clock is the only one advanced. Keep this tab open at
   // the boundary and verify automatic reassessment without another click.
   await visible(false);
   await review.getByRole("textbox").waitFor({state:"hidden"});
   daysAhead=30-3/86400;
   await visible(true);
   await review.getByRole("textbox").waitFor();
   daysAhead=31;
   await review.getByText(/Last attempt started 31 days ago/).waitFor({timeout:8000});
   assert.equal(await tempHelp.inputValue(),"worked");
   assert.equal(await review.getByRole("textbox").inputValue(),"private scratch");
   await tempHelp.selectOption("");
   await review.getByText(/Try a fresh example.*one hint/).waitFor();
   assert.equal(writes.length,count);
   daysAhead=0;
   // A delayed correction can arrive while a draft is visible. A clean
   // check keeps the private answer, a changed grade retires the exercise.
   await pollEvidence();
   assert.equal(await review.getByRole("textbox").inputValue(),"private scratch");
   await page.evaluate(()=>window.activeReport.evidence[1].voided=true);
   await pollEvidence();
   await review.getByText(/results or settings changed/).waitFor();
   assert.equal(await review.locator("textarea").count(),0);
   assert.equal(writes.length,count);
   await page.evaluate(()=>delete window.activeReport.evidence[1].voided);
   await compare();
   await review.getByRole("button",{name:/^Profile · A principle/}).click();
   await control(review,"Start practice").click();
   await review.getByRole("textbox").fill("private scratch");
   await visible(false);
   await new Promise(resolve=>{
     queue.push(resolve);
     serviceJob.stdin.write(JSON.stringify(["fixture.pathRevision",{}])+"\n");
   });
   await visible(true);
   await review.getByText(/results or settings changed/).waitFor();
   assert.equal(await review.locator("textarea").count(),0);
   assert.doesNotMatch(await page.evaluate(()=>JSON.stringify(localStorage)),/private scratch/);
   await compare();
   await review.getByRole("button",{name:/^Profile · A principle/}).click();
   await review.getByText(/Read the rule.*one hint.*one sentence/).waitFor();
   const plan=()=>page.evaluate(()=>Object.entries(localStorage)
     .filter(([k])=>k.startsWith("merge-kit.home-plan.v1:")).flatMap(([,v])=>JSON.parse(v)));
   assert.deepEqual(await plan(),[]);
   await control(review,"Add to plan").click();
   await review.getByText("Added to your plan.").waitFor();
   await control(review,"Add to plan").click();
   await review.getByText("Already in your plan.").waitFor();
   assert.deepEqual((await plan()).map(t=>t.text),["Revisit Similar triangles"]);
   await control(review,"Snooze a day").click();
   await review.getByText(/Snoozed for one day/).waitFor();
   await compare();
   await review.getByText(/Snoozed for one day/).waitFor();
   await page.evaluate(()=>window.practice());
   await compare();
   await control(review,"Dismiss").click();
   await review.getByText(/Dismissed for these results/).waitFor();
   await compare();
   await review.getByText(/Dismissed for these results/).waitFor();
   await rec.click();
   await page.getByText(/Review suggestions off/).waitFor();
   assert.equal((await plan()).length,1);
   await page.emulateMedia({media:"print"});
   assert.equal(await review.isVisible(),false);
   assert.equal(await page.locator("details:visible").count(),0);
   await page.emulateMedia({media:"screen"});
   await setup(page);
   const [,stage]=await new Promise(resolve=>{
     queue.push(resolve);
     serviceJob.stdin.write(JSON.stringify(["fixture.quiz",{}])+"\n");
   });
   // A current quiz can still offer a suggestion. The restored, pre-consent
   // counterpart in check_learner_settings must leave the field blank.
   const countBefore=writes.length;
   await page.evaluate(id=>window.freshQuiz(id),stage);
   await control(review,"Review attempts").click();
   await preview();
   await review.getByText(/Some answers were correct/).waitFor();
   assert.equal(await field(review,"Start with").inputValue(),"question");
   await control(review,"Not now").click();
   assert.equal(writes.length,countBefore);
   await setup(page);
   await page.evaluate(id=>window.reviewQuiz(id,true),stage);
   await control(review,"Review attempts").click();
   await control(review,"Compare attempts").click();
   await control(review,"Start practice").click();
   await field(review,"Help for this exercise").selectOption("worked");
   await review.getByText("Review the explanation for this question",{exact:true}).click();
   await review.getByText("The original quiz explanation.",{exact:true}).waitFor();
   await field(review,"Help for this exercise").selectOption("try");
   assert.equal(await review.getByText("The original quiz explanation.",{exact:true}).count(),0);
   await pollEvidence();
   assert.equal(await field(review,"Help for this exercise").inputValue(),"try");
   await page.evaluate(()=>window.correctPrior());
   await pollEvidence();
   await review.getByText(/results or settings changed/).waitFor();
   assert.equal(writes.length,countBefore);
   await control(review,"Review attempts").click();
   await control(review,"Review attempts").click();
   // The explanation changes the quiz version. Refuse a comparison until
   // the original version from the synthetic lesson is reopened.
   await control(review,"Compare with a path").click();
   await review.getByText(/Reopen the comparison to verify/).waitFor();
   await setup(page);
   await page.evaluate(id=>window.reviewQuiz(id),stage);
   await control(review,"Review attempts").click();
   await control(review,"Compare with a path").click();
   await field(review,"Learning path").selectOption("math");
   await field(review,"Objective").waitFor();
   assert.deepEqual(await field(review,"Objective").locator("option").allTextContents(),["Choose an objective","Foundation"]);
   // Block IndexedDB until the source has been replaced under the same title.
   await page.evaluate(()=>window.holdQuiz=true);
   await field(review,"Objective").selectOption("shared");
   await page.waitForFunction(()=>!!window.releaseQuiz);
   await new Promise(resolve=>{
     queue.push(resolve);
     serviceJob.stdin.write(JSON.stringify(["fixture.changeEdition",{}])+"\n");
   });
   await page.evaluate(()=>{window.holdQuiz=false;window.releaseQuiz();});
   await review.getByText(/Reopen the comparison to verify/).waitFor();
   assert.doesNotMatch(await review.innerText(),/Shared book|quiz attempts included/);
   await control(review,"Check again").click();
   await field(review,"Learning path").selectOption("math");
   await field(review,"Objective").selectOption("shared");
   await review.getByText("Shared book · Book a",{exact:true}).waitFor();
   await review.getByText(/The edition used for earlier checks is unknown/).waitFor();
   await review.getByText(/Reported before the path check · Worked example/).waitFor();
   await review.getByText(/3 quiz attempts included 2 with errors/).waitFor();
   await review.getByText(/Question 1 was missed or partial on 2 attempts/).waitFor();
   await review.getByText(/Worked example · You found it helpful/).waitFor();
   await review.getByText(/latest attempt still had an error.*Help isn’t tracked/).waitFor();
   for(const width of [1440,320]){
     await page.setViewportSize({width,height:900});
     assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
     await review.screenshot({path:path.join(out,"transfer-"+width+".png")});
   }
   async function reopenWith(action){
     await field(review,"Learning path").selectOption("");
     await field(review,"Objective").waitFor({state:"detached"});
     await new Promise(resolve=>{
       queue.push(resolve);
       serviceJob.stdin.write(JSON.stringify([action,{}])+"\n");
     });
     await field(review,"Learning path").selectOption("math");
     await field(review,"Objective").selectOption("shared");
   }
   await reopenWith("fixture.datedEdition");
   await review.getByText(/Try a new independent check/).waitFor();
   assert.doesNotMatch(await review.innerText(),/Worked example|quiz attempts included/);
   await review.screenshot({path:path.join(out,"earlier-edition-320.png")});
   await reopenWith("fixture.newCheck");
   await review.getByText(/The dates fit the current assignment/).waitFor();
   await review.getByText(/2 quiz attempts included 1 with errors/).waitFor();
   assert.doesNotMatch(await review.innerText(),/Worked example|Question 1 was missed/);
   await notify("offline");
   await review.getByText(/Shared book/).waitFor({state:"detached"});
   assert.equal(writes.length,countBefore);
   assert.deepEqual(errors,[]);
   console.log("Transfer, cross-subject results, method preview, exclusion, restore, reconnect, path conflicts, private draft, profile, print and six layouts passed");
 }catch(error){console.log(errors);await page.screenshot({path:path.join(out,"failure.png"),fullPage:true});throw error;}
 finally{
   try {await page.context().unrouteAll({behavior:"wait"});await browser.close();}
   finally {serviceJob.stdin.end();}
 }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
