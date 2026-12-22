import test from "node:test";
import assert from "node:assert/strict";
import {describeSkill,matchesSkill} from "../lib/skill-discovery.mjs";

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
