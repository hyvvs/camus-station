import {test} from 'node:test';
import assert from 'node:assert/strict';
import {catalogUrl, projectCatalog, studyLists} from '../lib/home-study.mjs';

test('dashboards request only native lists and always pass the tab scope to study APIs',()=>{
  assert.equal(catalogUrl('books',''),'/native/tutor/api/books?dt_workspace=');
  assert.equal(catalogUrl('chats','one & two'),'/native/tutor/api/sessions?limit=32&dt_workspace=one%20%26%20two');
  assert.equal(catalogUrl('lessons','scope'),'/api/stages');
  assert.throws(()=>catalogUrl('books',null));
  assert.throws(()=>projectCatalog('reading',{},''));
});

test('native ownership takes precedence over stale preferences and messages stay out of Home',()=>{
  const chats=projectCatalog('chats',{sessions:[
    {id:'one',title:'Why?',content_workspace_id:'A',preferences:{workspace_id:'B'},message_count:3,last_message:'private',compressed_summary:'private'},
    {id:'two',title:'Elsewhere',content_workspace_id:'B',preferences:{workspace_id:'A'}},
    {id:'three',message_count:0,title:'No messages'},
    {id:'four',message_count:0,status:'waiting_input'},
  ]},'A');
  assert.deepEqual(chats.map(c=>c.id),['one','four']);
  assert.equal(chats[0].href,'/chat/one?dt_workspace=A');
  assert.equal(chats[1].detail,'Waiting for you');
  assert.ok(!JSON.stringify(chats).includes('private'));
});

test('book resumes its saved page, never a remembered page that may have been deleted',()=>{
  const books=projectCatalog('books',{books:[
    {id:'bk_1',title:'Logic',reading:{current_page_id:'pg_2',total_pages:8,visited_pages:3}},
    {id:'bk_2',title:'Physics',updated_at:1800000000},
  ]},'a b');
  const notes=projectCatalog('notes',{notebooks:[{id:'q',name:'Ideas',record_count:3}]},'a b');
  const data={books,notes};
  assert.equal(books[0].href,'/learning/books/bk_1/pages/pg_2?dt_workspace=a%20b');
  assert.equal(books[0].progress,38);
  assert.equal(studyLists(data,'/learning/books/bk_1/pages/deleted',true).materials[0].id,'bk_1');
  assert.equal(studyLists(data,'/notebooks/q',true).materials[0].id,'q');
  assert.equal(studyLists({books:[]},'/notebooks/q',true).materials.length,0);
  assert.equal(books[1].progress,null);
});

test('recent sessions interleave seconds and milliseconds, and skill bindings never duplicate a native chat',()=>{
  const chats=projectCatalog('chats',{sessions:[{id:'c',title:'Evidence',updated_at:1700000000}]},'');
  const lessons=projectCatalog('lessons',{stages:[{id:'s',name:'Light',sceneCount:5,updatedAt:1700000001000}]},'');
  const skills=projectCatalog('skills',{chats:[{chatId:'1',nativeSessionId:'c'},{chatId:'2'}]},'');
  const {sessions,skillChats}=studyLists({chats,lessons,skills},null,true);
  assert.deepEqual(sessions.map(s=>s.title),['Light','Evidence']);
  assert.equal(sessions[1].kind,'Skill chat');
  assert.equal(skillChats.length,2);
  assert.equal(skillChats[0].href,'/chat/c?dt_workspace=');
  assert.equal(skillChats[1].href,'/skill-chat?id=2');
  assert.equal(studyLists({skills},null,false).sessions.length,2);
});

test('reading, knowledge and notebooks only expose their permitted row metadata and local destinations',()=>{
  const reading=projectCatalog('reading',{workspaces:[{workspace_id:'col',title:'Essays',active_material_id:'file',tabs:[{secret:'private'}]}]},'W');
  assert.equal(reading[0].href,'/learning/reading/col?dt_workspace=W');
  assert.ok(reading[0].resume);
  assert.ok(!JSON.stringify(reading).includes('private'));
  const knowledge=projectCatalog('knowledge',[{id:'..'},{id:'/url'},{id:'a#b',name:'Archive',assigned:true},{id:'x/y'}],'');
  assert.deepEqual(knowledge.map(k=>k.href),['/knowledge-bases/a%23b?dt_workspace=']);
});

test('native knowledge links distinguish legacy names, assigned, account and workspace references',()=>{
  const rows=projectCatalog('knowledge',[
    {id:'user:kb:Été',name:'Été'}, {id:'admin:kb:A',name:'A'},
    {id:'admin:kb:A',name:'A',assigned:true}, {id:'account:kb:A',name:'A'},
    {id:'workspace:W:kb:A',name:'A'}, {name:'../escape'}, {name:'A',assigned:true}
  ],'W');
  assert.deepEqual(rows.map(x=>x.href),['Été','A','admin:kb:A','account:kb:A','workspace:W:kb:A']
    .map(ref=>'/knowledge-bases/'+encodeURIComponent(ref)+'?dt_workspace=W'));
});
