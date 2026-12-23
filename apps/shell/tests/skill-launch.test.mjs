import test from "node:test";
import assert from "node:assert/strict";
import {commandExample,commandPrompt,commandSuggestions,pickerActions,studyPrompt} from "../lib/skill-launch.mjs";

test("picker searches keep identical commands scoped to their respective packages",()=>{
  const launcher={commands:[{name:"book:check_notes",label:"Compare notes"},{name:"review",label:"Review chapter"}]};
  const choices=["a","b"].map(id=>({id,launcher}));
  for(const query of ["/book/check","CHECK_NOTES","compare notes","book:check_"]){
    const hits=pickerActions(choices,query);
    assert.deepEqual(hits.map(hit=>[hit.row.id,hit.action.name]),[["a","book:check_notes"],["b","book:check_notes"]]);
  }
  for(const query of ["/","", "nonsense","/review --help"])assert.deepEqual(pickerActions(choices,query),[]);
});

test("package actions preserve quoted topics, flags and escaped quotes as inert draft text",()=>{
  const item={name:"compare",label:"Compare",fields:[
    {name:"title",label:"Book",type:"text",required:true},
    {name:"focus",type:"choice",options:['A "short" -- reading',"Long"],label:"Focus"}
  ]};
  const form={commands:[item]};
  const values={title:"Book --two",focus:item.fields[1].options[0]};
  assert.deepEqual(commandPrompt('/compare "1 -- 2" --title="Book --two" --focus "A \\"short\\" -- reading"',form),
    commandPrompt("1 -- 2",form,"compare",values));
  assert.deepEqual(commandPrompt(commandExample(item),form),commandPrompt("",form,"compare",{...values,title:"…"}));
  for(const raw of ['/compare --title "unclosed','/compare --title "A"tail','/compare --title --focus Long',
    '/compare --title "A" --title B','/compare --title "A /other"','/compare --title A\nB',
    '/compare --title A --focus ""','/compare --title '+ "a".repeat(1500)]){
    assert.ok(commandPrompt(raw,form).error,raw);
  }
});

test("plain Markdown templates use literal positional and whole-question substitutions",()=>{
  const fields=["arg1","arg2"].map(name=>({name,label:name,type:"text",required:true}));
  const launcher={commands:[
    {name:"compare",fields,template:"Contrast $1 with $2. Return to $1."},
    {name:"coach",fields:[],template:"Explain $ARGUMENTS."},
    {name:"start",fields:[],template:"Ask a question."}
  ]};
  const form=commandPrompt("",launcher,"compare",{arg1:"A $2",arg2:"a second"});
  assert.equal(form.text,"Contrast A $2 with a second. Return to A $2.");
  assert.deepEqual(commandPrompt('/compare "A $2" "a second"',launcher),form);
  assert.deepEqual(commandPrompt('/compare --arg1 "A $2" --arg2="a second"',launcher),form);
  assert.equal(commandPrompt('/coach My book',launcher).text,"Explain My book.");
  assert.equal(commandPrompt('/start',launcher).text,"Ask a question.");
  for(const raw of ["/coach","/compare A","/compare A B C","/compare A @other",
    "/compare A /other",'/compare "first"tail B',"/compare A --other B",'/compare "" B']){
    assert.ok(commandPrompt(raw,launcher).error,raw);
  }
});

test("named Markdown fields, flags, quoted positions and suggestions agree",()=>{
  const fields=["topic","second_book"].map(name=>({name,label:name,type:"text",required:true}));
  const item={name:"compare",fields,template:"Read $1.\nCompare $2 with $1."};
  const launcher={commands:[item,{name:"quiz",fields:[]}]};
  const expected=commandPrompt("",launcher,"compare",{topic:"Ada's work",second_book:"Study notes"});
  assert.equal(expected.text,"Read Ada's work.\nCompare Study notes with Ada's work.");
  assert.deepEqual(commandPrompt(`/compare "Ada's work" 'Study notes'`,launcher),expected);
  assert.deepEqual(commandPrompt("/compare --second_book 'Study notes' --topic Ada's work",launcher),expected);
  assert.ok(commandPrompt("/compare 'incomplete value",launcher).error);
  assert.deepEqual(commandSuggestions("/co",launcher),[item]);
  assert.equal(commandSuggestions("/",launcher).length,2);
  assert.deepEqual(commandSuggestions("/compare topic",launcher),[]);
  assert.ok(commandPrompt("/",launcher).error);
});

test("pinned skill form and typed arguments are identical draft text",()=>{
  const launcher={"commands":[{"name":"review","label":"Review chapter","fields":[{"name":"chapter","label":"Chapter","type":"number","required":true},{"name":"focus","label":"Focus","type":"choice","options":["Practice","Review"]}]}]};
  const form=commandPrompt("Ice",launcher,"review",{chapter:"3",focus:"Review"});
  assert.equal(form.text,"Review chapter (review)\nIce\nChapter: 3\nFocus: Review");
  assert.deepEqual(commandPrompt("/review Ice --focus Review --chapter 3",launcher),form);
  assert.equal(commandPrompt("Ice",launcher),null);
  for(const raw of ["/other","/review","/review --chapter -1","/review --chapter 1 --chapter 2",
     "/review --chapter 1 --focus Other","/review --chapter 1 --url test","/review @bot --chapter 3"]){
    assert.ok(commandPrompt(raw,launcher).error,raw);
  }
});
test("grouped commands accept an explicit prefix, mixed inputs and read-only help",()=>{
  const fields=["topic","source_book"].map(name=>({name,label:name,type:"text",required:true}));
  const item={name:"lesson:check_notes",fields,template:"Read $1 with $2."};
  const form={commands:[item,{...item,name:"essay:check_notes"}]};
  const result=commandPrompt("",form,item.name,{topic:"First topic",source_book:"Example book"});
  assert.deepEqual(commandPrompt('/lesson:check_notes "First topic" --source_book Example book',form),result);
  assert.deepEqual(commandPrompt('/lesson/check_notes "First topic" --source_book="Example book"',form),result);
  assert.deepEqual(commandSuggestions("/lesson/che",form),[item]);
  assert.deepEqual(commandSuggestions("/essay:",form),[form.commands[1]]);
  for(const flag of ["-h","--help"]){
    const help=commandPrompt("/lesson:check_notes "+flag,form);
    assert.equal(help.help,item);
    assert.equal(help.text,"");
    assert.ok(help.error);
  }
  for(const raw of ["/check_notes A B","/lesson/check_notes A --topic B","/lesson:check_notes A --unknown B",
    "/lesson:check_notes A --source_book","/lesson:check_notes A --source_book B --source_book C"]){
    assert.ok(commandPrompt(raw,form).error,raw);
  }
});

test("plain draft requests stay optional and unchanged",()=>{
  for(const text of ["","Ice and water","A/B","Long -- note","¿Qué pasa?"])
    assert.equal(studyPrompt(text).text,text);
});
test("form and typed options produce identical plain guidance",()=>{
  assert.deepEqual(studyPrompt('Ice --mode compare --with "liquid water" --level=beginner --format table'),
    studyPrompt("Ice",{mode:"compare",with:"liquid water",level:"beginner",format:"table"}));
  assert.equal(studyPrompt("Ice --mode quiz --count 10").text,"Ice\nActivity: Quiz\nQuestions: 10");
});
test("reject ambiguous, oversized and misrouted launches",()=>{
  for(const value of ["A --mode compare","A --mode compare --with /other","A --count 1",
    "A --mode quiz --count 11","A --mode practice --count 0","A --mode quiz --mode practice",
    "A --mode constructor","A --unknown yes","--mode quiz","A --with ice","A --mode /mode",
    "A --mode compare --with @agent","A\nB","A @bot","A"+"a".repeat(1500)]){
    assert.ok(studyPrompt(value).error,value);
  }
  assert.ok(studyPrompt("A --mode quiz",{level:"advanced"}).error);
  assert.ok(studyPrompt("A",{mode:"compare",with:"a".repeat(251)}).error);
});
