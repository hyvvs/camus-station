import test from "node:test";
import assert from "node:assert/strict";
import { backgroundMime, backgroundLimits } from "../lib/background-file.mjs";
test("local wallpaper type comes from supported bytes rather than OS MIME metadata",()=>{
 const images=[["image/png",[137,80,78,71,13,10,26,10]],["image/jpeg",[255,216,255]],["image/webp",[82,73,70,70,8,0,0,0,87,69,66,80]]];
 for(const [mime,bytes] of images){assert.equal(backgroundMime(Uint8Array.from(bytes).buffer),mime);for(let n=0;n<bytes.length;n++)assert.equal(backgroundMime(Uint8Array.from(bytes.slice(0,n)).buffer),null);}
 for(const content of ["<svg></svg>","<html></html>","GIF89a", "RIFF0000WAVE",""])assert.equal(backgroundMime(new TextEncoder().encode(content).buffer),null);
});

test("original-image allowances adapt to workspace resources and client memory",()=>{
 assert.deepEqual(backgroundLimits({},8),{maxBytes:128*1024*1024,maxPixels:256000000,maxSide:32768});
 assert.equal(backgroundLimits({},2).maxBytes,32*1024*1024);assert.equal(backgroundLimits({},2).maxPixels,64000000);
 assert.equal(backgroundLimits({maxBytes:24*1024*1024},8).maxBytes,24*1024*1024);assert.equal(backgroundLimits({maxBytes:0},8).maxBytes,0);
 assert.equal(backgroundLimits({maxPixels:50000000,maxSide:20000},8).maxPixels,50000000);assert.equal(backgroundLimits({maxSide:20000},8).maxSide,20000);
 assert.equal(backgroundLimits({},undefined).maxPixels,128000000);
});
