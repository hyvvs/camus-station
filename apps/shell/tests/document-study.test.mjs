import test from "node:test";
import assert from "node:assert/strict";
import {knowledgeBases,knowledgeFiles,organizeSources,sourceCollections,sourceMatches,pdfOption,originalHref,evidenceOptions,documentSession,searchTogether,verifyPair,evidenceHref,fileOption,cueTime,cueDescription,readingOption} from "../lib/document-study.mjs";
import {nativePointer} from "../continuous/shared-context.mjs";

test("Knowledge bases resolve on demand and open the exact nested original in scope",async t=>{
  const scope="r & d";
  const chosen="workspace:r:kb:science";
  const visits=[];
  t.mock.method(globalThis,"fetch",async (path,options)=>{
    if(path==="/gateway/auth/mode") return Response.json({mode:"account"});
    if(path==="/gateway/auth/csrf") return Response.json({csrfToken:"fixture"});
    visits.push(path);
    if(path==="/native/tutor/api/knowledge-bases?dt_workspace=r%20%26%20d") return Response.json([
      {id:chosen,name:"Science",available:true},{id:"admin:kb:science",name:"Science",available:true},
      {id:"missing",name:"Deleted",available:false}]);
    assert.equal(path,"/gateway/study-context/materials/library/knowledge");
    assert.equal(options.method,"POST");
    const {context,selection}=JSON.parse(options.body);
    assert.deepEqual(context,nativePointer("/",scope));
    assert.deepEqual(selection.references,[{reference:{engine:"tutor",kind:"knowledge-base",id:chosen},
      workspace:context.reference}]);
    return Response.json({files:[{id:"a",name:"Folder 1/#Book.pdf"},{id:"b",name:"Notes.txt"},
      {id:"c",name:"lecture.mp4"},{id:"d",name:"database.sqlite"}]});
  });
  const bases=await knowledgeBases(scope);
  assert.equal(visits.length,1);
  assert.deepEqual(bases.rows.map(r=>r.name),["Science (2)","Science (1)"]);
  const rows=await knowledgeFiles(scope,bases.rows[0],[".txt",".mp4"]);
  assert.deepEqual(rows.map(row=>row.pointer.reference.kind),["knowledge-document","knowledge-document"]);
  const root="/native/tutor/api/knowledge-bases/workspace%3Ar%3Akb%3Ascience/files/";
  assert.equal(evidenceHref(rows[0],{page:48}),root+"Folder%201/%23Book.pdf?dt_workspace=r%20%26%20d#page=48");
  assert.equal(evidenceHref(rows[1],{page:1}),root+"Notes.txt?dt_workspace=r%20%26%20d");
  assert.equal(evidenceHref({...rows[0],name:"../Book.pdf"},{page:1}),null);
  assert.equal(sourceMatches(rows,"Science Notes","","").length,1);
});

test("identical names from Library, Reading and Classroom retain distinct return paths",()=>{
  const file=pdfOption({id:"123",filename:"Study.pdf"},"Research & theory");
  const lesson=pdfOption({kind:"source",materialId:"123",originalName:"Study.pdf"},"",true);
  assert.notEqual(file.key,lesson.key);
  assert.equal(originalHref(file.pointer,15),"/native/tutor/files/library/123/download?dt_workspace=Research%20%26%20theory#page=15");
  assert.equal(originalHref(lesson.pointer,3),"/api/materials/123/original#page=3");
  const reading=structuredClone(file.pointer);
  reading.reference.kind="reading-material";
  assert.equal(originalHref(reading,7),"/native/tutor/api/reading/materials/123/raw?dt_workspace=Research%20%26%20theory#page=7");
  reading.reference.id="../other";
  assert.equal(originalHref(reading,7),null);
  assert.equal(pdfOption({kind:"image",materialId:"123",originalName:"Study.pdf"},"",true),null);
  assert.equal(pdfOption({id:"456",filename:"Study.docx"},""),null);
});

test("native groups filter authorized items only and never grant or remove a document",async t=>{
  const reading={key:"reading-1",name:"Light",pointer:{reference:{kind:"reading-material",id:"1"}}};
  const lesson={key:"lesson-1",name:"Light",type:"lesson",folderId:"f",pointer:{reference:{kind:"stage",id:"1"}}};
  const file=pdfOption({kind:"source",materialId:"1",originalName:"Light.pdf"},"",true);
  const items=[reading,lesson,file];
  const before=structuredClone(items);
  let filed=true;
  const requests=[];
  t.mock.method(globalThis,"fetch",async (path,options)=>{
    assert.equal(options.cache,"no-store");
    requests.push(path);
    if (path==="/api/folders") return Response.json({folders:[{id:"f",name:"Optics"}]});
    if (path.startsWith("/api/materials/library")) {
      return Response.json(path.includes("before=cursor%2B1")?
        {materials:[{materialId:"1",folderId:"f",folderName:"Optics"}]}:
        {materials:[{materialId:"other",folderName:"Private",folderId:"secret"}],nextBefore:"cursor+1"});
    }
    assert.equal(path,"/native/tutor/api/reading/workspaces?dt_workspace=A%26B");
    const tabs=[{material:{material_id:"1"}}];
    return Response.json({workspaces:filed?[
      {workspace_id:"f",title:"Optics",tabs},{workspace_id:"g",title:"Motion",tabs},
      {workspace_id:"other",title:"Private",tabs:[{material:{material_id:"other"}}]}]:[]});
  });
  const result=await sourceCollections(items,"A&B");
  assert.equal(result.partial,false);
  assert.deepEqual(items,before);
  assert.equal(requests.length,4);
  assert.equal(sourceMatches(result.rows,"optics light","").length,3);
  assert.deepEqual(sourceMatches(result.rows,"","Reading-f").map(r=>r.key),["reading-1"]);
  assert.deepEqual(sourceMatches(result.rows,"","Files-f").map(r=>r.key),["classroom-1"]);
  assert.deepEqual(sourceMatches(result.rows,"","Lessons-f").map(r=>r.key),["lesson-1"]);
  assert.deepEqual(sourceMatches(result.rows,"motion","","reading-1"),[]);
  assert.equal(JSON.stringify(result).includes("Private"),false);
  filed=false;
  const moved=await sourceCollections(items,"A&B");
  assert.deepEqual(sourceMatches(moved.rows,"","Reading-f"),[]);
  assert.deepEqual(moved.rows.map(r=>r.pointer),before.map(r=>r.pointer));
});

test("same-title collections keep distinct labels and renamed files match either title",()=>{
  const file=pdfOption({kind:"source",materialId:"1",originalName:"Old.pdf"},"",true);
  const items=[file,{key:"reading-2",name:"Intro"}];
  const groups=["west","east","other"].map(workspace_id=>({workspace_id,title:"Light",
    tabs:[{material:{material_id:workspace_id==="other"?"3":"2"}}]}));
  for (const workspaces of [groups,[...groups].reverse()]) {
    const rows=organizeSources(items,{workspaces},null,[{materialId:"1",name:"Renamed file"}]);
    assert.deepEqual(Object.fromEntries(rows[1].collections.map(c=>[c.key,c.label])),
      {"Reading-east":"Light (1)","Reading-west":"Light (2)"});
    for (const title of ["Old.pdf","renamed"]) {
      const match=sourceMatches(rows,title,"");
      assert.deepEqual(match.map(row=>row.name),["Renamed file"]);
      assert.deepEqual(match[0].pointer,file.pointer);
    }
  }
});

test("an unavailable collection catalogue preserves originals and stops repeated cursors",async t=>{
  const file=pdfOption({kind:"source",materialId:"1",originalName:"Light.pdf"},"",true);
  const fetch=t.mock.method(globalThis,"fetch",async()=>Response.json({materials:[{materialId:"x"}],nextBefore:"loop"}));
  const result=await sourceCollections([file],"");
  assert.equal(fetch.mock.callCount(),2);
  assert.equal(result.partial,true);
  assert.deepEqual(result.rows[0].pointer,file.pointer);
});

test("reopening a quotation preserves page limits without passing paths or unrelated content",()=>{
  const fields={first:101,last:140,page:124,start:88,quote:"line",citationId:"quote-id"};
  assert.deepEqual(evidenceOptions({...fields,session:"stale",path:"other",sha256:"x"}),fields);
});


test("caption sources identify real cues and only local recordings seek",()=>{
  const item=extractor=>readingOption({material_id:"talk",render_mode:"video",unit_count:2,extractor},"A&B");
  const recording=item("configured-stt");
  const cue={cue:"transcript",label:"62:03",startSeconds:3723.125};
  const link=location=>evidenceHref(recording,{location});
  const base="/native/tutor/api/reading/materials/talk/raw?dt_workspace=A%26B";
  assert.equal(link(cue),base+"#t=3723.125");
  assert.equal(cueDescription(cue),"Transcribed audio · 62:03.125");
  assert.equal(cueTime({startSeconds:0}),"0:00");
  assert.equal(link({...cue,startSeconds:0.000001}),base+"#t=0.000001");
  assert.equal(cueDescription({...cue,endSeconds:3725}),"Transcribed audio · 62:03.125 to 62:05");
  assert.equal(cueDescription({...cue,endSeconds:1}),cueDescription(cue));
  assert.equal(link({label:"1:11"}),base+"#t=71");
  for (const bad of [{label:"1:73"},{startSeconds:-1},{startSeconds:Infinity},{label:"2"}])
    assert.equal(link(bad),base);
  for (const source of ["youtube-captions","bilibili-subtitles"]) {
    assert.equal(item(source).captions,true);
    assert.equal(evidenceHref(item(source),{location:cue}),null);
  }
  assert.equal(item("bilibili-chapters-only").markers,true);
  assert.match(cueDescription({cue:"marker"}),/No spoken transcript/);
  assert.ok(item("media-no-speech").unavailable);
  assert.equal(cueDescription({cue:"captions"}),"Captions · No timestamp");
});

test("existing documents retain original grants and media never starts a transcription",()=>{
  const doc=fileOption({filename:"lab.DOCX",id:"a"},"course",false,[".docx"]);
  assert.equal(evidenceHref(doc,{}),"/native/tutor/files/library/a/download?dt_workspace=course");
  const source=fileOption({originalName:"lab.txt",materialId:"a",kind:"source"},"",true,[".txt"]);
  assert.equal(evidenceHref(source,{}),"/api/materials/a/original");
  assert.notEqual(doc.key,source.key);
  assert.equal(fileOption({filename:"talk.mp3",id:"b"},"",false,[".mp3"]),null);
  const book={pointer:{reference:{kind:"book",id:"b"},workspace:{id:"A & B"}}};
  assert.equal(evidenceHref(book,{location:{pageId:"pg1"}}),"/learning/books/b/pages/pg1?dt_workspace=A%20%26%20B");
  assert.equal(evidenceHref(book,{location:{pageId:"../outside"}}),null);
});

test("comparison preserves independent ranges and withholds the pair after a grant change",async()=>{
  let revoked=false;
  const calls=[];
  const sides=["left","right"].map((key,i)=>({
    item:{key},sha256:key,range:{first:3+i,last:5+i},semantic:{profile:"model-"+i},
    run:async(action,args)=>{
      if (action==="status") {
        if (revoked && i===1) throw new Error("grant revoked");
        return {revision:3,sha256:key};
      }
      calls.push([action,args]);
      return {hits:[key]};
    }
  }));
  const results=await searchTogether(sides,"topic",true,()=>true);
  assert.deepEqual(results.map(r=>r.hits[0]),["left","right"]);
  assert.deepEqual(calls.map(([action,args])=>[action,args.first,args.last,args.profile]),
    [["semantic",3,5,"model-0"],["semantic",4,6,"model-1"]]);
  await assert.rejects(searchTogether([sides[0],sides[0]],"topic",false,()=>true),/different/);
  const run=sides[0].run;
  sides[0].run=(action,args)=>{
    const value=run(action,args);
    if (action==="search") revoked=true;
    return value;
  };
  await assert.rejects(searchTogether(sides,"topic",false,()=>true),/grant revoked/);
});

test("pair verification requires both current editions, exact offsets and continuing access", async()=>{
  const results=["notes","lesson"].map((key,i)=>({
    sourceId:key, versionId:"edition"+i, revision:2, sha256:key,
    hits:[{first:1,last:3,page:1+i,start:1,end:6,quote:"prism",citationId:"citation-"+key}]
  }));
  const chosen=results.map(r=>r.hits[0]);
  let fault="";let verified=false;
  const scopes=results.map(({sourceId:key,sha256,versionId,revision},i)=>({
    item:{key},sha256,range:{first:1,last:3},
    run:async(action,args)=>{
      if (action==="status") {
        if (fault==="revoked" && i===1 && verified) throw new Error("Access revoked");
        return {revision,sha256};
      }
      if (action==="search") return results[i];
      assert.equal(action,"verify");
      assert.equal(args.citationId,chosen[i].citationId);
      verified=true;
      return {page:i+1,sourceId:key,versionId:i && fault==="edition"?"other":versionId,
        revision,sha256,citation:chosen[i],text:i && fault==="offset"?"prism":"🌈prism!"};
    }
  }));
  const run=()=>verifyPair(scopes,results,chosen,()=>true);
  assert.deepEqual((await run()).map(row=>row.citation),chosen);
  assert.equal((await run())[0].text,undefined);
  for(fault of ["edition","offset","revoked"]) {
    verified=false;
    await assert.rejects(run(),/changed|revoked/);
  }
  fault="";
  await assert.rejects(verifyPair(scopes,results,chosen.slice().reverse(),()=>true),/changed/);
  await assert.rejects(verifyPair(scopes,results,chosen,()=>false),/changed/);
  assert.deepEqual(await searchTogether(scopes,' "prism" ',true,()=>true),results);
});

test("a missing or different workspace refuses before any document dispatch",async()=>{
  for (const snapshot of [null,{selection:nativePointer("/chat/example","other"),revision:17}]) {
    const client={load:async()=>snapshot,select:async()=>assert.fail("no change expected")};
    await assert.rejects(documentSession(client,"",{},()=>true),/workspace/);
  }
});
