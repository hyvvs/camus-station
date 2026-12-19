// Production-only regression for runtime origins and warm destination sessions.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
module.exports.exerciseFoundationNavigation=async(page,{shell,tutor,classroom},out)=>{
 assert.equal(shell,"http://shell.localhost:18105");
 const allowed=new Set([shell,tutor,classroom]),routes=[];
 for(const route of ["/","/skills","/settings/connections"]){
  await page.goto(shell+route);await page.locator(".desktop-header").waitFor();
  const links=await page.locator("a[href]").evaluateAll(nodes=>nodes.map(node=>node.href));
  for(const href of links){const url=new URL(href);if(url.protocol==="http:"||url.protocol==="https:")assert.ok(allowed.has(url.origin),"Production route contains an unexpected destination");}
  routes.push({path:route,checkedLinks:links.length});
 }
 const cookieBefore=await page.context().cookies(),handoffs=[];
 const watch=response=>{const url=new URL(response.url());if(url.pathname.startsWith("/gateway/auth/sso/")&&["/gateway/auth/sso/authorize","/gateway/auth/sso/callback","/gateway/auth/sso/consume"].includes(url.pathname))handoffs.push(url.pathname);};page.on("response",watch);
 const visits=[{origin:tutor,dest:"chat",path:"/chat"},{origin:tutor,dest:"settings-general",path:"/settings/general"},{origin:classroom,dest:"settings-general",path:"/",hash:"#settings/general"},{origin:tutor,dest:"settings-appearance",path:"/settings/appearance"},{origin:classroom,dest:"home",path:"/"}];
 try{
  for(const visit of visits){
   console.log("FOUNDATION warm destination "+visit.dest);
   await page.goto(visit.origin+"/gateway/auth/sso/start?target="+(visit.origin===tutor?"tutor":"classroom")+"&dest="+visit.dest);
   await page.waitForURL(u=>u.origin===visit.origin&&u.pathname===visit.path&&(!visit.hash||u.hash===visit.hash));
   await page.locator('html[data-merge-desktop-ready="true"]').waitFor();
  }
  assert.deepEqual(handoffs,[],"Warm navigation must not authorize/callback/consume again");
  const cookieAfter=await page.context().cookies();
  for(const host of ["tutor.localhost","classroom.localhost"]){
   const before=cookieBefore.find(c=>c.domain===host&&c.name==="merge_sid_dev"),after=cookieAfter.find(c=>c.domain===host&&c.name==="merge_sid_dev");
   assert.ok(before&&after);assert.equal(before.value,after.value,"Warm navigation reuses its host session");
  }
 }finally{page.off("response",watch);}
 await require("./check-native-navigation.cjs").exerciseNativeNavigation(page,{shell,tutor,classroom},out);
 await page.goto(shell+"/");
 fs.writeFileSync(path.join(out,"foundation-navigation-acceptance.json"),JSON.stringify({routes,warmVisits:visits.map(v=>({origin:v.origin,destination:v.dest})),warmSsoExchanges:0,hostSessionsRetained:true,limit:"Cross-engine navigation still loads separate native documents; persistent-frame integration remains required."},null,2),{flag:"wx"});
 console.log("PASS production route origins including Skills; verified warm Tutor/Classroom Settings/chat navigation performs no SSO callback or exchange and retains host sessions");
};
