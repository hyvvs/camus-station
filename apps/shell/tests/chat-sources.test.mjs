import assert from 'node:assert/strict';
import test from 'node:test';
import {readFileSync} from 'node:fs';
import {retrievedPages,savedPages} from '../continuous/chat-sources.mjs';
import mount from '../continuous/chat-sources-loader.cjs';

const item = {type:'rag',kb_name:'notes',document_key:'chapter 3/A & B.pdf',page_index:1,
  source_digest:'f'.repeat(64),evidence_text:'First excerpt',source:'/private/files/file.pdf'};
const event = (...sources)=>({type:'sources',metadata:{sources}});
test('PDF pages use the native key, digest and zero-based index, retain ranking and deduplicate',()=>{
  const pages = retrievedPages([event(item,{...item,page_index:0}),event({...item,evidence_text:'later'})],['notes']);
  assert.deepEqual(pages.map(p=>p.number),[2,1]);
  assert.equal(pages[0].excerpt,'First excerpt');
  assert.equal(pages[0].url,'/api/knowledge-bases/notes/source-page?source_path=chapter+3%2FA+%26+B.pdf&source_hash='+item.source_digest+'&page=2');
  assert.ok(!JSON.stringify(pages).includes('/private/'));
});
test('mixed, unselected, traversal, ambiguous and unrelated content never supplies a PDF link',()=>{
  const rejected=[{page_index:null},{page_index:-1},{page_index:1.9},{page_index:'1'},
    {source_digest:'fake'},{kb_name:'another'},{document_key:'../other.pdf'},
    {document_key:'/raw/name.pdf'},{document_key:'C:\\file.pdf'},{document_key:'notes.txt'},
    {type:'web'},{presentation:'teaching'},{needs_reindex:true},{error_type:'failed'}];
  assert.deepEqual(retrievedPages([event(null,...rejected.map(p=>({...item,...p}))),
    {...event(item),type:'content'}],['notes']),[]);
  assert.deepEqual(retrievedPages([event(item)],[]),[]);
});
const context={session:'s',message:4,turn:'t',selected:['notes']};
const trace={session_id:'s',message_id:4,turn_id:'t',events:[event(item)],complete:true};
const response=data=>({ok:true,json:async()=>data});
test('saved citation lookup follows the turn cursor, rejects changed identity or a stuck cursor',async()=>{
  let n=0;
  const pages=await savedPages({...context,request:async url=>{
    assert.equal(url,'/api/sessions/s/messages/4/events?after_seq='+(n?200:0)+'&limit=200');
    return response(n++?trace:{...trace,events:[],complete:false,next_seq:200,last_seq:210});
  }});
  assert.equal(pages[0].number,2);
  for (const mismatch of [{session_id:'other'},{message_id:1},{turn_id:'other'},{complete:false,next_seq:0,last_seq:1}])
    await assert.rejects(savedPages({...context,request:async()=>response({...trace,...mismatch})}));
});
test('the continuous build leaves all native response branches intact and fails on placement drift',()=>{
  const native=readFileSync(new URL('../../../upstream/deeptutor/web/features/chat/messages/ChatMessageList.tsx',import.meta.url),'utf8');
  const augmented=mount(native);
  assert.equal(augmented.match(/<ChatSources /g)?.length,1);
  assert.equal(augmented.replace(/\nimport ChatSources [^\r\n]+/,'').replace(/      \{!isStreaming && <ChatSources [^\n]+\n/,''),native);
  assert.throws(()=>mount(native+native));
  assert.throws(()=>mount('"use client";'));
});
