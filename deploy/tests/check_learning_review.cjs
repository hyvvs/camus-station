// Existing native views + Camus build loader. Use throwaway grades only.
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const { execFileSync }=require("node:child_process");
const root=path.resolve(__dirname,"../..");
const app=path.join(root,"apps/shell");
const web=path.join(root,"upstream/deeptutor/web");
const classroom=path.join(root,"upstream/openmaic");
const {chromium}=require(require.resolve("playwright",{paths:[web]}));
const esbuild=require(require.resolve("esbuild",{paths:[app]}));
const adapt=require("../../apps/shell/continuous/learning-review-loader.cjs");

function nativeReports(image){
  assert.match(image,/^sha256:[a-f0-9]{64}$/);
  const run=(file)=>execFileSync("docker",["run","--rm","--pull=never","--network=none",
    "--read-only","--tmpfs","/tmp:rw,size=128m","-e","HOME=/tmp","-e","PYTHONPATH=/app:/bridge",
    "--label","com.docker.compose.project=camus-isolated-learning-review","--mount",
    "type=bind,source="+path.join(__dirname,file)+",target=/fixture.py,readonly","--entrypoint","python",image,
    "-B","/fixture.py"],{encoding:"utf8",timeout:60000});
  run("check_learner_profiles.py");
  return JSON.parse(run("learning_review_fixture.py"));
}

// Real append-only native writer, retry identifiers, grade payloads and
// browser database. The old and revised definitions intentionally reuse IDs.
async function checkQuizVersions(browser) {
  const sources=path.join(classroom,"packages/@openmaic");
  const runtime=path.join(classroom,"lib/quiz/runtime.ts");
  const [file]=(await esbuild.build({
    platform:"browser",bundle:true,write:false,
    alias:{"@camus":app,"@openmaic/dsl":path.join(sources,"dsl/src/index.ts"),
      "@openmaic/storage":path.join(sources,"storage/src/runtime/types.ts"),
      "native-browser-store":path.join(sources,"storage/src/runtime/browser.ts")},
    plugins:[{name:"quiz-writer",setup(build){
      build.onLoad({filter:/[\\/]quiz[\\/]runtime\.ts$/},({path:file})=>({
        contents:adapt.call({resourcePath:file},fs.readFileSync(file,"utf8")),loader:"ts"
      }));
      build.onResolve({filter:/^@\/lib\//},()=>({namespace:"fixture",path:"actor"}));
      build.onLoad({filter:/.*/,namespace:"fixture"},()=>({contents:`
        import {BrowserRuntimeStore} from "native-browser-store";
        const store=new BrowserRuntimeStore({dbName:"private-quiz"});
        export const getRuntimeStore=()=>store,getLearnerKey=async()=>"learner";
        export const clearDraftRecovery=()=>{},clearLegacyQuizStateSnapshot=()=>{};
        export function readLegacyQuizStateSnapshot(){throw Error("unexpected migration");}
      `,resolveDir:classroom}));
    }}],
    stdin:{resolveDir:classroom,contents:`
      import {createQuizAttemptWriter,quizAttemptId,camusQuizSnapshot,camusQuizHistory,camusRetryTarget} from "./lib/quiz/runtime.ts";
      import {getRuntimeStore} from "@/lib/runtime/store";
      import {compareSessions} from "@camus/continuous/session-review.mjs";
      const writer=createQuizAttemptWriter();
      const stageId="stage",sceneId="quiz",attemptId=quizAttemptId(stageId,sceneId,"learner");
      const props={stageId,sceneId,attemptId};
      const readCurrent=()=>camusQuizSnapshot(stageId,sceneId);
      const readHistory=(since,signal)=>camusQuizHistory(stageId,sceneId,since,signal);
      const questions=text=>[{id:"same",question:text,type:"single",points:1,answer:["a"]}];
      const answers={same:"a"},results=[{questionId:"same",correct:true,status:"correct",earned:1}];
      window.grade=async text=>{
        if(await readCurrent()) {
          await writer.recordPhase({...props,answers:{},phase:"draft",startNewAttempt:true});
          props.attemptId=await camusRetryTarget(stageId,sceneId);
        }
        const data={...props,answers,camusQuestions:questions(text)};
        await writer.recordPhase({...data,phase:"submitted"});
        await writer.recordPhase({...data,phase:"reviewed",results});
      };
      window.inspect=async text=>{
        const quiz={...props,answers,results,questions:questions(text),phase:"reviewing"};
        const result=await compareSessions({quiz,readCurrent,readHistory},1,Date.now());
        const history=await readHistory(1);
        const records=await getRuntimeStore().listRecords((await readCurrent()).sessionId,{sceneId});
        const rec=records.at(-1);
        return {result,attempts:history.length,status:(await readCurrent()).phase,keys:Object.keys(rec.payload).sort(),anchor:rec.subAnchor};
      };
    `}
  })).outputFiles;
  const page=await browser.newPage({serviceWorkers:"block"});
  try {
    await page.route("**/*",route=>route.request().url()==="https://quiz.invalid/" ?
      route.fulfill({contentType:"text/html",body:"<main></main>"}) : route.abort());
    const reopen=async()=>{
      await page.goto("https://quiz.invalid/");
      await page.addScriptTag({content:file.text});
    };
    const grade=text=>page.evaluate(q=>window.grade(q),text);
    const inspect=text=>page.evaluate(q=>window.inspect(q),text);
    await reopen();
    await grade("Original wording");
    await grade("Original wording");
    await reopen();
    const before=await inspect("Original wording");
    assert.equal(before.result.count,2,JSON.stringify(before));
    assert.deepEqual(before.keys,["answers","payloadVersion","phase","results"]);
    assert.equal((await inspect("Revised wording")).result.status,"revision");
    await grade("Revised wording");
    assert.equal((await inspect("Revised wording")).result.status,"revision");
    await grade("Revised wording");
    await reopen();
    const after=await inspect("Revised wording");
    assert.equal(after.attempts,4);
    assert.equal(after.result.count,2);
    assert.equal(after.result.filtered,true);
    assert.notEqual(after.result.source,before.result.source);
    assert.notEqual(after.anchor,before.anchor);
    assert.doesNotMatch(JSON.stringify(after),/wording|learner/);
    console.log("Native quiz edits, four attempts and reopened version isolation passed");
  } finally {await page.close();}
}

async function check(){
  const reports=nativeReports(process.argv[2]);
  const versions=reports.pop();
  const [progress]=versions;
  const {sessionsForObjective,extendedReport}=await import("../../apps/shell/continuous/session-review.mjs");
  const python=process.env.CAMUS_TEST_PYTHON || (process.platform==="win32"
    ? path.resolve(root,".venv-deeptutor/Scripts/python.exe") : "python3");
  const methods=execFileSync(python,["-B","-c",[
    "import json,sys","from teaching_methods import method_results",
    "print(json.dumps([[summary for _,summary in method_results(v,'kp',1000,200000)] for v in json.load(sys.stdin)]))",
  ].join("\n")],{input:JSON.stringify(versions),encoding:"utf8"});
  assert.doesNotMatch(methods,/private|evidence|teaching-turn|lesson|strategy|feedback/);
  const [empty,[originalMethod],[correctedMethod],withdrawn]=JSON.parse(methods);
  assert.deepEqual(empty,[]);
  assert.equal(originalMethod.method,"worked");
  assert.equal(originalMethod.report,"helped");
  assert.equal(originalMethod.checks,23);
  assert.equal(originalMethod.misses,1);
  assert.equal(originalMethod.independent,21);
  assert.equal(correctedMethod.method,"analogy");
  assert.equal(correctedMethod.report,"not_helped");
  assert.equal(correctedMethod.checks,2);
  assert.equal(correctedMethod.independent,2);
  assert.deepEqual(withdrawn,[]);
  const projection=execFileSync(python,["-B","-c",[
    "import json,sys","from teaching_path import evidence_window",
    "print(json.dumps(evidence_window(json.load(sys.stdin),'kp',1000,200000)))",
  ].join("\n")],{input:JSON.stringify(progress),encoding:"utf8"});
  assert.doesNotMatch(projection,/practice-|user_answer|question_id|feedback|reference_answer/);
  const links=execFileSync(python,["-B","-c",[
    "import json,sys","from teaching_path import linked_results",
    "print(json.dumps(linked_results(json.load(sys.stdin),'kp',1000,200000)))",
  ].join("\n")],{input:JSON.stringify(progress),encoding:"utf8"});
  assert.deepEqual(JSON.parse(links),[{name:"Apply in context",prerequisite:false,
    independent:1,misses:0,checks:1,days:0,latest:"independent"}]);
  const expanded=extendedReport(reports.at(-1),JSON.parse(projection));
  const history=sessionsForObjective(expanded,1000,200000);
  assert.equal(history.count,23);
  assert.equal(history.misses,1);
  assert.equal(history.helped,1);
  assert.equal(history.kind,"recovery");
  const original=sessionsForObjective(reports[0],1000,200000);
  assert.equal(original.count,3);
  assert.equal(original.kind,"recovery");
  assert.equal(original.helped,1);
  assert.equal(sessionsForObjective(reports[0],101000,200000).status,"few");
  assert.equal(sessionsForObjective(reports.at(-1),1000,200000).status,"incomplete");
  const files=(await esbuild.build({
    platform:"browser",bundle:true,write:false,outdir:"review",jsx:"automatic",
    define:{"process.env.NODE_ENV":'"production"'},
    alias:{"@camus":app,react:path.join(app,"node_modules/react"),"react-dom":path.join(app,"node_modules/react-dom"),
      "motion":path.join(app,"node_modules/motion"),"lucide-react":path.join(app,"node_modules/lucide-react")},
    plugins:[{name:"native-views",setup(b){
      b.onLoad({filter:/(?:ObjectiveDetail|quiz-view)\.tsx$/},({path:file})=>({
        contents:adapt.call({resourcePath:file},fs.readFileSync(file,"utf8")),loader:"tsx"
      }));
      b.onResolve({filter:/^@\/lib\/quiz\/(grading|view-state)$/},({path:name})=>({path:path.join(classroom,name.slice(2)+".ts")}));
      b.onResolve({filter:/^(@\/|react-i18next$|\.\/format$)/},()=>({namespace:"fixture",path:"services"}));
      // Host services are synthetic. Grading, the review state transition,
      // both result renderers and the new sibling use their real source.
      b.onLoad({filter:/.*/,namespace:"fixture"},()=>({contents:`
        export const useI18n=()=>({t:key=>key,locale:window.locale??"en"}),useTranslation=useI18n;
        export const formatRelative=()=>"Recently",formatAbsolute=()=>"Today";
        export const cn=(...args)=>args.join(" "),SpeechButton=()=>null,createLogger=()=>console;
        export const renderQuizMathText=text=>[{type:"text",value:text}];
        export const writeDraftRecovery=()=>{},emitQuizReviewed=()=>{};
        export class QuizRetryProgressedError extends Error {}
        export const activeWorkspaceId=()=>"study", fetchObjectiveReport=async()=>window.examples[window.selected];
        export const camusQuizSnapshot=async()=>window.savedQuiz.state;
        export const camusRetryTarget=async()=>"retry-id";
        export const camusQuizHistory=async()=>null;
        export const loadQuizAttemptState=async()=>window.savedQuiz;
        export const createQuizAttemptWriter=()=>({flushDraft(){},cancelDraft(){},
          async recordPhase(r){window.writes.push(r.phase)}});
      `}));
    }}],
    stdin:{resolveDir:app,loader:"jsx",contents:`
      import {createRoot} from "react-dom/client";
      import {ObjectiveDetail} from "../../upstream/deeptutor/web/components/space/learning/ObjectiveDetail.tsx";
      import {QuizView} from "../../upstream/openmaic/components/scene-renderers/quiz-view.tsx";
      import {gradeChoiceQuestions} from "../../upstream/openmaic/lib/quiz/grading.ts";
      import {DEFAULT_APPEARANCE} from "./lib/desktop.mjs";
      import {themeVariables} from "./lib/themes.mjs";
      const {mode,vars}=themeVariables({...DEFAULT_APPEARANCE,theme:window.theme,background:"none"});
      const html=document.documentElement;
      for(const [name,value] of Object.entries(vars)) html.style.setProperty(name,value);
      html.dataset.themeMode=mode;
      html.style.colorScheme="only "+mode;
      html.classList.toggle("dark",mode==="dark");
      const root=createRoot(document.querySelector("main"));
      window.report=(n,zh=false)=>{window.selected=n;root.render(<ObjectiveDetail pathId="fixture" report={window.examples[n]} zh={zh}/>);};
      const questions=["one","two","three","four"].map((id,i)=>({
        id,type:"single",question:"Sample "+(i+1),options:[{label:"A",value:"A"},{label:"B",value:"B"}],answer:"A",points:1
      }));
      const answers={one:"A",two:"B",four:"private answer"};
      const results=gradeChoiceQuestions(questions,answers);
      questions[3].type="short_answer";
      results[3]={questionId:"four",correct:null,status:"incorrect",earned:0,aiComment:"private comment"};
      window.savedQuiz={attemptId:"sample",state:{phase:"reviewed",answers,results}};
      window.writes=[];
      window.quiz=(locale="en")=>{
        window.locale=locale;
        root.render(<QuizView key={locale} questions={questions} stageId="s" sceneId="q"/>);
      };
      window.report(0);
    `}
  })).outputFiles;
  const dir=fs.mkdtempSync(path.join(root,".phase0-artifacts","learning-ui-"));
  const browser=await chromium.launch({executablePath:process.env.CAMUS_HEADLESS_BROWSER,headless:true,
    args:["--disable-background-networking","--no-proxy-server"]});
  try{
    await checkQuizVersions(browser);
    for(const theme of ["graphite","snow"]) for(const width of [1440,390,320]){
      const page=await browser.newPage({viewport:{width,height:900},serviceWorkers:"block"});
      page.setDefaultTimeout(5000);
      const errors=[];
      page.on("pageerror",err=>errors.push(err.message));
      await page.route("**/*",route=>route.abort());
      await page.setContent('<main style="width:min(720px,94vw);margin:24px auto"></main>');
      await page.addStyleTag({content:fs.readFileSync(path.join(app,"app/globals.css"),"utf8")});
      await page.addStyleTag({content:"body {display:block;overflow:auto;background:var(--backdrop-base)} main {font:14px Arial,sans-serif;color:var(--text);padding:16px;border:1px solid var(--rim);border-radius:16px}"});
      await page.evaluate(({reports,theme})=>{window.process={env:{NODE_ENV:"production"}};window.examples=reports;window.theme=theme;window.fetch=()=>{throw Error("unexpected fetch")}}, {reports,theme});
      await page.addStyleTag({content:files.find(f=>f.path.endsWith(".css")).text});
      await page.addScriptTag({content:files.find(f=>f.path.endsWith(".js")).text});
      const area=page.locator("[data-camus-learning-review]");
      const toggle=area.getByRole("button",{name:"Review attempts",exact:true});
      async function open(kind){
        if(errors.length)throw Error(errors[0]);
        await toggle.waitFor();
        assert.equal(await toggle.getAttribute("aria-expanded"),"false");
        assert.equal(await area.locator("dl").count(),0);
        await toggle.press("Enter");
        await area.locator("dl").waitFor();
        assert(await area.evaluate(el=>el.scrollWidth<=el.clientWidth+1&&el.getBoundingClientRect().right<=innerWidth));
        assert.equal(await area.count(),1);
        assert(await toggle.evaluate(b=>b===document.activeElement&&b.nextElementSibling.id===b.getAttribute("aria-controls")));
        await area.screenshot({path:path.join(dir,kind+"-"+theme+"-"+width+".png")});
        await page.emulateMedia({media:"print"});
        await area.waitFor({state:"hidden"});
        await page.emulateMedia({media:"screen"});
        await area.locator("dl").waitFor();
        assert.doesNotMatch(await area.innerText(),/private answer|private comment/);
      }
      const value=label=>area.getByText(label,{exact:true}).locator("..").locator("dd").innerText();
      await open("objective");
      await area.getByRole("button",{name:"Review teaching suggestion",exact:true}).waitFor();
      assert.equal(await value("Correct independently"),"1");
      assert.equal(await value("Correct with help"),"1");
      assert.equal(await value("Try again"),"1");
      await area.getByText(/After an earlier miss/).waitFor();
      await page.evaluate(()=>window.report(1));
      await area.getByText("Try again",{exact:true}).waitFor({state:"detached"});
      assert.equal(await value("Correct independently"),"2");
      await page.evaluate(()=>window.report(2));
      await area.getByText(/Only attempts with matching evidence/).waitFor();
      assert.equal(await value("Correct independently"),"1");
      await page.evaluate(()=>window.report(3));
      await area.getByText("19",{exact:true}).waitFor();
      assert.equal(await value("Correct independently"),"19");
      assert.equal(await value("Correct with help"),"1");
      assert.equal(await area.getByText("Try again",{exact:true}).count(),0);
      assert.equal(await area.getByText(/After an earlier miss/).count(),0);
      await area.getByText(/Only attempts with matching evidence/).waitFor();
      // Replay only the closed projection from the original native writer.
      // The separate owner-gateway test exercises the real decision endpoints.
      const zh=width===390;
      await page.evaluate(({row,zh})=>{
        window.report(3,zh);
        window.calls=[];
        window.fetch=async (url,options)=>{
          if(url==="/gateway/auth/mode")return Response.json({mode:"account"});
          if(url==="/gateway/auth/csrf")return Response.json({csrfToken:"fixture"});
          if(url!=="/gateway/study-context/teaching/window")throw Error("unexpected review action");
          const data=JSON.parse(options.body);
          window.calls.push(data);
          return Response.json({available:true,window:"fixture",since:1000,now:200000,
            ...(data.methods ? {methods:[{...row,token:"one",excluded:false}]} : {})});
        };
      },{row:originalMethod,zh});
      await area.getByRole("button",{name:zh?"比较教学方式":"Compare methods",exact:true}).press("Enter");
      await area.getByText(zh?/后续表现不一/:/Later results were mixed/).waitFor();
      await area.getByText(zh?/上方汇总最近 20 条记录/:/latest 20 records/).waitFor();
      const sessionCounts=area.locator("dl").filter({has:page.getByText(zh?"错误或部分答对":"Missed or partial",{exact:true})});
      assert.deepEqual(await sessionCounts.locator("dd").allTextContents(),["21","1","1"]);
      const calls=await page.evaluate(()=>window.calls);
      assert.equal(calls.length,2);
      assert.equal(calls[0].objective,"kp");
      assert.equal(calls[0].pathId,"fixture");
      assert.equal(calls[0].recipient.reference.id,"study");
      assert.doesNotMatch(JSON.stringify(calls),/private|helped|worked|practice-|result|question_id/);
      assert(await area.evaluate(el=>el.scrollWidth<=el.clientWidth+1&&el.getBoundingClientRect().right<=innerWidth));
      await area.screenshot({path:path.join(dir,"method-"+theme+"-"+width+".png")});
      await area.getByRole("button",{name:zh?"返回分析":"Back to review"}).click();
      await page.evaluate(()=>{window.report(3);window.fetch=()=>{throw Error("unexpected fetch")};});
      await toggle.press("Space");
      await area.locator("dl").waitFor({state:"detached"});
      await page.evaluate(()=>window.report(0,true));
      await area.getByRole("button",{name:"查看作答分析"}).press("Enter");
      assert.equal(await value("独立答对"),"1");
      assert.equal(await value("借助提示答对"),"1");
      await page.evaluate(()=>window.quiz("zh-CN"));
      await page.getByText("quiz.quizReport").waitFor();
      await area.getByRole("button",{name:"查看作答分析"}).press("Enter");
      assert.equal(await value("暂无确认成绩"),"题号 4");
      await page.evaluate(()=>window.quiz());
      await area.getByRole("button",{name:"Review attempts",exact:true}).waitFor();
      await open("classroom");
      // Mirror the host window shortcut that would otherwise consume a focused Space.
      await page.evaluate(()=>{
        window.addEventListener("keydown",event=>{
          if(event.key===" "){
            event.preventDefault();
            window.writes.push("playback");
          }
        });
      });
      await toggle.press("Space");
      await area.locator("dl").waitFor({state:"detached"});
      await toggle.press("Space");
      await area.locator("dl").waitFor();
      assert.equal(await value("Try again"),"Question 2");
      assert.equal(await value("No answer"),"Question 3");
      assert.equal(await value("No confirmed grade"),"Question 4");
      assert.deepEqual(await page.evaluate(()=>window.writes),[]);
      await page.getByRole("button",{name:"quiz.retry"}).click();
      await area.waitFor({state:"detached"});
      assert.deepEqual(await page.evaluate(()=>window.writes),["draft"]);
      assert.deepEqual(errors,[]);
      await page.close();
    }
    console.log("Native result views, corrections, void, provisional grade, 20-row window, language, print, retry, method comparison and 18 captures passed",dir);
  }finally{await browser.close()}
}
check().catch(error=>{console.error(error);process.exitCode=1});
