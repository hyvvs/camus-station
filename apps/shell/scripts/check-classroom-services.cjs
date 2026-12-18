// Exercise saved native slots without supplying credentials to the consumer.
// The calling harness creates and destroys a private, synthetic workspace.
const assert=require('node:assert/strict');

module.exports.checkClassroomServices=async({page,trace})=>{
  assert.equal(process.env.CAMUS_UI_CONTAINED,'1');
  assert.match(process.env.OWNER_SMOKE_USERNAME,/^synthetic-combined-/);
  const api=async(route,method='GET',body,expected=200)=>{
    const {status,value}=await page.evaluate(async({route,method,body})=>{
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
    assert.ok(!JSON.stringify(value).includes('synthetic-fixture-key'));
    return value;
  };
  const initial=await api('/model-config');
  let view=initial;
  const change=async change=>{
    view=await api('/model-config','PUT',{revision:view.revision,change});
  };
  const set={};
  for(const [cap,registry] of [['tts','openai-tts'],['asr','openai-whisper'],['image','openai-image'],['video','seedance']]){
    const provider=view.providers.find(p=>p.source==='deployment' && p.capabilities[cap]?.registryId===registry);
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
  const audio=await api('/generate/tts','POST',{text:prompt,audioId:'saffron'});
  assert.equal(Buffer.from(audio.base64,'base64').subarray(0,4).toString(),'RIFF');
  const transcript=await api('/transcription','POST',{audio:audio.base64});
  assert.equal(transcript.text,prompt);
  trace('Classroom speech and transcription returned through saved slots');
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
};
