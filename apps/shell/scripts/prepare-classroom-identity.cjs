// Fresh build context only: exact native stock modules, no app/user data.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const {hash,canonical}=require('../continuous/brand-source.cjs');
const loader=require('../continuous/brand-source-loader.cjs');
const root=path.resolve(__dirname,'../../..');
function prepare(destination,manifest=require('../lib/native-branding.json'),sourceCourse=false) {
 const out=path.resolve(destination),artifacts=path.join(root,'.phase0-artifacts');
 const temporary=path.dirname(out)===path.resolve(os.tmpdir())&&path.basename(out).startsWith('camus-classroom-identity-');
 if((path.dirname(out)!==artifacts&&!temporary)||fs.existsSync(out))throw new Error('Use a fresh isolated artifact context');
 const prepared=new Map(),sourceHashes={},overlayHashes={};
 for(const row of manifest.classroomServerModules) {
  const source=path.resolve(root,row.file),prefix=path.join(root,'upstream/openmaic/lib')+path.sep;
  if(!source.startsWith(prefix)||!row.file.startsWith('upstream/openmaic/lib/')||!source.endsWith('.ts'))throw new Error('Stock server module escapes the native library');
  const relative=path.relative(path.join(root,'upstream/openmaic'),source).replaceAll('\\','/');
  if(prepared.has(relative))throw new Error('Duplicate stock server module');
  const text=canonical(fs.readFileSync(source,'utf8'));
  if(hash(text)!==row.sha256)throw new Error('Review changed stock server source: '+row.file);
  const result=loader.call({resourcePath:source},text);
  if(result===text)throw new Error('Stale stock server overlay: '+row.file);
  prepared.set(relative,result);sourceHashes[relative]=row.sha256;overlayHashes[relative]=hash(result);
 }
 if(!prepared.size)throw new Error('No reviewed server modules');
 // Run before formatLine serializes error stacks or arbitrary provider JSON.
 const logger='lib/logger.ts',diagnostics='lib/classroom-diagnostics.mjs';
 const original=canonical(fs.readFileSync(path.join(root,'upstream/openmaic',logger),'utf8'));
 if(hash(original)!=='77421ddc1d9014cb971cf99659438f5289d8041f3d7139aaa3136a5b232c4e68'||prepared.has(logger))
  throw new Error('Review changed Classroom logger');
 const patched="import { diagnosticArgs } from './classroom-diagnostics.mjs';\n"+original.replace(
  'const line = formatLine(level, tag, args);','const line = formatLine(level, tag, diagnosticArgs(tag, level, args));');
 prepared.set(logger,patched);
 prepared.set(diagnostics,canonical(fs.readFileSync(path.join(root,'apps/shell/continuous/classroom-diagnostics.mjs'),'utf8')));
 sourceHashes[logger]=hash(original);
 for(const name of [logger,diagnostics])overlayHashes[name]=hash(prepared.get(name));
 // Assemble a separate opt-in host against the exact approved bootstrap.
 // Use the runner's service option. No library, store or endpoint replacement.
 if(sourceCourse){
  const boot='instrumentation.ts',native=canonical(fs.readFileSync(path.join(root,'upstream/openmaic',boot),'utf8'));
  const anchor='generationRunner = startGenerationRunner();';
  if(hash(native)!=='62789c83a29ef71ede2eef64f6334b8b812246ab3dc3c8884526474d5bd4b8aa'||native.split(anchor).length!==2)
   throw new Error('Review changed Classroom host startup');
  const launch=`const { sourceHost } = await import('@/lib/camus-source-course');
    const { defaultRunStepServices } = await import('@/lib/server/generation/run/services');
    const { configureGenerationRunHooks } = await import('@/lib/server/generation-run-hooks');
    const host = sourceHost(defaultRunStepServices);
    configureGenerationRunHooks(host.hooks);
    generationRunner = startGenerationRunner({services:host.services});
    Reflect.set(globalThis, Symbol.for('camus.source.worker'), true);`;
  prepared.set(boot,native.replace(anchor,launch));
  overlayHashes[boot]=hash(prepared.get(boot));
  // Protect native API clients and the agent's own per-tool stage probe.
  const guard = 'lib/camus-source-course-admission.ts';
  prepared.set(guard,canonical(fs.readFileSync(path.join(root,'apps/shell/continuous/source-course-admission.ts'),'utf8')));
  overlayHashes[guard]=hash(prepared.get(guard));
  sourceHashes[boot]=hash(native);
  const admit='    await assertWorkspaceModelsAuthorized(ownerId, [';
  for (const [file,digest,anchor,check] of [
   ['app/api/chat/pi/route.ts','15a9984b9e76bade9a4d3c8c00a806b1f49b440652f163a6b2a5aa47c1fc5f04',
    '    const agentIds = body.config.agentIds;',
    '    const refusal = await passageAdmission(principal.ownerId,[body.storeState.stage?.id],body);'],
   ['app/api/agent/sessions/route.ts','a080cf46668bda608bcd70eba5929864a09a38e7068ae6584ea9acddaea1661b',admit,
    '    const refusal = await passageAdmission(ownerId,[stageId,...decodedCourseRefs.refs.map(r=>r.stageId)]);'],
   ['app/api/agent/sessions/[id]/messages/route.ts','7694dac05e1e8c26a8465ef8f1431cf520658ea66782da353e730148d5e13f12',admit,
    '    const refusal = await passageAdmission(ownerId,[meta.stageId,...decodedCourseRefs.refs.map(r=>r.stageId),...decodedElementRefs.refs.map(r=>r.stageId)]);'],
   ['lib/server/agent-runtime/curriculum-tools.ts','6445b88825064b4c10d48a2b05a07f8e10e3794bb93d1e53c018fdeea0ee7237',
    "  return { kind: 'owned', stage: { stageId, name: row.name } };",
    "  if (await passageAdmission(ownerId,[stageId])) return { kind:'missing' };"],
  ]) {
   const source=canonical(fs.readFileSync(path.join(root,'upstream/openmaic',file),'utf8'));
   if(hash(source)!==digest||source.split(anchor).length!==2||prepared.has(file))
    throw new Error('Review changed Classroom source admission: '+file);
   const answer=file.startsWith('app/api/agent/')?
    '    if (refusal) { responseHeaders.forEach((v,k)=>refusal.headers.append(k,v)); return refusal; }\n':
    file.startsWith('app/')?'    if (refusal) return refusal;\n':'';
   const output="import { passageAdmission } from '@/lib/camus-source-course-admission';\n"+
    source.replace(anchor,check+'\n'+answer+anchor);
   prepared.set(file,output);
   sourceHashes[file]=digest;
   overlayHashes[file]=hash(output);
  }
  require('./classroom-skill-admission.cjs')(prepared,sourceHashes,overlayHashes,
   file=>canonical(fs.readFileSync(path.join(root,'upstream/openmaic',file),'utf8')),hash);
  // Bind the guard to the audited native runner only. Preserve its native
  // grants, turn boundaries, deleted-skill receipts and tool allowlist.
  {
   const file='lib/server/agent-runtime/runner.ts';
   const source=canonical(fs.readFileSync(path.join(root,'upstream/openmaic',file),'utf8'));
   const digest=hash(source);
   if(digest!=='c857a1e799ad15e79ced386191c6d5ecc64278aeed745932db23633495584428'||prepared.has(file))
    throw Error('Review Classroom skill dispatch before packaging');
   let output="import { packageScope } from '@/lib/camus-skill-admission';\nimport { guardPersonalSkills, guardSessionSources } from '@/lib/camus-skill-guard';\nimport { savedPassage } from '@/lib/camus-source-course-admission';\nimport { skillReceipts } from '@/lib/camus-skill-receipts';\n"+source;
   function patch(anchor, replacement) {
    if(output.split(anchor).length!==2)throw Error('Missing Classroom skill boundary: '+anchor);
    output=output.replace(anchor,replacement);
   }
   patch('    loggedMessages.forEach(rememberLocale);', `    loggedMessages.forEach(rememberLocale);
    const packages = packageScope(meta.ownerId, !teaching && process.env.MERGE_DESKTOP === '1', installedSkills);
    const courseLease = !teaching && process.env.MERGE_DESKTOP === '1'
      ? guardSessionSources(meta.ownerId, meta.stageId, savedPassage) : null;
    if (courseLease) {
      for (const message of loggedMessages) {
        courseLease.remember(message.seq, toFollowUp(message));
      }
    }`);
   patch('        const followUp = toFollowUp(message);', `        const followUp = toFollowUp(message);
        courseLease?.remember(message.seq, followUp);
        await packages.remember(message.seq, message.text);`);
   patch('      installedSkills.filter((skill) => skillAvailableForMessage(skill, seq));',
     '      [...installedSkills, ...packages.visible(seq)].filter((skill) => skillAvailableForMessage(skill, seq));');
   patch('    const currentSkills = () => skillsForMessage(skillMessageSeq);',
     `    const skillMessage = loggedMessages.findLast(message => message.seq <= skillMessageSeq);
    await packages.remember(skillMessage?.seq ?? 0, skillMessage?.text ?? meta.prompt ?? '');
    const currentSkills = () => skillsForMessage(skillMessageSeq);`);
   patch('    let userFramesSeen = 0;',`    const receipts = !teaching && process.env.MERGE_DESKTOP === '1'
      ? skillReceipts(meta.ownerId, id, () => skillMessageSeq) : null;
    const skillLease = guardPersonalSkills(async () => packages.live(await listSkills(meta.ownerId),skillMessageSeq), receipts?.record);
    const verifiedLease = skillLease.check;
    let checkedSkillSeq: number | undefined;
    skillLease.check = async () => {
      const through = skillMessageSeq;
      if (receipts && checkedSkillSeq !== skillMessageSeq) {
        const seq = skillMessageSeq;
        (await receipts.restore(currentSkills())).forEach(skillLease.track);
        checkedSkillSeq = seq;
        if (seq !== skillMessageSeq) throw Error('The active message changed. Review it in Skills.');
      }
      await verifiedLease();
      if (courseLease) {
        await courseLease.check(through);
        if (skillMessageSeq !== through) throw Error('The active message changed. Review it in Skills.');
      }
    };
    let dispatchClosed = false;
    cleanup.add(() => { dispatchClosed = true; });
    const checkSkillDispatch = async () => {
      const through = skillMessageSeq;
      if (receipts) {
        if (dispatchClosed) throw Error('This work has ended.');
        abort.signal.throwIfAborted();
      }
      await skillLease.check();
      if (!receipts) return;
      // Do not wait for the background wakeup or heartbeat when a late
      // tool returns or an old worker is about to start another model call.
      const [current, requested] = await Promise.all([
        store.getSession(id), store.getCancelRequestedAt(id),
      ]);
      if (dispatchClosed) throw Error('This work has ended.');
      if (!leaseMatches(current, WORKER_ID, attempt)) {
        markLeaseLost();
        throw new AgentSessionLeaseLostError(id, WORKER_ID, attempt);
      }
      if (requested !== null) {
        cancelRequestedAt = requested;
        cancelled = true;
        abort.abort();
      }
      abort.signal.throwIfAborted();
      if (through !== skillMessageSeq) throw Error('The active message changed. Review it in Skills.');
    };
    skillLease.track(activeSkill);
    await skillLease.check();
    let userFramesSeen = 0;`);
   patch('          if (!requestedSkill && !pinnedForCurrentTurn()) activeSkill = selected;',
    `          skillLease.track(selected);
          if (!requestedSkill && !pinnedForCurrentTurn()) activeSkill = selected;`);
   for (const call of ['adoptPreload(preload, true);','adoptPreload(repair, false);']) {
    patch(call,call+'\n        await skillLease.check();');
   }
   patch('      if (requestedSkill) return;',`      preload.requested.forEach(skillLease.track);
      if (requestedSkill) return;`);
   patch('      compactionRuntime?.dispose();\n      compactionRuntime = createAgentCompactionRuntime({',
    '      await skillLease.check();\n      compactionRuntime?.dispose();\n      compactionRuntime = createAgentCompactionRuntime({');
   // Compaction can call a second model after recovering the entry tree.
   // Guard that worker independently, even if an earlier check succeeded.
   patch('        streamFn: summaryStreamFn,', `        streamFn: !receipts ? summaryStreamFn : async (model, context, options) => {
          await checkSkillDispatch();
          return summaryStreamFn(model, context, options);
        },`);
   patch(`        return await withToolCallIntegrityRepair(compactionRuntime.transformContext)(
          messages,
          signal,
        );`, `        const prepared = await withToolCallIntegrityRepair(compactionRuntime.transformContext)(
          messages,
          signal,
        );
        if (receipts) await checkSkillDispatch();
        return prepared;`);
   patch(`        : (model, context, options) =>
            streamFn(model, { ...context, systemPrompt: execution.systemPromptForTurn() }, options),`,
    `        : async (model, context, options) => {
            await checkSkillDispatch();
            return streamFn(model, { ...context, systemPrompt: execution.systemPromptForTurn() }, options);
          },`);
   patch('      tools: execution.tools,\n      // Teaching runs',`      tools: teaching ? execution.tools : execution.tools.map(tool => ({
        ...tool,
        execute: async (...args: Parameters<typeof tool.execute>) => {
          await checkSkillDispatch();
          const result = await tool.execute(...args);
          await checkSkillDispatch();
          return result;
        },
      })),
      // Teaching runs`);
   prepared.set(file,output);
   sourceHashes[file]=digest;
   overlayHashes[file]=hash(output);
  }
  for (const [file,name] of [['classroom-skill-admission.ts','lib/camus-skill-admission.ts'],['classroom-skill-receipts.ts','lib/camus-skill-receipts.ts'],['classroom-skill-guard.ts','lib/camus-skill-guard.ts'],['source-course.ts','lib/camus-source-course.ts'],['source-course-route.ts','app/api/camus-source/route.ts']]) {
   const text=canonical(fs.readFileSync(path.join(root,'apps/shell/continuous',file),'utf8'));
   prepared.set(name,text);overlayHashes[name]=hash(text);
  }
 }
 const assets=[];
 for(const row of manifest.assets) {
  const source=path.resolve(root,'apps/shell/public/desktop/brand',row.canonical),dest=path.resolve(out,'public',row.path);
  if(!source.startsWith(path.join(root,'apps/shell/public/desktop/brand')+path.sep)||!dest.startsWith(path.join(out,'public')+path.sep))throw new Error('Brand asset escapes the context');
  assets.push({source,dest});fs.accessSync(source,fs.constants.R_OK);
 }
 // Validate all inputs before creating any output or copying stock files.
 fs.mkdirSync(out,{recursive:true});
 for(const [name,text] of prepared){const p=path.join(out,'overlay',name);fs.mkdirSync(path.dirname(p),{recursive:true});fs.writeFileSync(p,text);}
 for(const {source,dest} of assets){fs.mkdirSync(path.dirname(dest),{recursive:true});fs.copyFileSync(source,dest);}
 const receipt={schema:1,name:require('../lib/brand.json').name,stockFiles:manifest.classroomServerModules.length,sourceHashes,overlayHashes,assetAliases:manifest.assets};
 fs.writeFileSync(path.join(out,'identity-receipt.json'),JSON.stringify(receipt,null,2)+'\n');
 return receipt;
}
module.exports={prepare};
if(require.main===module){const arg=process.argv.indexOf('--out');if(arg<0||!process.argv[arg+1])throw new Error('--out is required');console.log(JSON.stringify(prepare(process.argv[arg+1],undefined,process.argv.includes('--source-course'))));}
