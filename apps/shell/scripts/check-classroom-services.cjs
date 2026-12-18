// Exercise saved native slots without supplying credentials to the consumer.
// The calling harness creates and destroys a private, synthetic workspace.
const assert=require('node:assert/strict');

module.exports.checkClassroomServices=async({page,trace})=>{
  assert.equal(process.env.CAMUS_UI_CONTAINED,'1');
  assert.match(process.env.OWNER_SMOKE_USERNAME,/^synthetic-combined-/);
  const api=async(route,method='GET',body,expected=200,client=page)=>{
    const {status,value}=await client.evaluate(async({route,method,body})=>{
      const headers={};
      let data;
      if(route==='/transcription'){
        data=new FormData();
        data.append('audio',new Blob([Uint8Array.from(atob(body.audio),c=>c.charCodeAt(0))],{type:'audio/wav'}),'sample.wav');
        data.append('language','en');
      }else if(body){
        headers['Content-Type']='application/json';
        data=JSON.stringify(body);
      }
      const result=await fetch('/api'+route,{method,headers,body:data});
      return {status:result.status,value:await result.json()};
    },{route,method,body});
    if(status!==expected)trace(route+' '+status+' '+JSON.stringify(value.error||value.message||'').slice(0,200));
    assert.equal(status,expected,route);
    assert.doesNotMatch(JSON.stringify(value),/synthetic-(?:fixture|alternate)-key/);
    return value;
  };
  const initial=await api('/model-config');
  let view=initial;
  const change=async change=>{
    view=await api('/model-config','PUT',{revision:view.revision,change});
  };
  const queued=process.env.CAMUS_MEDIA_SWITCH==='queued';
  const switching=queued||process.env.CAMUS_MEDIA_SWITCH==='1';
  const set={},alternate={};
  for(const [cap,registry] of [['tts','openai-tts'],['asr','openai-whisper'],['image','openai-image'],['video','seedance']]){
    const matches=view.providers.filter(p=>p.source==='deployment' && p.capabilities[cap]?.registryId===registry);
    const provider=switching?matches.find(p=>p.id.startsWith('primary-')):matches[0];
    if(switching){
      const other=matches.find(p=>p.id.startsWith('alternate-'));
      assert.ok(other,'Second deployment provider for '+cap);
      const model=other.capabilities[cap].models[0]?.id;
      alternate[cap]=model?other.id+':'+model:other.id;
    }
    if(!provider)trace('Missing '+registry+' in '+view.providers.map(p=>p.id).join(','));
    assert.ok(provider,'Expected configured '+registry);
    const id=provider.id,model=provider.capabilities[cap].models[0]?.id;
    set[cap]=model?id+':'+model:id;
    trace('Classroom configured '+set[cap]);
  }
  await change({kind:'slots',set});
  const stale=await api('/model-config','PUT',{revision:initial.revision,change:{kind:'slots',clear:Object.keys(set)}},409);
  assert.equal(stale.error.code,'CONFLICT');
  assert.deepEqual(await api('/model-config'),view);
  for (const [slot,ref] of Object.entries(set))assert.equal(view.slots.find(s=>s.slot===slot).assignment,ref);
  trace('Stale Classroom edit refused and original assignments retained');
  const prompt='Saffron beacon';
  const exposed=[];
  async function denied(route,body) {
    const error=await api(route,'POST',body,500);
    assert.ok(error.error || error.message,route);
    if(JSON.stringify(error).includes('fixture-private-')) exposed.push(route);
    if(route!=='/generate/image'){
      assert.equal(error.success,false);
      assert.equal(error.errorCode,route==='/transcription'?'TRANSCRIPTION_FAILED':'GENERATION_FAILED');
      assert.match(error.error,/Connections & models/);
    }
  }
  await denied('/generate/tts',{text:prompt+' TEST_DENIED',audioId:'unavailable'});
  const audio=await api('/generate/tts','POST',{text:prompt,audioId:'saffron'});
  assert.equal(Buffer.from(audio.base64,'base64').subarray(0,4).toString(),'RIFF');
  // Mark PCM data without changing the WAV header or file size.
  const marked=Buffer.from(audio.base64,'base64');
  marked.write('TEST_DENIED',44);
  await denied('/transcription',{audio:marked.toString('base64')});
  const transcript=await api('/transcription','POST',{audio:audio.base64});
  assert.equal(transcript.text,prompt);
  trace('Classroom speech and transcription returned through saved slots');
  await denied('/generate/image',{prompt:prompt+' TEST_DENIED'});
  const image=await api('/generate/image','POST',{prompt});
  assert.equal(Buffer.from(image.result.base64,'base64').subarray(1,4).toString(),'PNG');
  trace('Classroom image bytes received');
  const failed=await api('/generate/video','POST',{prompt:prompt+' TEST_FAILED'},500);
  assert.ok(!JSON.stringify(failed).includes('fixture-private-render-detail'));
  assert.ok(JSON.stringify(failed).includes('Video generation failed'));
  trace('Classroom failed video withheld provider detail');
  const video=await api('/generate/video','POST',{prompt});
  assert.equal(video.result.url,'http://model-fixture:9001/result.mp4');
  trace('Classroom video task reached the result URL');
  if(switching){
    // With four held jobs and the app's event streams a browser may queue
    // Settings. Exercise both an independent client and a same-tab save.
    const origin=new URL(page.url()).origin;
    const context=await page.context().browser().newContext({
      storageState:{cookies:await page.context().cookies(origin),origins:[]}
    });
    try{
      const peer=await context.newPage();
      const entry=origin+'/camus-media-check';
      await peer.route(entry,route=>route.fulfill({contentType:'text/html',body:'<!doctype html>'}));
      await peer.goto(entry);
      const status=async action=>JSON.parse((await api('/quiz-grade','POST',{
        question:'CAMUS_PROVIDER_GRADE MEDIA '+action,userAnswer:'Synthetic answer',points:3,language:'en'
      },200,queued?peer:page)).comment);
      const submit=(route,body)=>api(route,'POST',body,200,queued?page:peer);
      const requests={
        tts:async marker=>{
          const reply=await submit('/generate/tts',{text:prompt+' '+marker,audioId:marker});
          assert.equal(Buffer.from(reply.base64,'base64').subarray(0,4).toString(),'RIFF');
        },
        asr:async marker=>{
          const wav=Buffer.from(audio.base64,'base64');
          wav.write(marker,44);
          assert.equal((await submit('/transcription',{audio:wav.toString('base64')})).text,prompt);
        },
        image:async marker=>{
          const reply=await submit('/generate/image',{prompt:prompt+' '+marker});
          assert.equal(Buffer.from(reply.result.base64,'base64').subarray(1,4).toString(),'PNG');
        },
        video:async marker=>{
          const reply=await submit('/generate/video',{prompt:prompt+' '+marker});
          assert.equal(reply.result.url,video.result.url);
        },
      };
      const keys=Object.keys(requests);
      const run=marker=>Promise.all(keys.map(key=>requests[key](marker)));
      const held=run('TESTHOLD').then(()=>null,error=>error);
      const seen=keys.map(k=>k+':primary');
      try{
        const deadline=Date.now()+15000;
        let arrived;
        do{
          arrived=await status('STATUS');
          if(arrived.length===seen.length)break;
          await new Promise(resolve=>setTimeout(resolve,150));
        }while(Date.now()<deadline);
        trace('Held Classroom requests '+arrived.join(','));
        assert.deepEqual(arrived,seen.sort());
        const calendar = queued && page.waitForResponse(response =>
          new URL(response.url()).pathname === '/native/tutor/api/calendar/stream' &&
          response.status() === 200, {timeout: 10000});
        const previous = view.revision;
        const start = Date.now();
        const [saveMs] = await Promise.all([
          change({kind:'slots',set:Object.fromEntries(keys.map(k=>[k,alternate[k]]))})
            .then(()=>Date.now()-start),
          calendar,
        ]);
        if(queued){
          // An older editor must not overwrite the winning slots while
          // their previous providers are still completing active jobs.
          const conflict=await api('/model-config','PUT',{
            revision:previous,change:{kind:'slots',clear:keys}
          },409,peer);
          assert.equal(conflict.error.code,'CONFLICT');
          const observed=await api('/model-config','GET',undefined,200,peer);
          assert.equal(observed.revision,view.revision);
          assert.deepEqual(observed.slots,view.slots);
          assert.ok(saveMs<10000,'Settings waited for a provider timeout');
          assert.deepEqual(await status('STATUS'),seen.sort());
          trace('Same-tab save confirmed in '+saveMs+' ms, stale peer refused and calendar reconnected with four media jobs held');
        }else trace('Saved with four jobs held');
        for(const key of keys)assert.equal(view.slots.find(s=>s.slot===key).assignment,alternate[key]);
      }finally{
        await status('RELEASE');
        const error=await held;
        if(error)throw error;
      }
      if(queued){
        // A successful HTTP reconnection alone doesn't prove the original
        // reminder subscriber received the next native revision.
        const calendars='/native/tutor/api/calendar/calendars';
        const updated=page.waitForResponse(r=>new URL(r.url()).pathname==='/native/tutor/api/calendar/events' &&
          r.status()===200,{timeout:8500});
        const entry=await peer.evaluate(async path=>{
          const response=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},
            body:JSON.stringify({name:'Temporary calendar check',color:'#705ac3'})});
          if(response.status!==201)throw Error('Calendar fixture '+response.status);
          return response.json();
        },calendars);
        try{
          const events=await (await updated).json();
          assert.ok(events.revision>=entry.revision,'Reminders missed the revision after reconnect');
          trace('New peer calendar revision reached original reminder subscriber');
        }finally{
          const removed=await peer.evaluate(async path=>(await fetch(path,{method:'DELETE'})).ok,
            calendars+'/'+encodeURIComponent(entry.calendar.id));
          assert.ok(removed);
        }
      }
      await run('TESTNEXT');
      seen.push(...keys.map(k=>k+':alternate'));
      assert.deepEqual(await status('STATUS'),seen.sort());
    }finally{
      await context.close();
    }
    trace('Four active Classroom jobs finished on the original provider and fresh jobs switched exactly once');
  }
  const clear=[],restore={};
  for (const key of Object.keys(set)){
    const slot=initial.slots.find(s=>s.slot===key);
    if(slot.assignment===undefined)clear.push(key);
    else restore[key]=slot.assignment;
  }
  await change({kind:'slots',clear,set:restore});
  assert.deepEqual(view.providers,initial.providers);
  assert.deepEqual(view.slots,initial.slots);
  trace('Classroom initial services and assignments restored');
  assert.deepEqual(exposed,[], 'Private provider error bodies reached Classroom');
  trace('Classroom speech, transcription and image recovered after rejection');
};
