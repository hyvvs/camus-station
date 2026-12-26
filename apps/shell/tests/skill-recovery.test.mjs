import test from "node:test";
import assert from "node:assert/strict";
import {keepPack,savedPack,packageKey,keepCreation,savedCreation,keepImport,savedImport,previousSelection} from "../lib/skill-recovery.mjs";
import {drafts,keepDraft,forgetDraft,resolveDraft,savedReview,keepReview,beginSwitch,finishSwitch,switchResults} from "../lib/skill-recovery.mjs";

const scope="a".repeat(64),path="/chat/sample";
const pinned={engine:"tutor",id:"cs-demo",layer:"package",versionRef:"sha256:v1",command:"compare"};
const offer={...pinned,launcher:{commands:[{name:"compare",template:"private template"}]}};
const row={name:"Notes",package:{guidance:{id:pinned.id,versionRef:pinned.versionRef}},availability:{tutor:"available"}};
const catalog={scope:{id:"",kind:"workspace",engine:"tutor"},skills:[row],draftContext:scope};
function tab(t){
  const map=new Map();
  const adapter=table=>({getItem:key=>table.get(key),setItem:(key,body)=>table.set(key,body),removeItem:key=>table.delete(key)});
  globalThis.window={sessionStorage:adapter(map),localStorage:adapter(new Map())};
  t.after(()=>delete globalThis.window);
  return map;
}

test("interrupted switches report current state without retaining consent or replaying writes",async t=>{
  const map=tab(t);
  const pkg={historyKey:"b".repeat(64),versions:[{versionRef:"v2",switchReview:"grant"}]};
  const active={name:"private",package:pkg,versionRef:"v1"};
  const marker=beginSwitch(scope,active,"v2");
  assert(marker);
  assert(!JSON.stringify([...map]).includes("grant"));
  assert(!JSON.stringify([...map]).includes("private"));
  assert.deepEqual(switchResults(scope,[active]),[]);
  const cold=await import("../lib/skill-recovery.mjs?restart");
  assert.deepEqual(cold.switchResults("d".repeat(64),[active]),[]);
  assert.deepEqual(cold.switchResults(scope,[{...active,package:{...pkg,historyKey:"c".repeat(64)}}]),[]);
  const changed={...active,versionRef:"v2"};
  assert.deepEqual(cold.switchResults(scope,[changed]),[{name:"private",version:"v2",matched:true}]);
  assert.deepEqual(cold.switchResults(scope,[changed]),[]);
  finishSwitch(marker,false);
  const before=beginSwitch(scope,active,"v2");
  const current=beginSwitch(scope,active,"v2");
  finishSwitch(before,true);
  finishSwitch(current,false);
  assert.deepEqual(switchResults(scope,[active]),[{name:"private",version:"v1",matched:false}]);
  finishSwitch(beginSwitch(scope,active,"v2"),true);
  assert.deepEqual(switchResults(scope,[changed]),[]);
  assert.equal(map.size,0);
});

test("interrupted pack selections retain exact versions and no contents or consent",t=>{
  const map=tab(t);
  const pkg={installationId:"16c0495e-d428-4cce-9f48-58ea6c52d010",revision:2,scopeRevision:0,
    origin:{skillId:"private name",versionRef:"sha256:"+"3".repeat(64)},review:"private grant"};
  const key=packageKey(pkg);
  keepPack(scope,[key]);
  assert.deepEqual(savedPack(scope),[key]);
  assert.deepEqual(savedPack("b".repeat(64)),[]);
  assert(!JSON.stringify([...map.values()]).includes("private"));
  for(const change of [{revision:3},{scopeRevision:1},{installationId:"replacement"},{origin:{versionRef:"other"}}])
    assert.notEqual(packageKey({...pkg,...change}),key);
  assert.throws(()=>keepPack(scope,[key,key]));
  assert.throws(()=>keepPack(scope,["unrecognized"]));
  assert.throws(()=>keepPack(scope,Array.from({length:9},(_,i)=>packageKey({...pkg,revision:i}))));
  const [name,body]=[...map][0], data=JSON.parse(body);
  data[0].time-=86400000;
  map.set(name,JSON.stringify(data));
  assert.deepEqual(savedPack(scope),[]);
  assert.equal(map.size,0);
  keepPack(scope,[key]); keepPack(scope,[]);
  assert.equal(map.size,0);
});

test("interrupted creation preserves fields and destinations without decisions",t=>{
  const map=tab(t);
  const values={handle:"test",instructions:"First ask.",description:"Sample",destinations:["tutor","classroom"]};
  keepCreation(scope,{...values,review:"private",confirmed:true},true);
  assert.deepEqual(savedCreation(scope),{values,installing:true});
  assert.equal(savedCreation("b".repeat(64)),null);
  assert(!JSON.stringify([...map.values()]).includes("private"));
  assert.throws(()=>keepCreation(scope,{...values,destinations:["other"]}));
  assert.deepEqual(savedCreation(scope).values,values);
  keepCreation(scope,null);
  assert.equal(savedCreation(scope),null);
  assert.equal(map.size,0);
});

test("resupplying an exact archive selects only a remaining entry and never restores consent",t=>{
  const map=tab(t);
  const archiveRef="1".repeat(64),previewRef="2".repeat(64),choice="3".repeat(64);
  const ticket={archiveRef,previewRef,paths:["private/a","private/b"],entries:[choice,"4".repeat(64)],
    token:"private",licenses:["MIT"],confirmed:true};
  keepImport(scope,ticket,"private/a");
  const saved=savedImport(scope);
  assert.deepEqual(saved,{archiveRef,previewRef,choice});
  assert.doesNotMatch(JSON.stringify([...map.values()]),/private|MIT|confirmed/);
  assert.equal(previousSelection(saved,{...ticket,previewRef:"5".repeat(64)}),"private/a");
  assert.equal(previousSelection(saved,{...ticket,archiveRef:"6".repeat(64)}),null);
  assert.equal(previousSelection(saved,{...ticket,entries:ticket.entries.slice(1),paths:["private/b"]}),null);
  assert.equal(savedImport("b".repeat(64)),null);
  keepImport(scope,null);
  assert.equal(map.size,0);
});

test("draft and import expire independently and failed edits leave the last saved work intact",t=>{
  const map=tab(t);
  const fields={handle:"earlier",instructions:"Saved",description:"Topic",destinations:[]};
  keepCreation(scope,fields);
  keepImport(scope,{archiveRef:"3".repeat(64),previewRef:"4".repeat(64),paths:[]});
  window.sessionStorage.setItem=()=>{throw new Error("storage full");};
  assert.throws(()=>keepCreation(scope,{...fields,handle:"latest"}),/storage full/);
  assert.deepEqual(savedCreation(scope).values,fields);
  const expire=name=>{
    const key="camus.skills."+name+".v1."+scope;
    const entries=JSON.parse(map.get(key));
    entries[0].time=Date.now()-86400000;
    map.set(key,JSON.stringify(entries));
  };
  expire("creation");
  assert.equal(savedCreation(scope),null);
  assert(savedImport(scope));
  expire("import");
  assert.equal(savedImport(scope),null);
  assert.equal(map.size,0);
});

test("only typed fields survive reload, independently across routes, owners and invitations",t=>{
  const map=tab(t);
  const patch={topic:"original",values:{first:"ice",second:"water"},fields:{level:"advanced"},decision:"private grant"};
  keepDraft(scope,path,offer,"one",patch);
  keepDraft(scope,path,offer,"two",{topic:"next"});
  keepDraft(scope,"/chat",offer,"three",{topic:"different chat"});
  keepDraft(scope,"/workspace",{...offer,engine:"classroom"},"four",{topic:"lesson"});
  assert.deepEqual(drafts(scope,path).map(v=>v.topic),["next","original"]);
  assert.deepEqual(drafts("b".repeat(64),path),[]);
  assert.deepEqual(drafts(scope,"/chat/elsewhere"),[]);
  assert(!JSON.stringify([...map.values()]).includes("private"));
  forgetDraft(scope,"two");
  const [saved]=drafts(scope,path);
  assert.deepEqual(saved.values,patch.values);
  assert.equal(saved.fields.level,"advanced");
  assert.deepEqual(resolveDraft(saved,scope,catalog,[offer]),{...offer,name:"Notes",handle:undefined});
  for(const options of [[],[offer,offer],[{...offer,versionRef:"new"}],[{...offer,id:"other"}],[{...offer,launcher:undefined}]]){
    assert.equal(resolveDraft(saved,scope,catalog,options),null);
  }
  assert.equal(resolveDraft(saved,scope,{...catalog,draftContext:"b".repeat(64)},[offer]),null);
  assert.equal(resolveDraft(saved,scope,{...catalog,skills:[{...row,availability:{}}]},[offer]),null);
  assert.equal(resolveDraft(saved,scope,{...catalog,skills:[row,row]},[offer]),null);
  assert.equal(drafts(scope,"/workspace")[0].topic,"lesson");
});

test("personal classroom draft resolves by native id and retains its slash handle",t=>{
  tab(t);
  const target={engine:"classroom",id:"user:sample",layer:"user",name:"sample"};
  const personal={name:"Personal",handle:"sample",targets:{classroom:target},review:"personal-instructions",
    versionRef:"original",availability:{classroom:"available"}};
  keepDraft(scope,"/workspace",{...target,versionRef:"original"},"one",{topic:"topic",expanded:true});
  const [saved]=drafts(scope,"/workspace");
  const current=resolveDraft(saved,scope,{...catalog,skills:[personal]},[]);
  assert.equal(current.name,"Personal");
  assert.equal(current.handle,"sample");
  assert.equal(resolveDraft(saved,scope,{...catalog,skills:[{...personal,versionRef:"edited"}]},[]),null);
});

test("no page replies, malformed entries, or silent eviction of earlier questions",t=>{
  const map=tab(t);
  assert.throws(()=>keepDraft(scope,path,{...offer,reply:"message"},"one",{}));
  assert.throws(()=>keepDraft(scope,path,offer,"one",{fields:{other:"not a study field"}}));
  assert.throws(()=>keepDraft(scope,path,offer,"one",{topic:"x".repeat(1501)}));
  for(let i=0;i<20;i++)keepDraft(scope,path,offer,String(i),{topic:String(i)});
  assert.throws(()=>keepDraft(scope,path,offer,"next",{topic:"new"}));
  assert.equal(drafts(scope,path).at(-1).topic,"0");
  keepDraft(scope,path,offer,"0",{topic:"edited"});
  assert.equal(drafts(scope,path)[0].topic,"edited");
  const key=[...map.keys()][0];
  const items=JSON.parse(map.get(key));
  items[0].time=0;
  items[1].values={first:[]};
  map.set(key,JSON.stringify(items));
  assert.equal(drafts(scope,path).length,18);
  assert.equal(JSON.parse(map.get(key)).length,19);
});

test("a full tab leaves the last saved fields intact and does not spill into durable storage",t=>{
  tab(t);
  keepDraft(scope,path,offer,"one",{topic:"first question"});
  const fail=()=>{throw new Error("storage unavailable");};
  window.sessionStorage.setItem=fail;
  assert.throws(()=>keepDraft(scope,path,offer,"one",{topic:"latest edit"}),/unavailable/);
  assert.equal(drafts(scope,path)[0].topic,"first question");
  assert.equal(window.localStorage.getItem("camus.skills.tab.v1."+scope),undefined);
  window.localStorage.getItem=fail;
  assert.equal(savedReview(scope,{package:{}}),null);
});

test("a fresh tab can reopen the same installed comparison without inheriting draft text",t=>{
  tab(t);
  const pkg={installationId:"installed",revision:3,scopeRevision:2,versions:[{versionRef:"v2"}]};
  const row={package:pkg,versionRef:"v1"};
  keepDraft(scope,path,offer,"one",{topic:"first question"});
  keepReview(scope,row,"v2");
  window.sessionStorage={getItem:()=>null};
  assert.deepEqual(drafts(scope,path),[]);
  assert.deepEqual(savedReview(scope,row),{target:"v2",against:""});
  assert.equal(savedReview("f".repeat(64),row),null);
  const key="camus.skills.review.v1."+scope;
  const [pointer]=JSON.parse(window.localStorage.getItem(key));
  assert.deepEqual(Object.keys(pointer).sort(),
    ["against","installationId","revision","scopeRevision","target","time","versionRef"]);
  window.localStorage.setItem(key,JSON.stringify([{...pointer,time:1}]));
  assert.equal(savedReview(scope,row),null);
  assert.equal(window.localStorage.getItem(key),undefined);
});

test("review stores only compatible references and never restores a confirmation",t=>{
  const map=tab(t);
  const pkg={skillId:"sample",installationId:"installed",revision:3,scopeRevision:2,
    versions:[{versionRef:"v2"},{versionRef:"v3"}],body:"private contents"};
  const active={package:pkg,versionRef:"v1"};
  keepReview(scope,active,"v3","v2");
  assert.deepEqual(savedReview(scope,active),{target:"v3",against:"v2"});
  assert.equal(map.size,0);
  const raw=window.localStorage.getItem("camus.skills.review.v1."+scope);
  assert(!raw.includes("private") && !raw.includes("sample"));
  for(const patch of [{installationId:"another"},{revision:4},{scopeRevision:3},
    {versions:pkg.versions.slice(1)},{versions:pkg.versions.slice(0,1)}])
    assert.equal(savedReview(scope,{...active,package:{...pkg,...patch}}),null);
  assert.equal(savedReview(scope,{...active,versionRef:"v2"}),null);
  const first=savedReview(scope,active);
  keepReview(scope,active,"v2");
  keepReview(scope,active,null,"",first);
  assert.deepEqual(savedReview(scope,active),{target:"v2",against:""});
  keepReview(scope,active,null,"",savedReview(scope,active));
  assert.equal(savedReview(scope,active),null);
});
