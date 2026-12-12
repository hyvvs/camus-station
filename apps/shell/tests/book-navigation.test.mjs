import test from 'node:test';
import assert from 'node:assert/strict';
import {moveWithinBook} from '../continuous/book-navigation.mjs';

const path = '/learning/books/bk_1/pages/pg_';
function move(from, to) {
  const calls = [];
  const target = {location:{href:'https://camus.test'+from},history:{pushState:(...args)=>calls.push(args)}};
  assert.equal(moveWithinBook(to, target), calls.length === 1);
  return calls;
}
test('A turn within the same Book creates a navigable chapter entry with the exact scope',()=>{
  for (const suffix of ['', '?dt_workspace=', '?dt_workspace=course%3A1']) {
    assert.deepEqual(move(path+'1'+suffix,path+'2'+suffix),[[null,'',path+'2'+suffix]]);
  }
});
test('Native router keeps control of scope, chat, source, hash and route changes',()=>{
  for(const href of [path+'1',path+'2?dt_workspace=',path+'2?chat=foo',path+'2#note',
    path+'2/other','/learning/books/bk_2/pages/pg_2','/learning/books/bk_1',
    'https://other.test'+path+'2',path+'2%2F3','/settings/general']) {
    assert.deepEqual(move(path+'1',href),[]);
  }
  for(const suffix of ['?chat=one','?dt_workspace=a&dt_workspace=b','#annotation']) {
    assert.deepEqual(move(path+'1'+suffix,path+'2'+suffix),[]);
  }
});

test('The native page handler keeps General explicit and retains named workspace routing',async()=>{
  const {createRequire,stripTypeScriptTypes}=await import('node:module');
  const {readFile}=await import('node:fs/promises');
  const {fileURLToPath}=await import('node:url');
  const {runInNewContext}=await import('node:vm');
  const loader=createRequire(import.meta.url)('../continuous/brand-source-loader.cjs');
  const base=new URL('../../../upstream/deeptutor/web/',import.meta.url);
  const source=async name=>(await readFile(new URL(name,base),'utf8')).replace(/\r\n/g,'\n');
  for(const name of ['BookSidebar','SpineEditor']){
    const component='app/(workspace)/learning/books/components/'+name+'.tsx';
    const adapted=loader.call({resourcePath:fileURLToPath(new URL(component,base))}, await source(component));
    const expression=adapted.split('\n').find(line=>line.includes('=== 1 ? t("{{count}} chapter"')).trim();
    const label=expression.slice(expression.indexOf('{')+1,expression.lastIndexOf('}'));
    for(const count of [0,1,2]){
      assert.equal(runInNewContext(label,{book:{chapter_count:count},chapters:Array(count),
        t:(key,values)=>key.replace('{{count}}',values.count)}),count===1?'1 chapter':count+' chapters');
    }
  }
  const scoped=await source('lib/workspace-scope.ts');
  const paths=await source('lib/learning-routes.ts');
  const file='app/(workspace)/learning/books/BooksRoute.tsx';
  const reader=loader.call({resourcePath:fileURLToPath(new URL(file,base))}, await source(file));
  const select=reader.slice(reader.indexOf('const handleSelectPage = useCallback('));
  const action=select.slice(select.indexOf('      setSelectedPageId(pageId)'),select.indexOf('      if (!detail) return'));
  const book=paths.slice(paths.indexOf('const inWorkspace'),paths.indexOf('export function masteryTopicRoute'));
  const scope=scoped.match(/export function scopedUrl\([\s\S]*?\n\}/)[0];
  const code=stripTypeScriptTypes((scope+'\n'+book).replaceAll('export ','')+'\nconst scopeBookPage=scopedUrl;\n'+action);
  for(const workspace of ['', 'course:one']){
    const query='?dt_workspace='+encodeURIComponent(workspace);
    const target={location:{href:'https://camus.test'+path+'1'+query},history:{pushState:(_state,_title,href)=>calls.push(href)}};
    const calls=[];
    runInNewContext(code,{URL,window:{location:{origin:'https://camus.test'}},setSelectedPageId:()=>{},pageId:'pg_2',requestedPageId:'pg_1',selectedBookId:'bk_1',
      activeWorkspaceId:()=>workspace,router:{push:()=>assert.fail('Unnecessary full route change')},moveWithinBook:href=>moveWithinBook(href,target)});
    assert.deepEqual(calls,[path+'2'+query]);
    // Exercise the transformed effect itself. It must leave an incoming
    // request alone until the correct Book has loaded.
    const handler=reader.slice(reader.indexOf('    if (!requestedPageId || !requestedBookId) return'));
    const effect=handler.slice(0,handler.indexOf('\n  }, [requestedPageId, requestedBookId'));
    assert.ok(effect.includes('Chapter unavailable.'));
    const source=stripTypeScriptTypes((scope+'\n'+book).replaceAll('export ','')+
      '\nconst scopeBookPage=scopedUrl;\n(() => {\n'+effect+'\n})();');
    const events=[];
    const context={URL,window:{location:{origin:'https://camus.test'}},
      activeWorkspaceId:()=>workspace,router:{replace:href=>events.push(href)},
      requestedBookId:'bk_1',selectedBookId:'bk_1',requestedPageId:'pg_missing',selectedPageId:null,
      lastDeepLinkedPageId:{current:null}, t:label=>label, notify:()=>events.push('notice'),
      handleSelectPage:id=>events.push(id), detail:{book:{id:'bk_2'}}};
    runInNewContext(source,{...context});
    assert.deepEqual(events,[]);
    const progress={current_page_id:'pg_2'};
    context.detail={book:{id:'bk_1'},pages:[{id:'pg_1',status:'ready'},{id:'pg_2',status:'ready'}],progress};
    for(let i=0;i<2;i++)runInNewContext(source,{...context});
    assert.deepEqual(events,['notice',path+'2'+query]);
    assert.deepEqual(progress,{current_page_id:'pg_2'});
    context.requestedPageId='pg_1';
    runInNewContext(source,{...context});
    assert.deepEqual(events,['notice',path+'2'+query,'pg_1']);
  }
});
