import test from "node:test";
import assert from "node:assert/strict";
import {copyPairs,describeSkill,matchesSkill,draftChoice,withRuntime} from "../lib/skill-discovery.mjs";

test("drafts use the current destination's exact activation and actions",()=>{
  const guidance={id:"alias",versionRef:"v1",launcher:{commands:[{name:"review"},{name:"quiz"}]}};
  const row=Object.freeze({availability:{tutor:"available",classroom:"available"},package:{guidance}});
  const chat={...guidance,launcher:{commands:[{name:"review"}]}};
  const classroom={...guidance,launcher:{commands:[{name:"quiz"}]}};
  assert.equal(draftChoice(row,"tutor","review",[chat]).launcher,chat.launcher);
  assert.equal(draftChoice(row,"classroom","review",[classroom]),null);
  for(const current of [[],[chat,chat],[{...chat,id:"other"}],[{...chat,versionRef:"v2"}]])
    assert.equal(draftChoice(row,"tutor","review",current),null);
  const offline=withRuntime(row,"runtime");
  assert.equal(draftChoice(offline,"classroom","quiz",[classroom]),null);
  assert.equal(draftChoice(offline,"tutor","review",[chat]).id,"alias");
  assert.equal(offline.destinationIssues.classroom,"runtime");
  assert.equal(withRuntime(row,"ready"),row);
  assert.equal(draftChoice(row,"classroom","quiz",[classroom]).layer,"package");
  const personal={availability:row.availability,targets:{tutor:{engine:"tutor",id:"original",layer:"account"}},
    versionRef:"v1",review:"personal-instructions"};
  assert.equal(draftChoice(personal,"tutor","",[]).id,"original");
  assert.equal(draftChoice(personal,"tutor","quiz",[]),null);
  assert.equal(draftChoice(personal,"classroom","",[]),null);
  const linked={...personal,targets:{...personal.targets,classroom:{engine:"classroom",id:"other",layer:"user"}},
    availability:{tutor:"workspace-disabled",classroom:"available"}};
  assert.equal(draftChoice(linked,"tutor","",[]),null);
  assert.equal(draftChoice(linked,"classroom","",[]).id,"other");
  assert.equal(draftChoice(withRuntime(linked,"runtime"),"classroom","",[]),null);
});

test("search a reviewed package by command name, label and flag",()=>{
  const launcher={commands:[{name:"compare",label:"Compare books",fields:[{name:"other",label:"Second source"}]}]};
  const skill=describeSkill({name:"Methods",origin:"installed",package:{guidance:{launcher}}});
  assert(matchesSkill(skill,{query:"/compare books --other source"}));
  assert(!matchesSkill(skill,{query:"/review"}));
});

test("only unambiguous available personal copies with the same handle can be compared",()=>{
  const a={id:"a",origin:"tutor",canReviewCopy:true,native:{id:"method",layer:"account"},availability:{tutor:"available"}};
  const b={id:"b",origin:"classroom",canReviewCopy:true,native:{id:"usk_1",layer:"user"},handle:"method",availability:{classroom:"available"}};
  const pair=copyPairs([a,b]);
  assert.equal(pair.get("a"),b);
  assert.equal(pair.get("b"),a);
  for(const rows of [[a,b,{...b,id:"c"}],[a,{...b,handle:"other"}],[a,{...b,targets:{}}],[a,{...b,canReviewCopy:false}],
    [{...a,availability:{tutor:"workspace-disabled"}},b],[{...a,native:{...a.native,layer:"admin"}},b]]){
    assert.equal(copyPairs(rows).size,0);
  }
});

test("Source, purpose and destination intersect without changing the engine inventory",()=>{
  const original=Object.freeze({name:"book_study",origin:"installed",licenseIds:["MIT"],versionRef:"sha256:0123",
    package:{origin:{remote:true},sourceLabel:"github.com/example/library",guidance:{id:"reviewed"}},
    availability:{tutor:"available"}});
  const skill=describeSkill(original);
  assert(matchesSkill(skill,{target:"tutor",purpose:"Study",source:"github",query:"library MIT 0123"}));
  assert(matchesSkill(skill,{target:"installed",purpose:"Reading"}));
  assert(!matchesSkill(skill,{target:"classroom"}));
  assert(!matchesSkill(skill,{source:"personal"}));
  assert(!matchesSkill(skill,{query:"missing"}));
  assert(!matchesSkill(describeSkill({...original,availability:{}}),{target:"tutor"}));
  assert(matchesSkill(describeSkill({...original,package:{origin:{remote:false}}}),{source:"local"}));
});

test("Built-in, shared, workspace and paired skills stay distinct",()=>{
  for(const layer of ["builtin","admin","workspace"]){
    const row=describeSkill({name:"PDF",native:{engine:"tutor",layer},availability:{tutor:"workspace-disabled"}});
    assert(matchesSkill(row,{target:"tutor",source:layer,purpose:"Reading",query:"ＰＤＦ"}));
    assert(!matchesSkill(row,{target:"installed"}));
  }
  const both=describeSkill({name:"讲解课件",targets:{tutor:{},classroom:{}}});
  assert(matchesSkill(both,{source:"personal",target:"tutor",purpose:"Explain"}));
  assert(matchesSkill(both,{source:"personal",target:"classroom",purpose:"Classroom"}));
  assert(matchesSkill(describeSkill({name:"Custom"}),{purpose:"Other"}));
  assert(!matchesSkill(describeSkill({name:"docx",description:"Edit Word files. Not for PDF."}),{purpose:"Reading"}));
  const starter=describeSkill({origin:"installed",native:{engine:"tutor",layer:"account"}});
  assert(matchesSkill(starter,{target:"tutor"}));
  assert(matchesSkill(starter,{target:"installed"}));
  assert(!matchesSkill(starter,{source:"personal"}));
});
