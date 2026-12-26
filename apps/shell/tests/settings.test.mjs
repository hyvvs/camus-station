import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { SETTINGS_ROUTES, settingsGroups, settingsHref } from "../lib/settings.mjs";
const config={deeptutor:"http://tutor.localhost:8081",openmaic:"http://classroom.localhost:8081",skillsGatewayEndpoint:true};
test("continuous editors keep distinct addresses and native keys",async()=>{
 const {routeSnapshot}=await import("../continuous/route-snapshot.mjs");
 const href=id=>settingsHref(SETTINGS_ROUTES.find(row=>row.id===id),{continuousFrontend:true});
 assert.equal(href("connections"),"/settings/connections");
 assert.equal(href("classroom-providers"),"/classroom#settings/providers");
 assert.equal(href("tutor-connections"),"/settings/provider-profiles");
 assert.deepEqual(routeSnapshot("/settings/[section]",href("tutor-connections"),"dt_workspace=one"),{
  pathname:"/settings/connections",search:"dt_workspace=one",params:{section:"connections"},
 });
});

test("every native settings page and Classroom service remains in the shared registry",()=>{
 const nav=readFileSync(new URL("../../../upstream/deeptutor/web/features/settings/navigation/settings-nav.ts",import.meta.url),"utf8");
 const pages=readFileSync(new URL("../../../upstream/deeptutor/web/features/settings/navigation/settings-pages.ts",import.meta.url),"utf8");
 const aliases=new Set(["tts","stt","imagegen","videogen","models","chat","agents"]);
 const expected=new Set([...nav.matchAll(/key: "([a-z-]+)"/g),...pages.matchAll(/key: '([a-z-]+)'/g)].map(m=>m[1]).filter(k=>!aliases.has(k)));
 const tutor=new Set(SETTINGS_ROUTES.filter(r=>r.engine==="tutor").map(r=>r.section));
 for(const key of expected)assert.ok(tutor.has(key),"Missing native page "+key);
 const types=readFileSync(new URL("../../../upstream/openmaic/lib/types/settings.ts",import.meta.url),"utf8");
 const classroom=new Set(SETTINGS_ROUTES.filter(r=>r.engine==="classroom").map(r=>r.section));
 for(const match of types.matchAll(/\| '([a-z-]+)'/g))assert.ok(classroom.has(match[1]),"Missing Classroom section "+match[1]);
 assert.equal(new Set(SETTINGS_ROUTES.map(r=>r.id)).size,SETTINGS_ROUTES.length);
});
test("cross-engine settings use explicit SSO names; same-engine links preserve the native router",()=>{
 for(const row of SETTINGS_ROUTES){
  const url=new URL(settingsHref(row,config,"http://shell.localhost:8081"));
  if(row.engine==="shell"){assert.equal(url.pathname,row.path);continue;}
  assert.equal(url.pathname,"/gateway/auth/sso/start");assert.equal(url.searchParams.get("dest"),"settings-"+row.section);
  assert.equal(new URL(settingsHref(row,config,"",row.engine)).pathname,new URL(row.path,config.deeptutor).pathname);
  assert.ok(!row.path.includes("//") && !row.path.includes("\\"));
 }
});
test("search finds both engines; native visibility removes only gated native sections",()=>{
 const all=settingsGroups({query:"voice"}).flatMap(g=>g.entries);
 assert.ok(all.some(r=>r.id==="tutor-voice"));
 const restricted=settingsGroups({engine:"classroom",available:["course-models","general"]}).flatMap(g=>g.entries);
 assert.ok(!restricted.some(r=>r.id==="classroom-sandbox"));
 assert.ok(restricted.some(r=>r.id==="tutor-llm"));
 assert.deepEqual(restricted.filter(r=>r.engine==="classroom").map(r=>r.section).sort(),["course-models","general"]);
 assert.equal(settingsGroups({query:"no matching section anywhere"}).length,0);
});

test("native bilingual search metadata survives integration",()=>{
 assert.ok(settingsGroups({query:"φωνή",engine:"tutor",nativeSearch:{voice:"Speech φωνή"}}).flatMap(g=>g.entries).some(r=>r.id==="tutor-voice"));
});

test("bilingual terms work across hosts before the native locale bundle loads",()=>{
 assert.ok(settingsGroups({query:"语音"}).flatMap(g=>g.entries).some(r=>r.id==="tutor-voice"));
});

test("settings categories are organized by purpose and preserve the complete union",()=>{
 const groups=settingsGroups();
 assert.deepEqual(groups.map(g=>g.label),["General","AI connections","Learning","Knowledge & files","Media & web","Agents & tools","Agent connections","System"]);
 assert.equal(groups.flatMap(g=>g.entries).length,52);
 const permissions=groups.find(g=>g.label==="Agents & tools").entries.find(r=>r.id==="skill-permissions");
 assert.equal(settingsHref(permissions,config),"/settings/connections#skill-permissions");
 assert.ok(groups.find(g=>g.label==="AI connections").entries.some(r=>r.engine==="classroom"));
 assert.ok(groups.find(g=>g.label==="AI connections").entries.some(r=>r.engine==="tutor"));
 assert.equal(groups.find(g=>g.label==="Agent connections").entries.length,11);
});
