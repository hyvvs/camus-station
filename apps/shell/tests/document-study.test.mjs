import test from "node:test";
import assert from "node:assert/strict";
import {pdfOption,originalHref,evidenceOptions,documentSession} from "../lib/document-study.mjs";
import {nativePointer} from "../continuous/shared-context.mjs";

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

test("reopening a quotation preserves page limits without passing paths or unrelated content",()=>{
  const fields={first:101,last:140,page:124,start:88,quote:"line",citationId:"quote-id"};
  assert.deepEqual(evidenceOptions({...fields,session:"stale",path:"other",sha256:"x"}),fields);
});

test("a missing or different workspace refuses before any document dispatch",async()=>{
  for (const snapshot of [null,{selection:nativePointer("/chat/example","other"),revision:17}]) {
    const client={load:async()=>snapshot,select:async()=>assert.fail("no change expected")};
    await assert.rejects(documentSession(client,"",{},()=>true),/workspace/);
  }
});
