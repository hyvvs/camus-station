// Original Calendar API, recurrence, task links and transport on fresh state.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
module.exports.exerciseNativeCalendar=async({page,out,dock,at})=>{
 const api=(route,method='GET',body,scope='')=>page.evaluate(async({route,method,body,scope})=>{
  const url=new URL('/native/tutor/api'+route,location.origin);url.searchParams.set('dt_workspace',scope);
  const r=await fetch(url,{method,headers:body?{'Content-Type':'application/json'}:{},body:body?JSON.stringify(body):undefined});
  return {status:r.status,type:r.headers.get('content-type'),disposition:r.headers.get('content-disposition'),value:r.headers.get('content-type')?.includes('application/json')?await r.json():await r.text()};
 },{route,method,body,scope});
 const list=await api('/calendar/calendars');assert.equal(list.status,200);assert.ok(list.value.calendars.some(c=>c.is_default));
 const created=await api('/calendar/calendars','POST',{name:'Synthetic study calendar',color:'#336699'});assert.equal(created.status,201);const calendar=created.value.calendar.id;
 assert.equal((await api('/calendar/calendars/'+calendar,'PATCH',{name:'Renamed study calendar'})).status,200);
 const board=await api('/task-board/cards','POST',{title:'Synthetic calendar task',note:'Original native task link'});assert.equal(board.status,201);const task=board.value.cards.find(c=>c.title==='Synthetic calendar task');assert.ok(task);
 const event={calendar_id:calendar,title:'Synthetic recurring study',notes:'Original native recurrence',location:'Study workspace',start:'2027-03-26T08:00:00Z',end:'2027-03-26T09:00:00Z',tzid:'Europe/Paris',rrule:'FREQ=DAILY;COUNT=4',reminders:[10],task_id:task.id,task_workspace_id:''};
 const saved=await api('/calendar/events','POST',event);assert.equal(saved.status,201);const id=saved.value.event.id;
 assert.equal((await api('/calendar/events','POST',{...event,task_workspace_id:'foreign-synthetic-scope'})).status,404);
 const range='/calendar/events?start=2027-03-25T00%3A00%3A00Z&end=2027-03-31T00%3A00%3A00Z&tz=Europe%2FParis';
 const occurrences=await api(range);assert.equal(occurrences.status,200);const selected=occurrences.value.occurrences.filter(v=>v.event_id===id);assert.deepEqual(selected.map(v=>v.start),['2027-03-26T08:00:00Z','2027-03-27T08:00:00Z','2027-03-28T07:00:00Z','2027-03-29T07:00:00Z']);assert.ok(selected.every(v=>v.task_id===task.id&&v.tzid==='Europe/Paris'&&v.reminders[0]===10));
 assert.equal((await api('/calendar/events/'+id,'PATCH',{changes:{title:'Updated native study event'},scope:'all'})).status,200);
 const search=await api('/calendar/search?q=Updated%20native%20study');assert.equal(search.status,200);assert.ok(search.value.events.some(v=>v.id===id));
 const exported=await api('/calendar/export.ics?calendar_id='+encodeURIComponent(calendar));assert.equal(exported.status,200);assert.ok(exported.type.startsWith('text/calendar'));assert.ok(exported.disposition.startsWith('attachment;'));assert.ok(exported.value.startsWith('BEGIN:VCALENDAR\r\n'));assert.ok(exported.value.includes('SUMMARY:Updated native study event'));assert.ok(exported.value.includes('RRULE:FREQ=DAILY;COUNT=4'));
 const stream=await page.evaluate(async()=>{const abort=new AbortController(),timeout=setTimeout(()=>abort.abort(),5000);try{const r=await fetch('/native/tutor/api/calendar/stream?dt_workspace=',{signal:abort.signal});const first=await r.body.getReader().read();return {status:r.status,type:r.headers.get('content-type'),first:new TextDecoder().decode(first.value)};}finally{clearTimeout(timeout);abort.abort();}});assert.equal(stream.status,200);assert.ok(stream.type.startsWith('text/event-stream'));assert.ok(stream.first.includes('"revision":'));
 const currentPath=new URL(page.url()).pathname;await dock('Classroom').click();await at('/classroom','classroom');await dock('Chat').click();await at(currentPath,'tutor');assert.ok((await api('/calendar/search?q=Updated%20native%20study')).value.events.some(v=>v.id===id));
 return {afterRestart:async()=>{
  const persisted=await api(range);assert.equal(persisted.status,200);assert.equal(persisted.value.occurrences.filter(v=>v.event_id===id).length,4);
  const deleted=await api('/calendar/events/'+id,'DELETE');assert.equal(deleted.status,200);assert.ok(deleted.value.undo_token);assert.ok(!(await api(range)).value.occurrences.some(v=>v.event_id===id));
  assert.equal((await api('/calendar/undo/'+encodeURIComponent(deleted.value.undo_token),'POST')).status,200);assert.equal((await api(range)).value.occurrences.filter(v=>v.event_id===id).length,4);
  assert.equal((await api('/calendar/events/'+id,'DELETE')).status,200);assert.equal((await api('/calendar/calendars/'+calendar,'DELETE')).status,200);
  assert.equal((await api('/task-board/cards/'+task.id,'PATCH',{archived:true})).status,200);
  fs.writeFileSync(path.join(out,'native-calendar-acceptance.json'),JSON.stringify({originalCalendarCreateRenameDelete:true,originalEventCreatePatchSearchDeleteUndo:true,originalTaskLink:true,wrongTaskWorkspaceDenied:true,originalTimezoneDailyRecurrenceAcrossDst:true,originalIcsDownload:true,originalSseRevision:true,crossEngineReadback:true,nativeAndGatewayRestartReadback:true,modelTurnsSent:0,limit:'Original Calendar data/transport only. Scheduled skill/IM delivery, all recurrence/edit modes, full native baselines, UI/migration, remaining modules and complete parity remain.'},null,2),{flag:'wx'});
  console.log('PASS original native Calendar: task link/scope denial, DST recurrence, ICS/SSE, event update/search/delete/undo and native/gateway restart persistence');
 }};
};
