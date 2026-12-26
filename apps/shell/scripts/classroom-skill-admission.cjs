// Install into a fresh private build only. The session hooks run before
// visibility to the worker. No changes to native schemas or skill storage.
module.exports = function skillAdmission(prepared, original, overlay, stock, hash) {
  function edit(file, digest, replacements) {
    let source = digest ? stock(file) : prepared.get(file);
    if (!source || (digest && (prepared.has(file) || hash(source) !== digest))) {
      throw Error('Review changed Classroom skill input: ' + file);
    }
    if (digest) original[file] = digest;
    for (const [anchor, change] of replacements) {
      if (source.split(anchor).length !== 2) throw Error('Review Classroom skill boundary in ' + file + ': ' + anchor);
      source = source.replace(anchor, change);
    }
    prepared.set(file, source);
    overlay[file] = hash(source);
  }

  // Observe the exact row used by the native loader, before user text is
  // wrapped for the model. Never issue a second, potentially divergent read.
  edit('lib/server/agent-runtime/skills.ts', 'b2004a26a0151b9128325e80ee03c607542f9c5784dda02338c4f1eaa65f9859', [
    ['export async function listSkills(ownerId?: string)', `export function packageGuidance(row: {id:string;title:string;description:string;body:string}): LoadedSkill {
  const content = wrapUserSkillContent(row.body);
  return {id:row.id,name:row.id,title:row.title,description:row.description,content,
    filePath:USER_SKILL_VIRTUAL_ROOT+'/'+row.id+'/SKILL.md',virtualFileContent:content,
    constraints:null,source:'user'};
}

export async function listSkills(ownerId?: string)`],
    ['function listSkills(ownerId?: string)', 'function listSkills(ownerId?: string, observe?: (row: Awaited<ReturnType<typeof listUserSkills>>[number]) => void)'],
    ['      const content = wrapUserSkillContent(skill.content);',
     '      observe?.(skill);\n      const content = wrapUserSkillContent(skill.content);'],
  ]);
  const created = '    onSessionCreated: async (transaction, meta): Promise<void> => {';
  const posted = '    onUserMessagePosted: async (transaction, input): Promise<void> => {';
  edit('lib/server/agent-runtime/store.ts', '740f73f67f703eb7a6a1e6816ef86aa628a3be69ec7569b1cd11ae2ebcdc12f7', [
    ['import {\n  PgAgentSessionStore,', "import { recordSkillCommit } from '@/lib/camus-skill-receipts';\nimport { recordAdmission } from '@/lib/camus-skill-admission';\nimport {\n  PgAgentSessionStore,"],
    [created, created+'\n      await recordAdmission(meta, 0);\n      await recordSkillCommit(meta);'],
    [posted, posted+'\n      await recordAdmission(input.session, input.seq);\n      await recordSkillCommit(input.session, input.clientRequestId);'],
  ]);
  const post = 'await store.postUserMessage(';
  for (const opening of [true,false]) {
    const file = 'app/api/agent/sessions/'+(opening?'':'[id]/messages/')+'route.ts';
    const start = opening ? '    let meta: Awaited<ReturnType<typeof store.createSession>>;' :
      '    await assertWorkspaceModelsAuthorized(ownerId, [';
    const args = opening ? 'prompt, body, skillId' : 'text, body, meta.skillId';
    const refusal = `    const decision = await admitSkills(ownerId, ${args});
    if (!decision) return NextResponse.json({
      success:false, errorCode:'INVALID_REQUEST',
      error:'A personal skill changed. Review it in Skills and select it again.'
    }, {status:409, headers:responseHeaders});
`;
    // Keep source, owner, permission and model checks ahead of all writes.
    const claim = `    const attempt = await claimSkillSend(ownerId, ${opening?"null":"id"}, body, store, true);
    if (attempt.kind !== 'start') {
      if (attempt.kind === 'accepted') {
${opening ? `        const prior = (await store.listSessionsByOwner(ownerId)).find(row => attempt.matches(row.id));
        if (prior) return NextResponse.json({
          id: prior.id, stageId: prior.stageId, status: prior.status,
          ...(decodedCourseRefs.refs.length ? { courseRefs: decodedCourseRefs.refs } : {}),
        }, {status:202,headers:responseHeaders});` :
`        if (attempt.matches(id)) return NextResponse.json({
          id, elementRefsAccepted:decodedElementRefs.refs.length>0, courseRefsAccepted:decodedCourseRefs.refs.length>0,
        }, {status:202,headers:responseHeaders});`}
      }
      return NextResponse.json({error:'Check the conversation before sending again.',errorCode:'CAMUS_UNCONFIRMED'},
        {status:409,headers:responseHeaders});
    }
`;
    const imp = "import { passageAdmission }";
    const edits = [
      [imp, "import { claimSkillSend, locateSkillSend } from '@/lib/camus-skill-receipts';\nimport { admitSkills } from '@/lib/camus-skill-admission';\n"+imp],
      [start, refusal+start],
      [post, 'await attempt.run(() => decision.run(() => store.postUserMessage('],
      ['        { expectedOwnerId: ownerId },\n      );','        { expectedOwnerId: ownerId },\n      )));'],
    ];
    if (opening) edits.push(
      ['meta = await store.createSession({','meta = await attempt.run(() => decision.run(() => store.createSession({'],
      ['      });\n    } catch (error) {\n      const claimed', '      })));\n    } catch (error) {\n      const claimed'],
    );
    const missing = '      if (error instanceof SessionMaterialBindingError) {';
    edits.push([missing, missing + `
        if (Reflect.has(body, 'camusAttempt')) return NextResponse.json({
          errorCode:'CAMUS_MATERIAL_MISSING',
          error:'An attachment is no longer available. Replace it or remove it before sending.'
        }, {status:410,headers:responseHeaders});`]);
    if(opening)edits.push(
      ['    const sessions = await store.listSessionsByOwner(ownerId);',`    const sessions = await store.listSessionsByOwner(ownerId);
    const attemptId = req.headers.get('x-camus-delivery');
    if (attemptId !== null) {
      const result = await locateSkillSend(ownerId, attemptId, sessions.filter(row => !isPBLRoleSession(row.id)), store);
      const headers = new Headers(responseHeaders);
      headers.set('Cache-Control', 'private, no-store');
      return NextResponse.json(result, {headers});
    }`],
      [start,claim+start],
      ['    if (!hasOpeningContext) {','    if (!hasOpeningContext) {\n      await attempt.complete(meta.id);'],
      ['      if (openingText) scheduleConversationTitle', '      await attempt.complete(meta.id);\n      if (openingText) scheduleConversationTitle'],
    );
    else {
      const binding='    try {\n      const materials = materialIds.length';
      edits.push([binding,claim+binding],
        ['await bindOwnerMaterialsToSession(id, ownerId, materialIds)',
          'await attempt.run(() => bindOwnerMaterialsToSession(id, ownerId, materialIds))'],
        ['      if (text) scheduleConversationTitle','      await attempt.complete(id);\n      if (text) scheduleConversationTitle']);
    }
    edit(file, null, edits);
  }
};
