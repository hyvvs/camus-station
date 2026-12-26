const {waitForNativeState} = require('./native-state-wait.cjs');
// Actual saved native local video, timestamped transcript and Reading notes.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
module.exports.exerciseSavedVideoUi = async ({page, out, dock, conversationPath}) => {
  const seed = JSON.parse(fs.readFileSync(path.join(out, 'saved-video-fixture.private.json'), 'utf8'));
  const mid = seed.materialId, base = '/native/tutor/api/reading';
  const words = require('../../../upstream/deeptutor/web/locales/en/app.json'), w = key => words[key] || key;
  const native = page.locator('#merge-native-content'), rows = [], findings = [], errors = [];
  let wid, sid, step = 'create';
  const onError = e => errors.push(e.message); page.on('pageerror', onError);
  const api = (route, method='GET', body) => page.evaluate(async ({route,method,body}) => {
    const r = await fetch(route+(route.includes('?')?'&':'?')+'dt_workspace=', {method,headers:body?{'Content-Type':'application/json'}:{},body:body?JSON.stringify(body):undefined});
    return {status:r.status, value:await r.json()};
  }, {route, method, body});
  const navigate = async href => {
    await page.evaluate(href => { const a=document.createElement('a');a.href=href;document.body.appendChild(a);a.click();a.remove(); }, href);
    await page.waitForURL(u => u.pathname===href.split('?')[0]); await page.locator('.workspace-opening').waitFor({state:'hidden'});
    assert.equal(await page.evaluate(()=>window.__continuousFrame===document.getElementById('merge-desktop-root')), true);
  };
  const video = () => native.locator('video:visible').first();
  const capture = async label => {
    step=label; await page.waitForTimeout(150);
    const issues = await video().evaluate(el => {
      const p=document.getElementById('merge-native-content').getBoundingClientRect(),r=el.getBoundingClientRect(),issues=[];
      if(!document.fullscreenElement&&(r.left<p.left-1||r.right>p.right+1))issues.push('player-outside-workspace');
      if(document.documentElement.scrollWidth>innerWidth+1)issues.push('document-overflow');
      const note=document.querySelector('[data-testid="media-note-input"]');
      if(note&&!note.getAttribute('aria-label')&&!note.labels?.length)issues.push('note-editor-without-accessible-name');
      return issues;
    });
    findings.push(...issues.map(issue=>({label,issue,viewport:page.viewportSize()}))); rows.push({label,issues,viewport:page.viewportSize()});
    await page.screenshot({path:path.join(out,'saved-video-ui-'+label+'.png'),animations:'disabled'});
    await require('./check-home.cjs').sampleTextBackground(page,out,'saved-video-ui-'+label);
    fs.writeFileSync(path.join(out,'saved-video-ui-progress.private.json'),JSON.stringify({rows,findings},null,2));
  };
  try {
    let r=await api(base+'/workspaces','POST',{title:'Video seminar study',material_ids:[mid]}); assert.equal(r.status,201); wid=r.value.workspace.workspace_id;
    r=await api(base+'/workspaces/'+wid+'/materials/'+mid+'/active','PUT');assert.equal(r.status,200);
    r=await api(base+'/workspaces/'+wid+'/sessions','POST',{title:'Seminar notes and questions',active_material_id:mid});assert.equal(r.status,201);sid=r.value.session.session_id;
    const route='/learning/reading/'+wid+'/sessions/'+sid+'?dt_workspace=';
    await page.setViewportSize({width:1440,height:900});await navigate(route);await video().waitFor();
    await video().evaluate(el=>new Promise((resolve,reject)=>{if(el.readyState>=1)return resolve();el.addEventListener('loadedmetadata',resolve,{once:true});el.addEventListener('error',()=>reject(Error('Local video metadata failed')),{once:true});}));
    assert.ok(await video().evaluate(el=>el.duration>=23&&el.duration<=25));
    await video().evaluate(async el=>{el.muted=true;await el.play();});await page.waitForFunction(()=>document.querySelector('#merge-native-content video')?.currentTime>1);
    await video().evaluate(el=>el.pause());await capture('playing-then-paused');
    const search=native.getByRole('searchbox',{name:w('Search transcript'),exact:true});await search.fill('evidence');await search.press('Enter');
    await page.waitForFunction(()=>Math.abs(document.querySelector('#merge-native-content video').currentTime-8)<0.5);await capture('transcript-search');
    await native.getByRole('button',{name:w('Next transcript match'),exact:true}).click();await page.waitForFunction(()=>Math.abs(document.querySelector('#merge-native-content video').currentTime-16)<0.5);
    await search.press('Escape');const follow=native.getByRole('button',{name:w('Follow playback'),exact:true});await follow.click();assert.equal(await follow.getAttribute('aria-pressed'),'true');
    await video().evaluate(el=>{el.currentTime=8;});await page.waitForTimeout(250);
    await native.getByRole('button',{name:w('Add segment note'),exact:true}).click();const input=native.getByTestId('media-note-input');await input.fill('Connect this explanation with its evidence.');await capture('note-draft');
    await video().evaluate(el=>{el.currentTime=16;});
    const notePattern=new RegExp('/native/tutor/api/reading/materials/'+mid+'/annotations(?:\\?.*)?$');let rejectedSaves=0;
    const failSave=async route=>{if(route.request().method()==='PUT'){rejectedSaves++;await route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'Temporary saved-note service failure'})});}else await route.continue();};
    await page.route(notePattern,failSave);await native.getByTestId('media-note-save').click();await native.getByRole('alert').filter({hasText:w('That annotation could not be saved.')}).waitFor();assert.equal(rejectedSaves,1);assert.equal(await input.inputValue(),'Connect this explanation with its evidence.');await capture('note-save-retry');await page.unroute(notePattern,failSave);
    await native.getByTestId('media-note-save').click();await input.waitFor({state:'hidden'});
    r=await api(base+'/materials/'+mid+'/annotations');assert.equal(r.status,200);const note=r.value.find(n=>n.note==='Connect this explanation with its evidence.');assert.ok(note);assert.equal(note.locator,2);assert.equal(note.source_anchor,'#t=8');
    await video().evaluate(el=>{el.currentTime=8;});await native.getByTestId('media-note-body').waitFor();await capture('note-saved');
    await dock('Home').click();await page.waitForURL(u=>u.pathname==='/');await page.goBack();await page.waitForURL(u=>u.pathname===route.split('?')[0]);await video().waitFor();await native.getByTestId('media-note-body').waitFor();await capture('home-back-note');
    const reread=await api(base+'/materials/'+mid+'/annotations');assert.ok(reread.value.some(n=>n.annotation_id===note.annotation_id&&n.source_anchor==='#t=8'));
    await native.getByRole('button',{name:w('Edit note'),exact:true}).click();await input.fill('Which observation supports this claim?');await capture('note-edit');await native.getByTestId('media-note-save').click();await input.waitFor({state:'hidden'});
    const edited=await api(base+'/materials/'+mid+'/annotations');assert.equal(edited.value.length,1);assert.equal(edited.value[0].annotation_id,note.annotation_id);assert.equal(edited.value[0].source_anchor,'#t=8');assert.equal(edited.value[0].note,'Which observation supports this claim?');await capture('note-edited');
    await native.getByRole('button',{name:w('Edit note'),exact:true}).click();await input.fill('A change to discard');await input.press('Escape');await input.waitFor({state:'hidden'});assert.equal((await api(base+'/materials/'+mid+'/annotations')).value[0].note,'Which observation supports this claim?');

    const companion=native.locator('.dt-reading-companion');if(await companion.isVisible())await companion.getByRole('button',{name:w('Put the companion away'),exact:true}).click();
    for(const [width,height]of [[2560,1440],[1024,768],[768,1024],[390,844],[320,640],[640,360]]){await page.setViewportSize({width,height});await video().scrollIntoViewIfNeeded();await capture(width+'x'+height);}
    await page.setViewportSize({width:390,height:844});await native.getByRole('button',{name:w('Edit note'),exact:true}).click();await input.fill('A narrow-window draft');await capture('phone-note-edit');await input.press('Escape');await input.waitFor({state:'hidden'});

    await page.setViewportSize({width:1440,height:900});await navigate(route);await video().waitFor();
    step='fullscreen';await page.bringToFront();const fullscreen=native.getByRole('button',{name:w('Enter fullscreen'),exact:true});await fullscreen.click();await page.waitForFunction(()=>!!document.fullscreenElement);await capture('fullscreen');await native.getByRole('button',{name:w('Exit fullscreen'),exact:true}).last().click();await page.waitForFunction(()=>!document.fullscreenElement);
    const themes=require('../lib/themes.json'),original=(await(await api('/gateway/desktop')).value).appearance?.theme||'graphite';
    for(const key of ['snow','cream',original]){await page.setViewportSize({width:1440,height:900});await navigate('/settings/appearance');const option=themes.find(t=>t.id===key);await page.locator('[data-appearance-panel]').getByRole('button',{name:option.name+' '+option.detail,exact:true}).click();await waitForNativeState(page,async key=>(await(await fetch('/gateway/desktop')).json()).appearance?.theme===key,key);await navigate(route);await video().waitFor();if(key!==original){await capture(key+'-desktop');await page.setViewportSize({width:390,height:844});await capture(key+'-phone');if(await companion.isVisible())await companion.getByRole('button',{name:w('Put the companion away'),exact:true}).click();await video().scrollIntoViewIfNeeded();await capture(key+'-phone-player');}}
    const deleted=page.waitForResponse(r=>r.url().includes('/reading/materials/'+mid+'/annotations/'+note.annotation_id)&&r.request().method()==='DELETE');await native.getByRole('button',{name:w('Delete note'),exact:true}).click();assert.equal((await deleted).ok(),true);await native.getByTestId('media-note-body').waitFor({state:'hidden'});assert.deepEqual((await api(base+'/materials/'+mid+'/annotations')).value,[]);await capture('note-deleted');
    assert.deepEqual(errors,[]);assert.deepEqual(findings,[],'Saved video UI coherence findings');
    fs.writeFileSync(path.join(out,'saved-video-ui-acceptance.private.json'),JSON.stringify({rows,realLocalPlayback:true,transcriptSearchAndSeek:true,noteAnchorCapturedBeforePlaybackMoves:true,nativeNoteReadbackAndReopen:true,noteSaveRetry:true,noteEditCancelDelete:true,fullscreen:true,transcriptionPerformed:false,modelCalls:false,limit:'Stored local clip and pre-extracted transcript only; source import/transcription, external players, compatibility migration, AI study and full recovery remain open.'},null,2));
  } catch(error) {
    fs.writeFileSync(path.join(out,'saved-video-ui-failure.private.json'),JSON.stringify({step,error:String(error.stack),rows,findings,text:await native.innerText()},null,2));await page.screenshot({path:path.join(out,'saved-video-ui-failure.png'),animations:'disabled'});throw error;
  } finally {
    page.off('pageerror',onError);await page.setViewportSize({width:1440,height:900});await navigate(conversationPath);
    if(wid)assert.equal((await api(base+'/workspaces/'+wid,'DELETE')).status,200);assert.equal((await api(base+'/materials/'+mid,'DELETE')).status,200);
  }
};
