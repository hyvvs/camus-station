// Standalone production React component, synthetic native catalogues, no network.
const assert=require("node:assert/strict");
const path=require("node:path");
const fs=require("node:fs");
const root=path.resolve(__dirname,"../..");
const app=path.join(root,"apps/shell");
const {chromium}=require(require.resolve("playwright",{paths:[path.join(root,"upstream/deeptutor/web")]}));
const esbuild=require(require.resolve("esbuild",{paths:[app]}));

async function check() {
  const bundle=esbuild.buildSync({bundle:true,write:false,jsx:"automatic",platform:"browser",
    define:{"process.env.NODE_ENV":'"production"'},
    stdin:{resolveDir:app,loader:"jsx",contents:`
      import {buildChatMarkdown} from "../../upstream/deeptutor/web/lib/chat-export.ts";
      window.nativeExport=()=>buildChatMarkdown([{role:"assistant",content:"[View source](#camus-source-"+"a".repeat(64)+")"}]);
      import {createRoot} from "react-dom/client";
      import DocumentStudy from "./components/document-study.jsx";
      import {Desktop} from "./components/desktop.jsx";
      import {printCitations} from "./lib/print-citations.mjs";
      window.paginate=quotes=>printCitations({omitted:0,rows:quotes.map((excerpt,i)=>({
        passage:i+1,excerpt,reference:String(i).repeat(24),edition:"b".repeat(64),
        location:"Observatory collection · Unit "+(i+1),notices:["OCR text. Check the original scan."]
      }))});
      import {DEFAULT_APPEARANCE} from "./lib/desktop.mjs";
      import {themeVariables} from "./lib/themes.mjs";
      const {mode,vars}=themeVariables({...DEFAULT_APPEARANCE,theme:window.theme,background:"none"});
      const html=document.documentElement;
      for(const [name,value] of Object.entries(vars)) html.style.setProperty(name,value);
      html.dataset.themeMode=mode;
      html.style.colorScheme="only "+mode;
      html.classList.toggle("dark",mode==="dark");
      const root=createRoot(document.querySelector("main"));
      const client={load:async()=>({revision:1,selection:null})};
      window.passageFocus=()=>root.render(
        <Desktop active="chat" links={{home:"/",chat:"/chat",settings:"/settings"}} tools={[]}
          studyPanel={<div className="document-study">Saved passage</div>}>
          <textarea aria-label="Test composer"/>
        </Desktop>);
      window.study=workspace=>root.render(<DocumentStudy study={{workspace,client}}/>);
      window.sectionStudy=()=>root.render(<DocumentStudy key="chapter" study={{workspace:"",client,
        recipient:{reference:{engine:"classroom",kind:"stage",id:"stage-original"},workspace:null}}}/>);
      window.inspectCitation=()=>root.render(<DocumentStudy citationKey={"a".repeat(64)}
        study={{workspace:"",client,recipient:{reference:{engine:"tutor",kind:"conversation",id:"example"},
          workspace:{engine:"tutor",kind:"workspace",id:""}}}}/>);
      study("");
    `}}).outputFiles[0].text;
  const dir=fs.mkdtempSync(path.join(root,".phase0-artifacts","collection-ui-"));
  const browser=await chromium.launch({executablePath:process.env.CAMUS_HEADLESS_BROWSER,headless:true,
    args:["--disable-background-networking","--no-proxy-server"]});
  try {
    for(const theme of ["graphite","snow"]) for(const width of [1440,390]) {
      const page=await browser.newPage({viewport:{width,height:900},serviceWorkers:"block"});
      page.setDefaultTimeout(7500);
      const errors=[];
      page.on("pageerror",err=>errors.push(err.message));
      await page.route("**/*",route=>route.abort());
      await page.setContent('<main style="width:min(720px,94vw);margin:24px auto"></main>');
      await page.addStyleTag({content:fs.readFileSync(path.join(app,"app/globals.css"),"utf8")});
      await page.addStyleTag({content:"body {display:block;overflow:auto;background:var(--backdrop-base)} main {font:14px Arial,sans-serif;color:var(--text);padding:16px;border:1px solid var(--rim);border-radius:16px}"});
      await page.evaluate(theme=>{
        window.theme=theme;
        window.fetch=async (path,options={})=>{
          const url=new URL(path,"http://local.invalid");
          const api=url.pathname;
          const json=Response.json.bind(Response);
          if(api==="/gateway/auth/mode")return json({mode:"account"});
          if(api==="/gateway/auth/csrf")return json({csrfToken:"test"});
          if(api.startsWith("/gateway/")) {
            const body=JSON.parse(options.body);
            if(api.endsWith("/citation/print")){
              if(window.deferPrint) {
                window.printSignal=options.signal;
                await new Promise(resolve=>{window.releasePrint=resolve;});
              }
              if(window.revoke || body.target?.key!=="a".repeat(64) ||
                  body.target.recipient?.reference.id!=="example") return json({detail:"Changed"},{status:409});
              return json({omitted:0,rows:[{reference:"b".repeat(24),edition:"f".repeat(64),notices:[],
                location:"Optics lecture · Unit 3 · Captions · 1:02:03.125 to 1:02:05 · Character 14",
                excerpt:"light travels in a straight line. <img src=x>"}]});
            }
            if(api.endsWith("/citation/export")){
              if(window.revoke)return json({detail:"Changed"},{status:409});
              return json({text:"Camus ref "+"b".repeat(24)+"\\nlight travels in a straight line.",reference:"b".repeat(24)});
            }
            if(api.endsWith("/citation/context")) {
              if(window.revoke || body.edition!=="f".repeat(64) || body.target?.key!=="a".repeat(64))
                return json({detail:"Changed"},{status:409});
              return json({before:"Within this chapter. In a vacuum, ",excerpt:"light travels in a straight line.",
                after:" A ray bends when it enters glass at an angle.",start:34,edition:"f".repeat(64),
                page:{page:3,heading:"Light and refraction",label:"iii"},
                nearby:body.page===3?null:{page:{page:body.page},text:"A lens bends a ray.",kind:body.page===2?"previous":"heading"},
                item:{pointer:{reference:{engine:"classroom",kind:"material",id:"class-notes"}}}});
            }
            if(api.endsWith("/citation")) {
              if((body.reference!=="a".repeat(64) && body.reference!=="b".repeat(24) &&
                  (body.key!=="a".repeat(64) || body.recipient?.reference.id!=="example")) || window.revoke)
                return json({detail:"Check source access."},{status:409});
              return json({expandable:true,reading:[{page:2,kind:"previous"},{page:6,kind:"heading",label:"Section 4.2"}],
                before:"In a vacuum, ",excerpt:"light travels in a straight line.",
                after:" A ray bends when it enters glass at an angle.",start:13,edition:"f".repeat(64),
                page:{page:3,heading:"Light and refraction",label:"iii"},
                item:{pointer:{reference:{engine:"classroom",kind:"material",id:"class-notes"}}}});
            }
            if(body.selection.references[0].collections)throw Error("Collection became authority");
            if(api.includes("/connected/")) {
              const action=api.split("/").pop();
              const data=body.document;
              if(action==="open")return json({available:true,access:"synthetic"});
              if(data.access!=="synthetic" || window.accessDenied)return json({detail:"Changed"},{status:409});
              if(action==="search")return json({hits:[{id:"fake",title:"Beam",text:"A prism splits light."}]});
              if(action==="review")return json({ticket:"confirm",provider:"Fixture",model:"Local"});
              if(action==="generate" && data.ticket==="confirm")return json({excerpt:"A prism splits light.",gap:"prism"});
              return json({});
            }
            if(api.endsWith("/knowledge")){
              const id=body.selection.references[0].reference.id;
              if(id==="external")return json({files:[]});
              if(id!=="owned")throw Error("Wrong Knowledge base");
              return json({files:[{id:"f",name:"Field notes/"+"Interference patterns ".repeat(9)+"vol 3.pdf"}]});
            }
            if(api.endsWith("/capture"))return json({sources:[{sourceId:"s",versionId:"v"}]});
            if(api.endsWith("/status")&&window.partial)return json({unit:"segment",total:8,searchable:4,
              pending:4,cursor:4,sha256:"f".repeat(64),state:"canceled",issues:[],chapters:[],failed:0});
            if(api.endsWith("/synthesis/review"))return json({scope:"review",provider:"Fixture",model:"Local",
              incomplete:true,coverage:[{first:1,last:8,total:8,partial:true,searchable:4,sampled:3,
                gaps:[[2,3],[6,7]],selected:3,candidates:5,omittedReviews:1}],
              connections:[{left:1,right:3,differentGroups:false}],
              passages:["Light follows a straight line [1].","[1] Only in a uniform medium.",
                "However, refraction changes that path."].map((quote,i)=>({
                source:0,notes:i===0?["c1"]:undefined,footnote:i===1,
                hit:{quote,page:i===2?8:i===1&&window.distantNote?4:1,start:i===1?150:0,citationId:"c"+i},section:{review:i===2}}))});
            if(api.endsWith("/synthesis/create")) {
              window.payload=body;
              return json({lessonId:"stage-new"});
            }
            if(api.endsWith("/status"))return json({unit:"segment",total:2,searchable:2,sha256:"sha",state:"ready",issues:[],chapters:[],failed:0});
            if(api.endsWith("/search")) {
              if(window.revoke)return json({detail:"Check source access."},{status:403});
              if(body.document.options.query==="Wavefronts")return json({hits:[],
                contents:[{page:1,label:"Chapter 1. Wavefronts",kind:"heading"}],
                coverage:{first:1,last:2,complete:true},sha256:"sha"});
              return json({hits:[{page:2,label:"1:13",start:0,end:10,quote:"Refraction",citationId:"proof",first:1,last:2}],
                coverage:{first:1,last:2,complete:true},sha256:"sha"});
            }
            if(api.endsWith("/page")) {
              const {sha256,first,last,page}=body.document.options;
              if(window.revoke||sha256!=="sha"||page!==1||first!==1||last!==2)
                return json({detail:"Check source access."},{status:403});
              return json({page:1,unit:"segment",text:"First principles",heading:"Chapter 1. Wavefronts"});
            }
            if(api.endsWith("/verify"))return json({page:2,unit:"segment",text:"Refraction",
              mentions:[{page:1,label:"Chapter 1",kind:"heading"}],location:{label:"1:13",startSeconds:73.125,cue:"transcript"},citation:{...body.document.options,end:10}});
          }
          if(api==="/api/materials")return json({materials:[{kind:"source",materialId:"c",originalName:"Field notes.pdf"}]});
          if(api==="/api/materials/library")return json({materials:[{materialId:"c",folderId:"x",folderName:"Lab"}]});
          if(api==="/api/stages")return json({stages:[{id:"s",folderId:"x",name:"Colour and light",sceneCount:3}]});
          if(api==="/api/folders")return json({folders:[{id:"x",name:"Light"}]});
          if(api.endsWith("/reading/materials"))return json(url.searchParams.get("dt_workspace")?[]:[
            {material_id:"a",title:"Optics lecture",unit_count:2,render_mode:"audio",extractor:"configured-stt"},
            {material_id:"b",title:"Seminar",unit_count:1,render_mode:"video",extractor:"media-pending"}]);
          if(api.endsWith("/reading/workspaces"))return json({workspaces:[
            {workspace_id:"x",title:"Light",tabs:[{material:{material_id:"a"}}]},
            {workspace_id:"y",title:window.moved?"Laboratory":"Physics",tabs:[{material:{material_id:"a"}}]}]});
          if(api.endsWith("/reading/supported-formats"))return json({extensions:[".pdf"]});
          if(api.endsWith("/knowledge-bases"))return json(url.searchParams.get("dt_workspace")?[]:[
            {id:"owned",name:"Laboratory archive",available:true},
            {id:"external",name:"Online papers",available:true}]);
          if(api.endsWith("/notebooks"))return json({notebooks:[]});
          if(api.endsWith("/books"))return json({books:[]});
          if(api.endsWith("/files/library/"))return json([]);
          throw new Error("Unexpected route "+api);
        };
      },theme);
      await page.addScriptTag({content:bundle});
      const capture=label=>page.screenshot({path:path.join(dir,label+"-"+width+"-"+theme+".png")});
      const click=name=>page.getByRole("button",{name,exact:true}).click();
      await page.locator("summary").click();
      const groups=page.getByRole("combobox",{name:"Collection"});
      await groups.waitFor();
      assert.equal(await groups.locator("option").count(),5);
      assert.ok(await page.getByRole("button",{name:/Seminar/}).isDisabled());
      await capture("sources");
      const exported=await page.evaluate(()=>window.nativeExport());
      const ref=page.getByText("Open a Camus reference",{exact:true});
      await ref.click();
      await page.getByLabel("Camus reference").fill(exported);
      await click("Check source");
      await page.locator("mark").waitFor();
      assert.equal(await page.locator("mark").innerText(),"light travels in a straight line.");
      await capture("markdown");
      const line="Camus ref "+"b".repeat(24)+" · Unit 3 · Character 14 · Edition "+"f".repeat(64);
      await page.getByLabel("Camus reference").fill(line);
      await click("Check source");
      await page.locator("mark").waitFor();
      assert.equal(await page.locator("mark").innerText(),"light travels in a straight line.");
      for (const ambiguous of [line+" "+exported,"Edition "+"a".repeat(64)]) {
        await page.getByLabel("Camus reference").fill(ambiguous);
        await click("Check source");
        await page.getByRole("alert").waitFor();
        assert.equal(await page.locator("mark").count(),0);
      }
      await page.getByLabel("Camus reference").fill(exported+exported);
      await click("Check source");
      await page.getByRole("alert").waitFor();
      assert.equal(await page.locator("mark").count(),0);
      await ref.click();
      await page.locator("mark").waitFor({state:"detached"});
      await page.getByRole("button",{name:/Laboratory archive/}).press("Enter");
      const member=page.getByRole("button",{name:/Interference patterns/});
      await member.waitFor();
      await page.getByLabel("Filter sources").fill("vol 3");
      assert.equal(await page.locator(".pdf-list button").count(),1);
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      await capture("knowledge");
      await page.getByRole("button",{name:"All sources"}).press("Enter");
      await page.getByRole("button",{name:/Online papers/}).press("Enter");
      await page.getByLabel("Search connected source").fill("light");
      await click("Search");
      await page.getByRole("button",{name:/Beam/}).click();
      await page.getByLabel("Study method").selectOption("classroom");
      await page.getByLabel("Question for this passage").fill("What splits light?");
      await click("Review");
      await click("Send once");
      await page.getByText(/A ▢ splits/).waitFor();
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      await capture("connected");
      await page.evaluate(()=>{window.accessDenied=true;});
      await click("Review");
      await page.getByRole("alert").waitFor();
      assert.equal(await page.getByText(/splits light/).count(),0);
      await page.getByRole("button",{name:"All sources"}).press("Enter");
      const visibility=hidden=>page.evaluate(hidden=>{
        Object.defineProperty(document,"hidden",{value:hidden,configurable:true});
        document.dispatchEvent(new Event("visibilitychange"));
      },hidden);
      await visibility(true);
      await page.locator(".pdf-list button").first().waitFor({state:"detached"});
      await page.evaluate(()=>{window.moved=true;});
      await visibility(false);
      await groups.waitFor();
      assert((await groups.textContent()).includes("Laboratory"));
      assert(!(await groups.textContent()).includes("Physics"));
      await groups.selectOption("Lessons-x");
      assert.equal(await page.locator(".pdf-list button").count(),1);
      await groups.selectOption("Reading-x");
      await page.getByLabel("Filter sources").fill("laboratory");
      await page.getByRole("button",{name:/Optics lecture/}).press("Enter");
      const search=page.getByLabel("Search indexed pages");
      await search.fill("refraction");
      await click("Search");
      await page.getByRole("button",{name:/Refraction/}).click();
      const link=page.getByRole("link",{name:"Play from 1:13.125"});
      assert.equal(await link.getAttribute("href"),"/native/tutor/api/reading/materials/a/raw?dt_workspace=#t=73.125");
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      assert.equal(await page.locator(".pdf-page").textContent(),"Refraction");
      await capture("transcript");
      await click("See Chapter 1");
      await page.getByText("First principles",{exact:true}).waitFor();
      assert.equal(await page.locator("mark").count(),0);
      await click("Return to passage");
      await page.locator("mark").waitFor();
      await search.fill("Wavefronts");
      await click("Search");
      assert.equal(await page.locator(".pdf-list button").count(),0);
      await page.getByRole("button",{name:/Contents · Chapter 1/}).click();
      await page.getByText("First principles",{exact:true}).waitFor();
      assert.equal(await page.locator("mark").count(),0);
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      await search.fill("refraction");
      await page.evaluate(()=>{window.revoke=true;});
      await click("Search");
      await page.getByText("Source unavailable",{exact:true}).waitFor();
      assert.equal(await page.locator(".pdf-page, .pdf-list button, .pdf-work a").count(),0);
      assert(!(await page.locator("main").textContent()).includes("Optics lecture"));
      await page.getByLabel("Semantic search",{exact:true}).check();
      assert(!(await page.locator("main").textContent()).includes("Optics lecture"));
      await page.evaluate(()=>window.study("other"));
      await page.locator("details:not([open])").waitFor();
      await page.locator("summary").click();
      await groups.waitFor();
      assert(!(await page.locator("main").textContent()).includes("Optics lecture"));
      assert.equal(await page.getByRole("button",{name:/Laboratory archive/}).count(),0);
      await page.evaluate(()=>{window.revoke=false;window.inspectCitation();});
      const mark=page.locator("mark");
      await mark.waitFor();
      assert.equal(await mark.innerText(),"light travels in a straight line.");
      assert.equal(await page.getByRole("link",{name:"Open original"}).getAttribute("href"),
        "/api/materials/class-notes/original#page=3");
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      await capture("citation");
      await click("Read more context");
      await page.getByText(/Within this chapter/).waitFor();
      await click("Return to citation");
      await click("Previous page");
      await page.getByText("A lens bends a ray.",{exact:true}).waitFor();
      const around=page.getByRole("region",{name:"Surrounding text"});
      assert(await around.evaluate(node=>node.scrollWidth<=node.clientWidth+1));
      await click("Return to citation");
      await click("See Section 4.2");
      await around.waitFor();
      assert.equal(await mark.textContent(),"light travels in a straight line.");
      await capture("linked-section");
      await click("Return to citation");
      await page.getByRole("button",{name:"Previous page",exact:true}).waitFor();
      await page.evaluate(()=>{window.revoke=true;});
      await click("Previous page");
      await page.getByRole("alert").waitFor();
      assert.equal(await around.count(),0);
      assert.equal(await mark.count(),0);
      await page.evaluate(()=>{window.revoke=false;});
      await click("Recheck citation");
      await mark.waitFor();
      const {watchPrint,capturePrint}=require("./print_citations.cjs");
      const printAction=page.getByRole("button",{name:"Print / PDF",exact:true});
      const copied=await capturePrint(page,printAction,path.join(dir,"source-"+width+"-"+theme+".pdf"),
        ["light travels in a straight line. <img src=x>"]);
      assert(copied.includes("1:02:03.125 to 1:02:05") && !copied.includes("A ray bends"));
      if(width===390 && theme==="snow") {
        const quotes=Array.from({length:5},(_,i)=>"Sample "+(i+1)+" "+("Record each value. ".repeat(16)));
        await capturePrint(page,{click:()=>page.evaluate(q=>window.paginate(q),quotes)},
          path.join(dir,"paginated.pdf"),quotes);
      }
      const download=page.waitForEvent("download");
      await click("Export citation");
      assert.equal((await download).suggestedFilename(),"camus-"+"b".repeat(24)+".txt");
      await watchPrint(page);
      await page.evaluate(()=>{window.deferPrint=true;});
      await printAction.click();
      await page.waitForFunction(()=>!!window.releasePrint);
      await visibility(true);
      await mark.waitFor({state:"detached"});
      await page.waitForFunction(()=>window.printSignal.aborted);
      await visibility(false);
      await page.evaluate(()=>{window.deferPrint=false;window.releasePrint();});
      assert.deepEqual(await page.evaluate(()=>{window.restorePrint();return window.printCalls;}),[]);
      await page.evaluate(()=>{window.revoke=true;});
      await page.getByRole("button",{name:"Recheck citation"}).press("Enter");
      await page.getByText(/couldn’t be verified/).waitFor();
      assert.equal(await page.locator("mark, .pdf-work a").count(),0);
      assert(!(await page.locator("main").textContent()).includes("straight line"));
      await page.evaluate(()=>{window.revoke=false;});
      await page.getByRole("button",{name:"Recheck citation"}).press("Enter");
      await mark.waitFor();
      await watchPrint(page);
      await page.evaluate(()=>{window.revoke=true;});
      await printAction.click();
      await mark.waitFor({state:"detached"});
      assert.deepEqual(await page.evaluate(()=>{window.restorePrint();return window.printCalls;}),[]);
      await page.evaluate(()=>{window.revoke=false;window.partial=true;window.sectionStudy();});
      await page.getByRole("button",{name:/Optics lecture/}).click();
      await page.getByText("Study across sections",{exact:true}).click();
      await click("Review excerpts");
      const save=page.getByRole("button",{name:"Create section lesson",exact:true});
      await save.waitFor();
      assert(await save.isDisabled());
      await page.getByText(/Missing units 2–3, 6–7/).waitFor();
      await page.getByText(/3 of 5 passages selected/).waitFor();
      await page.getByText(/Read with note 2/).waitFor();
      await page.getByText(/Footnote 2 · Unit 1/).waitFor();
      await page.getByText(/Passages 1 and 3 · Look for a shared idea/).waitFor();
      const consent=page.getByLabel("Use this incomplete sample");
      await consent.scrollIntoViewIfNeeded();
      await capture("coverage");
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth&&!window.payload));
      await consent.check();
      await click("Edit topic");
      await page.evaluate(()=>{window.distantNote=true;});
      await click("Review excerpts");
      await page.getByText(/Source note 2 · Unit 4 · Character 151 · For passage 1/).waitFor();
      await consent.scrollIntoViewIfNeeded();
      await capture("distant-note");
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth&&!window.payload));
      assert(await save.isDisabled());
      await consent.check();
      await save.click();
      assert.equal(await page.getByRole("link",{name:"Open section lesson"}).getAttribute("href"),"/classroom/stage-new");
      const submitted=await page.evaluate(()=>window.payload);
      assert.equal(submitted.document.allowPartial,true);
      assert.equal(submitted.document.scope,"review");
      assert.equal(submitted.selection.references.length,1);
      assert.equal(submitted.document.recipient.reference.id,"stage-original");
      assert(!JSON.stringify(submitted).includes("refraction"));
      await page.evaluate(()=>window.passageFocus());
      const opener=page.getByRole("button",{name:"Study a passage",exact:true});
      const draft=page.getByRole("textbox",{name:"Test composer"});
      const passage=page.locator("dialog.passage-dialog");
      for(const returnToDraft of [false,true]) {
        await opener.click();
        await passage.waitFor();
        if(returnToDraft) await page.evaluate(()=>{
          // Move into the draft in the same frame the dialog leaves.
          const observer=new MutationObserver(()=>{
            if(document.querySelector("dialog.passage-dialog"))return;
            observer.disconnect();
            document.querySelector('[aria-label="Test composer"]').focus();
          });
          observer.observe(document.body,{childList:true,subtree:true});
        });
        await page.keyboard.press("Escape");
        await passage.waitFor({state:"detached"});
        await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done))));
        const expected=returnToDraft?draft:opener;
        assert(await expected.evaluate(el=>document.activeElement===el),
          returnToDraft?"Closing passage stole focus from the composer":"Lost passage opener");
      }
      await page.keyboard.type("Keep my draft");
      await page.keyboard.press("Enter");
      assert.equal(await passage.count(),0);
      assert((await draft.inputValue()).startsWith("Keep my draft"));
      assert.deepEqual(errors,[]);
      await page.close();
    }
    console.log("PASS collections, connections, transcript, Markdown, citation copies, revocation, workspace switch and composer focus",path.basename(dir));
  } finally {await browser.close();}
}
check().catch(error=>{console.error(error);process.exitCode=1;});
