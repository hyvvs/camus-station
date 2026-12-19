import test from 'node:test';
import assert from 'node:assert/strict';
import {reserveSettingsConnection} from '../lib/settings-connection.mjs';

const origin='http://shell.localhost:8081';
const stream=origin+'/native/tutor/api/calendar/stream?dt_workspace=one';

function fixture(protocol='http/1.1') {
  const sources=[], requests=[], timers=new Map();
  let nextId=0;
  class Source extends EventTarget {
    static OPEN=1;
    static CONNECTING=0;
    #state=1;
    constructor(url,options){
      super();
      this.url=url;
      this.withCredentials=options?.withCredentials;
      sources.push(this);
    }
    get readyState(){return this.#state;}
    close(){this.#state=2;}
  }
  const browser={
    location:new URL(origin+'/chat'),
    performance:{getEntriesByType:()=>[{nextHopProtocol:protocol}]},
    EventSource:Source,
    fetch(input,init){
      return new Promise((resolve,reject)=>requests.push({input,init,resolve,reject}));
    },
    setTimeout:fn=>{timers.set(++nextId,fn);return nextId;},
    clearTimeout:id=>timers.delete(id),
  };
  reserveSettingsConnection(browser);
  return {browser,Source,sources,requests,tick(){
    for(const [id,fn] of [...timers])if(timers.delete(id))fn();
  }};
}

test('a waiting save releases the calendar only, preserving the original write and subscription',async()=>{
  const {browser,sources,requests,tick}=fixture();
  const calendar=new browser.EventSource(stream,{withCredentials:true});
  const board=new browser.EventSource('/native/tutor/api/task-board/events');
  const revisions=[];
  calendar.addEventListener('message',e=>revisions.push(e.lastEventId));
  browser.fetch('/api/generate/video');
  const options={method:'PUT',body:'synthetic'};
  const write=browser.fetch('/api/model-config',options);
  tick();
  assert.equal(calendar.readyState,0);
  assert.equal(board.readyState,1);
  assert.equal(requests[1].init,options);
  requests[1].resolve('saved');
  assert.equal(await write,'saved');
  tick();
  assert.equal(requests.length,2);
  assert.equal(sources[2].url,stream);
  assert.equal(sources[2].withCredentials,true);
  sources[2].onmessage(new MessageEvent('message',{lastEventId:'9'}));
  assert.deepEqual(revisions,['9']);
  browser.fetch(new Request(origin+'/gateway/auth/csrf'));
  tick();
  assert.equal(sources[2].readyState,2);
  tick();
  sources[2].onmessage(new MessageEvent('message',{lastEventId:'10'}));
  sources[3].onmessage(new MessageEvent('message',{lastEventId:'11'}));
  assert.deepEqual(revisions,['9','11']);
  calendar.close();
  assert.equal(sources[3].readyState,2);
  assert.equal(calendar.readyState,2);
});

test('native teardown while yielding never reopens a previous workspace',()=>{
  const {browser,sources,tick}=fixture();
  const calendar=new browser.EventSource(stream);
  browser.fetch('/api/transcription');
  browser.fetch('/native/tutor/api/settings/catalog?dt_workspace=one');
  tick();
  calendar.close();
  tick();
  assert.equal(sources.length,1);
  assert.equal(calendar.readyState,2);
});

test('fast and aborted saves, external requests and settled jobs leave the feed alone',async()=>{
  const {browser,sources,requests,tick}=fixture();
  const calendar=new browser.EventSource(stream);
  browser.fetch('/api/model-config');
  tick();
  const media=browser.fetch('/api/generate/tts');
  const fast=browser.fetch('/gateway/connections');
  requests[2].resolve('ok');
  await fast;
  const aborted=browser.fetch('/api/model-config');
  requests[3].reject(new Error('aborted'));
  await assert.rejects(aborted,/aborted/);
  browser.fetch('https://elsewhere.invalid/api/model-config');
  browser.fetch('/api/model-config-ignored');
  tick();
  browser.fetch('/gateway/settings/apply');
  requests[1].resolve('complete');
  await media;
  tick();
  assert.equal(calendar.readyState,1);
  assert.equal(sources.length,1);
});

test('multiplexed connections retain the native browser APIs',()=>{
  for(const protocol of ['h2','h3']){
    const {browser,Source}=fixture(protocol);
    assert.equal(browser.EventSource,Source);
  }
});
