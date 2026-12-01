// Actual native router/drafts/workspaces; disposable owner only, no model request.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
module.exports.exerciseNativeNavigation=async(page,{shell,tutor},out)=>{
 assert.equal(shell,"http://shell.localhost:18105");
 const cases=[],documents=[];let tracking=false;
 const watch=request=>{if(tracking&&request.isNavigationRequest()&&request.frame()===page.mainFrame())documents.push(new URL(request.url()).pathname);};page.on("request",watch);
 const ready=async()=>{await page.locator('html[data-merge-desktop-ready="true"][data-camus-router-ready="true"]').waitFor();};
 const marker=()=>page.evaluate(()=>{window.__camusNavigationRoot=document.getElementById("merge-desktop-root");});
 const retained=async()=>assert.equal(await page.evaluate(()=>window.__camusNavigationRoot===document.getElementById("merge-desktop-root")),true,"Shared chrome DOM survives native routing");
 const at=async(p,title)=>{console.log("NATIVE NAV expecting "+p+" / "+title);await page.waitForURL(u=>u.origin===tutor&&u.pathname===p);await page.locator(".breadcrumb strong").getByText(title,{exact:true}).waitFor();await retained();cases.push({path:p,title});};
 const composer=()=>page.locator("#merge-native-content textarea:visible").first();
 try{
  console.log("NATIVE NAV opening native chat");await page.goto(tutor+"/chat?dt_workspace=");await ready();console.log("NATIVE NAV router hook ready");await composer().waitFor();await composer().fill("A navigation draft to keep.");await marker();tracking=true;
  await page.locator('.desktop-dock a[aria-label="Library"]').click();await at("/learning","Library");
  await page.goBack();await at("/chat","Chat");assert.equal(await composer().inputValue(),"A navigation draft to keep.");
  await page.goForward();await at("/learning","Library");
  for(const [label,p,title] of [["Knowledge","/knowledge-bases","Knowledge"],["Memory","/memory","Memory"],["Task board","/kanban","Study plan"],["Learning notebook","/co-writer","Learning notebook"],["Immersive Reading","/learning/reading","Immersive reading"],["Books","/learning/books","Books"],["Practice","/learning/practice","Practice"]]){
   await page.getByRole("button",{name:"All learning tools",exact:true}).click();
   await page.locator(".command-row").filter({hasText:label}).first().click();await at(p,title);
   await page.getByRole("dialog",{name:"Learning tools",exact:true}).waitFor({state:"hidden"});
  }
  await page.locator('.desktop-dock a[aria-label="Settings"]').click();await at("/settings/general","Settings");
  const output=page.getByRole("combobox",{name:"Model output language",exact:true});const original=await output.inputValue();const changed=(await output.locator("option").evaluateAll(es=>es.map(e=>e.value))).find(value=>value!==original);assert.ok(changed);
  await output.selectOption(changed);await page.getByText("Unsaved changes",{exact:true}).waitFor();
  await page.locator('.desktop-dock a[aria-label="Chat"]').click();await page.getByRole("heading",{name:"Keep your changes?",exact:true}).waitFor();
  await page.getByRole("button",{name:"Keep editing",exact:true}).click();assert.equal(new URL(page.url()).pathname,"/settings/general");assert.equal(await output.inputValue(),changed);await retained();
  await output.selectOption(original);await page.getByText("Unsaved changes",{exact:true}).waitFor({state:"hidden"});
  await page.locator('.desktop-dock a[aria-label="Chat"]').click();await at("/chat","Chat");assert.equal(await composer().inputValue(),"A navigation draft to keep.");await composer().fill("");
  assert.deepEqual(documents,[],"Same-engine controls and Back/Forward never load a document");tracking=false;
  const workspace=await page.evaluate(async()=>{const r=await fetch("/api/settings/workspace/registrations",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({name:"Navigation study"})});return {status:r.status,body:await r.json()};});assert.equal(workspace.status,200);assert.ok(workspace.body.workspace.workspace_id);
  const scope=workspace.body.workspace.workspace_id;
  await page.goto(tutor+"/chat?dt_workspace="+encodeURIComponent(scope));await ready();await composer().waitFor();await composer().fill("A separate workspace draft.");await marker();tracking=true;
  const library=page.locator('.desktop-dock a[aria-label="Library"]');assert.equal(new URL(await library.getAttribute("href"),tutor).searchParams.get("dt_workspace"),scope);
  await library.click();await at("/learning","Library");assert.equal(new URL(page.url()).searchParams.get("dt_workspace"),scope);
  await page.locator('.desktop-dock a[aria-label="Chat"]').click();await at("/chat","Chat");assert.equal(new URL(page.url()).searchParams.get("dt_workspace"),scope);assert.equal(await composer().inputValue(),"A separate workspace draft.");assert.deepEqual(documents,[]);tracking=false;
  await page.goto(tutor+"/chat?dt_workspace=");await ready();assert.equal(await composer().inputValue(),"");
  fs.writeFileSync(path.join(out,"native-navigation-acceptance.json"),JSON.stringify({cases,sameEngineDocumentRequests:documents.length,sharedChromeDomRetained:true,backForwardNativeRouting:true,nativeDraftGuardRetained:true,ordinaryChatDraftRetained:true,selectedWorkspaceAndSeparateDraftRetained:true,configuredResourceSubsetAcceptance:false,advancedRoutesOnlyNotOptionalFeatureAcceptance:true,limit:"Cross-engine navigation remains separate documents; Classroom native Settings already uses its original section routing. Optional Workbench navigation and the persistent cross-engine frame remain unaccepted."},null,2),{flag:"wx"});
  console.log("PASS native same-engine routing: retained chrome, Back/Forward, chat drafts, original unsaved Settings guard, selected workspace and independent draft; advanced breadcrumbs; zero document requests");
 }finally{tracking=false;page.off("request",watch);}
};
