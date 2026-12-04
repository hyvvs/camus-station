import test from "node:test";
import assert from "node:assert/strict";
import { nativeNavigationHref, nativeRoute } from "../lib/native-navigation.mjs";
import { tutorLink, classroomLink } from "../lib/navigation.mjs";
const origins = {shell:"http://shell.localhost:8081", tutor:"http://tutor.localhost:8081", classroom:"http://classroom.localhost:8081"};
const config = {deeptutor:origins.tutor, openmaic:origins.classroom, skillsGatewayEndpoint:true};
test("same-engine shared controls retain native routing, cross-engine links retain SSO", () => {
  for (const [destination, path] of [["chat","/chat"],["learning","/learning"],["knowledge","/knowledge-bases"],["memory","/memory"],["tasks","/kanban"]]) {
    const href = tutorLink(config,destination);
    assert.equal(nativeNavigationHref("tutor",href,origins,origins.tutor+"/chat"),path);
    assert.equal(nativeNavigationHref("classroom",href,origins,origins.classroom+"/"),null);
  }
  assert.equal(nativeNavigationHref("classroom",classroomLink(config,"workspace"),origins,origins.classroom+"/"),"/workspace");
  assert.equal(nativeNavigationHref("classroom",classroomLink(config,"models"),origins,origins.classroom+"/"),"/#models");
  assert.equal(nativeNavigationHref("tutor",origins.shell+"/settings",origins,origins.tutor+"/chat"),"/settings/general");
  assert.equal(nativeNavigationHref("classroom",origins.shell+"/settings",origins,origins.classroom+"/"),null);
});
test("native navigation does not swallow auth, API, downloads, foreign or malformed destinations", () => {
  for (const href of ["#main",origins.shell+"/",origins.shell+"/settings/connections","https://other.invalid/chat","http://name:secret@tutor.localhost:8081/chat","/api/download","/gateway/auth/logout","/gateway/auth/sso/start?target=classroom&dest=chat","/gateway/auth/sso/start?target=tutor&dest=chat&target=tutor","/gateway/auth/sso/start?target=tutor&dest=chat&next=https://other.invalid","/gateway/auth/sso/start?target=tutor&dest=__proto__","/gateway/auth/sso/start?target=tutor&dest=chat#bad"]) {
    assert.equal(nativeNavigationHref("tutor",href,origins,origins.tutor+"/chat"),null,href);
  }
  assert.equal(nativeNavigationHref("tutor","/chat?dt_workspace=course-1",origins,origins.tutor+"/chat"),"/chat?dt_workspace=course-1");
  assert.equal(nativeNavigationHref("classroom","/settings/general",origins,origins.classroom+"/"),null);
  assert.throws(()=>tutorLink(config,"toString")); assert.throws(()=>classroomLink(config,"__proto__"));
});
test("native breadcrumbs describe the actual advanced page and respect route boundaries", () => {
  for (const [path,title] of [["/chat/session-1","Chat"],["/knowledge-bases/book-1","Knowledge"],["/memory/graph","Memory"],["/space/skills/edit/skill-1","Skills"],["/kanban","Study plan"],["/learning/books/book-1","Books"],["/learning/reading","Immersive reading"],["/co-writer","Learning notebook"],["/calendar","Calendar"],["/agents","Agents"],["/settings/general","Settings"]]) assert.equal(nativeRoute("tutor",path).title,title,path);
  for (const path of ["/unknown","/chatty","/settings-backup","/"]) assert.equal(nativeRoute("tutor",path).title,"Workspace");
  assert.deepEqual(nativeRoute("classroom","/",true),{active:"settings",title:"Settings"});
});

test("same-engine links carry the selected workspace before native guards or a new tab sees them", () => {
  const current = origins.tutor + "/chat/session-1?dt_workspace=course-1";
  assert.equal(nativeNavigationHref("tutor",tutorLink(config,"learning"),origins,current),"/learning?dt_workspace=course-1");
  assert.equal(nativeNavigationHref("tutor",origins.shell+"/settings",origins,current),"/settings/general?dt_workspace=course-1");
  assert.equal(nativeNavigationHref("tutor","/chat?dt_workspace=course-2",origins,current),"/chat?dt_workspace=course-2");
  assert.equal(nativeNavigationHref("tutor","/chat",origins,origins.tutor+"/learning?dt_workspace="),"/chat?dt_workspace=");
});

test("all current native Tutor page families have a truthful breadcrumb", async () => {
  const {readdir} = await import("node:fs/promises");
  const app = new URL("../../../upstream/deeptutor/web/app/", import.meta.url);
  for (const file of await readdir(app,{recursive:true})) {
    if (!/page\.(tsx|jsx|js|ts)$/.test(file)) continue;
    const path = "/" + file.replaceAll("\\", "/").split("/").slice(0,-1).filter(part=>!part.startsWith("(")).join("/");
    if(path!=="/") assert.notEqual(nativeRoute("tutor",path).title,"Workspace",path);
  }
});
