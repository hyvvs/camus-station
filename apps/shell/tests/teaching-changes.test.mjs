import test from "node:test";
import assert from "node:assert/strict";
import {watchTeaching} from "../lib/teaching-fields.mjs";

test("teaching screens share a visible metadata check and ignore late answers", async t=>{
  const timers = new Set(), calls = [], notifications = [];
  const original = {window:globalThis.window, document:globalThis.document};
  const page = Object.assign(new EventTarget(), {hidden:false});
  Object.assign(globalThis, {document:page, window:new EventTarget()});
  t.after(()=>Object.assign(globalThis, original));
  t.mock.method(globalThis, "setInterval", fn=>{timers.add(fn);return fn;});
  t.mock.method(globalThis, "clearInterval", fn=>timers.delete(fn));
  let answer = async ()=>Response.json({changeId:"initial"});
  t.mock.method(globalThis, "fetch", async (url, opts)=>{
    if (url==="/gateway/auth/mode") return Response.json({mode:"account"});
    if (url==="/gateway/auth/csrf") return Response.json({csrfToken:"fixture"});
    calls.push([url, opts.body]);
    return answer(opts.signal);
  });
  const listen = id=>watchTeaching("initial", available=>notifications.push([id,available]));
  assert.equal(watchTeaching(undefined, ()=>assert.fail()), undefined);
  const a=listen("profile"), b=listen("exercise");
  assert.equal(timers.size,1);
  const [poll]=timers;
  page.hidden = true;
  await poll();
  assert.deepEqual(calls,[]);
  page.hidden = false;
  await Promise.all([poll(), poll()]);
  assert.deepEqual(calls,[["/gateway/study-context/teaching/changes","{}"]]);
  assert.deepEqual(notifications,[]);

  let finish;
  answer = ()=>new Promise(resolve=>{finish=resolve;});
  const first=poll();
  await new Promise(resolve=>setImmediate(resolve));
  a();
  const c=listen("new");
  finish(Response.json({changeId:"changed"}));
  await first;
  assert.deepEqual(notifications,[["exercise",true]]);
  answer=async ()=>{throw Error("offline");};
  await poll();
  assert.deepEqual(notifications.slice(1),[["exercise",false],["new",false]]);

  let signal;
  answer=s=>new Promise(resolve=>{signal=s;finish=resolve;});
  const last=poll();
  await new Promise(resolve=>setImmediate(resolve));
  b();c();
  assert(signal.aborted);
  assert.equal(timers.size,0);
  finish(Response.json({changeId:"late"}));
  await last;
  assert.equal(notifications.length,3);
  assert.equal(calls.length,4);
});
