// Connect the existing composer to Camus without replacing native input,
// reference persistence, session resources, answer selection or attachments.
const path = require('node:path');
module.exports = function chatControls(source) {
  const name = path.basename(this.resourcePath);
  let result = source.replace(/\r\n/g, '\n');
  function edit(anchor, replacement, expected = 1) {
    if (result.split(anchor).length !== expected + 1) {
      throw Error('Review changed Chat control placement in ' + name);
    }
    result = result.replaceAll(anchor, replacement);
  }
  function use(symbol) {
    edit('"use client";', '"use client";\nimport {' + symbol + '} from "@camus/continuous/chat-extensions.jsx";');
  }
  switch (name) {
    case 'ChatStateAdapter.tsx':
      edit('"use client";', '"use client";\nimport {scopedUrl} from "@/lib/workspace-scope";\nimport {retainSkillChoices,skillTurnCommand,isPackageId,retryWithoutUnavailable,belongsToWorkspace,currentSubmission,checkChatFiles} from "@camus/continuous/skill-choices.mjs";\nimport {gatewayGet} from "@camus/lib/gateway.mjs";');
      edit('resourceSelection: action.selection,',
        'resourceSelection: {...action.selection, skills:retainSkillChoices(session.resourceSelection.skills,action.selection.skills)},');
      edit('resourceSelection: {skills:[...effectiveResources.skills],mcp:',
        'resourceSelection: {skills:retainSkillChoices(effectiveResources.skills,[...effectiveResources.skills]),mcp:');
      edit('      const originalRequest = replaySnapshot?.submissionRequest;',
        '      command = skillTurnCommand(command, effectiveResources.skills, replaySnapshot);\n      const originalRequest = replaySnapshot?.submissionRequest;');
      edit('  const resendLastMessage = useCallback(async () => {',
        '  const retrySkillRow = useRef<(id:number)=>Promise<boolean>>(async () => false);\n  const resendLastMessage = useCallback(async () => {');
      edit('      const lastMessage =\n        liveSession.messages[liveSession.messages.length - 1];',
        '      if (liveLastUser.failedSubmission) {\n' +
        '        void retrySkillRow.current(liveLastUser.id);\n        return;\n      }\n' +
        '      const lastMessage =\n        liveSession.messages[liveSession.messages.length - 1];');
      edit('failedRecords: readFailedSubmissions(draftFailedSubmissionKey())',
        'failedRecords: readFailedSubmissions(draftFailedSubmissionKey()).filter(row => belongsToWorkspace(row.requestSnapshot,activeWorkspaceId()))',3);
      edit('const pendingRecords = readFailedSubmissions(key).filter(record => {',
        'const pendingRecords = readFailedSubmissions(key).filter(record => {\n        if (!belongsToWorkspace(record.requestSnapshot, session.preferences?.workspace_id ?? "")) return false;');
      edit('  const discardFailedSubmission = useCallback(', `  // Validate the live row and the native recovery store again after any
  // async permission, file or replacement check.
  const canRecover = (key:string, row:MessageItem) => {
    const session = stateRef.current.sessions[key];
    if (!session || stateRef.current.selectedKey !== key || session.isStreaming ||
        !session.messages.includes(row) || !recoveryPrincipal() ||
        recoveryPrincipal() !== principalRef.current) return false;
    const workspace = activeWorkspaceId();
    if ((session.workspaceId ?? "") !== workspace ||
        !currentSubmission(row,readFailedSubmissions(session.sessionId ?? draftFailedSubmissionKey()),workspace)) {
      notify("This draft changed or moved. Reopen the conversation to check it.", {tone:"info"});
      return false;
    }
    return true;
  };
  const reviewSend = async (key:string, row:MessageItem) => {
    if (!canRecover(key,row)) return false;
    const files = await checkChatFiles(row.requestSnapshot,
      (url:string,options:RequestInit)=>fetch(scopedUrl(url),options));
    if (!canRecover(key,row)) return false;
    if (files === "ready") return true;
    notify(files === "offline" ? "Couldn’t check your files. Reconnect and retry." :
      "An attachment is unavailable. Keep this draft and reattach the file in a new message.", {tone:"error"});
    return false;
  };
  const discardFailedSubmission = useCallback(`);
      edit('        const rootId = local.requestSnapshot.replacementRootSubmissionId',
        '        if (!(await reviewSend(key,local))) return false;\n        const rootId = local.requestSnapshot.replacementRootSubmissionId');
      edit('        const snapshot = { ...(sameEdit ?', '        if (!canRecover(key,local)) return false;\n        const snapshot = { ...(sameEdit ?');
      edit('    const rootId = message.requestSnapshot.replacementRootSubmissionId',
        '    if (!(await reviewSend(key,message))) return false;\n    const rootId = message.requestSnapshot.replacementRootSubmissionId');
      edit('    // Older recovery records did not retain', `    // Never edit a possibly delivered message. An exact native replay
    // recovers its receipt even if the package has since been retired.
    if (message.failedSubmissionMessage && message.requestSnapshot.resourceSelection?.skills?.some(isPackageId)) {
      const currentRow = () => canRecover(key,message);
      let catalog;
      try {
        catalog = await gatewayGet("/skill-library/guidance/tutor/actions");
      } catch {
        if (currentRow()) notify("Couldn’t check skill access. Reconnect and retry.", {tone:"error"});
        return false;
      }
      if (!currentRow()) return false;
      const change = retryWithoutUnavailable(message.requestSnapshot, catalog);
      if (change) {
        window.dispatchEvent(new Event("camus:skills-changed"));
        if (!(await supportsSubmissionReplacement()) || !currentRow()) return false;
        if (!window.confirm("Unavailable skills · " + change.names.join(", ") +
            "\\nRetry this message without them? Your attachments will stay with it.")) return false;
        return sendMessage(message.content, undefined, undefined, undefined, undefined, {
          requestSnapshotOverride: change.next,
          replacesSubmissionId: message.failedSubmissionId,
          replacementRootSubmissionId: rootId,
          replacedMessageId: messageId,
          parentMessageId: message.parentMessageId != null && message.parentMessageId > 0 ? message.parentMessageId : null,
        });
      }
    }
    // Older recovery records did not retain`);
      edit('  const switchBranch = useCallback(',
        '  useLayoutEffect(() => { retrySkillRow.current = retryFailedSubmission; }, [retryFailedSubmission]);\n  const switchBranch = useCallback(');
      break;
    case 'ChatWorkspace.tsx':
      use('MainComposer');
      edit('              <ChatComposer\n', '              <MainComposer>\n              <ChatComposer\n');
      edit('inputPlaceholderCompletion={askHint}\n              />', 'inputPlaceholderCompletion={askHint}\n              />\n              </MainComposer>');
      break;
    case 'ComposerResources.tsx':
      use('useMainComposer');
      edit('const { expanded, triggerProps } = useLingerExpand(open);',
        'const { expanded, triggerProps } = useLingerExpand(open);\n  const camus = useMainComposer();');
      edit('t("Resources")', '(camus ? t("Materials") : t("Resources"))', 4);
      // Keep native resource submenus inside the usable area above the dock.
      edit('window.innerHeight - 24,', 'bottom - topLimit - 12,');
      edit('window.innerHeight - height - 12', 'bottom - height - 12', 2);
      edit('window.innerHeight - top - 12', 'bottom - top - 12');
      edit('const top = Math.max(\n        12,', 'const top = Math.max(\n        topLimit,');
      edit('const mobile = window.innerWidth < 768;', `
      const mobile = window.innerWidth < 768;
      const frame = camus ? getComputedStyle(document.documentElement) : null;
      const topLimit = Math.max(12, parseFloat(frame?.getPropertyValue("--native-top") || "0") || 0);
      const bottom = window.innerHeight - (parseFloat(frame?.getPropertyValue("--native-bottom") || "0") || 0);`);
      edit('ref={triggerRef}', 'ref={triggerRef}\n        data-camus-materials={camus || undefined}');
      edit('<ToolbarLabel expanded={expanded}>', '{camus && <span className="camus-material-label">{t("Materials")}</span>}\n        {camus && selectedCount > 0 && <small className="camus-material-count">{selectedCount}</small>}\n        <ToolbarLabel expanded={!camus && expanded}>');
      break;
    case 'AnswerModeMenu.tsx':
      use('useMainComposer');
      edit('const chosen = answerers?.value ?? "";', 'const camus = useMainComposer();\n  const chosen = answerers?.value ?? "";');
      edit('const [personas, setPersonas]', 'const camus = useMainComposer();\n  const [personas, setPersonas]');
      edit('label={t("Preferences")}', 'label={camus ? t("Personalization") : t("Preferences")}', 2);
      break;
    case 'ProLaunchPanel.tsx':
    case 'WorkbenchChat.tsx': {
      const launch = name === 'ProLaunchPanel.tsx';
      const [text, option] = launch ? ['prompt','picked'] : ['draft','skill'];
      const marker = '  const loadSkill = useCallback(('+option+': AgentSkillInfo) => {';
      edit("'use client';", "'use client';\nimport { classroomChoices } from '@camus/continuous/classroom-choices.mjs';");
      edit(marker, '  const [pickedSkills] = useState(classroomChoices);\n' +
        '  useEffect(() => pickedSkills.prune('+text+'), [pickedSkills, '+text+']);\n' +
        marker + '\n    pickedSkills.remember('+option+');');
      edit('const next = insertSkillHandle(current, '+option+'.name, at ?? current.length);',
        'const inserted = insertSkillHandle(current, '+option+'.name, at ?? current.length);\n' +
        '      const next = insertCommandTopic(inserted, '+option+');');
      edit("'use client';", "'use client';\nimport {insertCommandTopic} from '@camus/continuous/classroom-choices.mjs';");
      edit("'use client';", "'use client';\nimport {useClassroomDraftSkills,DeliveryNotice} from '@camus/continuous/skill-selection.jsx';\nimport {useAgentSkills as useComposerSkills} from '@/lib/workbench/agent-skills';");
      const replace = launch ? 'replacePrompt' : 'replaceDraft';
      edit(marker, '  const camusNative = useComposerSkills().skills;\n  const camusDraft = useClassroomDraftSkills('+text+', camusNative, (value:string) => {\n' +
        '    '+replace+'(value);\n    inlineMentions.afterEdit(value);\n  });\n' + marker);
      edit("'use client';", "'use client';\nimport {elementSnapshotText as camusSnapshot} from '@/lib/workbench/element-refs';");
      const destination=launch ?
        'open={onSessionCreated} courses={courseRefs} clearForRestore={()=>!prompt && !courseRefs.length && !submitting && !awaitingMaterial} applyRefs={({courses,mentions}:any)=>{setCourseRefs(courses);inlineMentions.restore(mentions);}}' :
        `sessionId={sessionId} courses={courseRefs} slides={elementRefs} stageId={!sessionId ? draftConversation?.course?.stageId : undefined}
          clearForRestore={()=>{
            const courses=useCourseRefsStore.getState();
            const slides=useElementRefsStore.getState();
            if(!composerOwnerId || courses.ownerSessionId!==composerOwnerId || slides.ownerSessionId!==composerOwnerId ||
               slides.refs.length || !canSend || busy || awaitingMaterial)return false;
            if(!draft && !courses.refs.length)return true;
            const seed=seededCourse.current;
            return !sessionId && !!seed && seed.text===draft && courses.refs.length===1 && courses.refs[0].stageId===seed.stageId;
          }}
          applyRefs={({courses,elements,mentions}:any)=>{
            const store=useCourseRefsStore.getState();
            // Only an untouched automatic course mention may still be present.
            if(store.refs.length)store.clear();
            for(const ref of courses)useCourseRefsStore.getState().add(ref);
            useElementRefsStore.getState().addMany(elements);
            inlineMentions.restore(mentions);
          }}`;
      edit("{openMenu === 'skill' && slash !== null ? (",
        '{camusDraft.notice}\n        <DeliveryNotice '+destination+' snapshot={camusSnapshot} native={camusNative} text={'+text+'} replace={'+replace+'} picks={pickedSkills} materials={materials} />\n'+
        "        {openMenu === 'skill' && slash !== null ? (");
      if (launch) {
        edit('hasWords && !submitting && !materials.busy', '!camusDraft.blocked && hasWords && !submitting && !materials.busy');
        edit('if (!ready || sending.current', 'if ((!seededText && camusDraft.blocked) || !ready || sending.current');
        edit("'use client';", "'use client';\nimport {HubProposal} from '@camus/continuous/hub-proposal.jsx';");
        edit("{openMenu === 'skill' && slash !== null ? (",
          '<HubProposal engine="classroom" selected={prompt.split(/\\s+/)} onAdd={(option: any, decision: any, topic: string) => {\n' +
          '          pickedSkills.remember({...option,camusVersion:decision.versionRef});\n' +
          '          setPrompt(current => current + (current && !/\\s$/.test(current) ? " " : "") + "/" + option.name + " " + topic);\n' +
          '          inputRef.current?.focus();\n' +
          '        }} />\n        {openMenu === \'skill\' && slash !== null ? (');
        edit('const session = await createWorkbenchSession({', 'const session = await createWorkbenchSession({\n        ...pickedSkills.forMessage(text),');
      } else {
        // A failed send must not roll back a newer edit, lose a pin when the
        // picker prunes an empty draft, or remove a staged attachment.
        edit("'use client';", "'use client';\nimport {skillMessage} from '@camus/continuous/classroom-choices.mjs';");
        edit('  async function send() {', '  const latestDraft = useRef({text:draft});\n' +
          '  useLayoutEffect(() => { latestDraft.current = {text:draft}; }, [draft]);\n  async function send() {\n    const sentDraft = latestDraft.current;');
        edit('    if (selectedCourses.length > 0) useCourseRefsStore.getState().clear();',
          '    const holdDraft = skillMessage(text, pickedSkills.forMessage(text));\n' +
          '    if (!holdDraft && selectedCourses.length > 0) useCourseRefsStore.getState().clear();');
        edit("    replaceDraft('');\n    inlineMentions.reset();\n    // Both dismissal",
          "    if (!holdDraft) { replaceDraft(''); inlineMentions.reset(); }\n    // Both dismissal");
        edit('      materials.removeSent(selectedMaterials);',
          "      const sameCourses = useCourseRefsStore.getState().refs === coursesState.refs;\n" +
          "      if (holdDraft && sameCourses && latestDraft.current === sentDraft && sentDraft.text === typed) { replaceDraft(''); inlineMentions.reset(); }\n" +
          "      materials.removeSent(selectedMaterials);");
        edit('      replaceDraft(typed);','      if (holdDraft) return;\n      replaceDraft(typed);');
        edit('  async function send() {', '  async function send() {\n    if (camusDraft.blocked) return;');
        edit('                        (!stripMentions(draft, inlineMentions.mentions) &&',
          '                        camusDraft.blocked ||\n                        (!stripMentions(draft, inlineMentions.mentions) &&');
        edit('postWorkbenchMessage(sessionId, text, attachments, refs, courses)',
          'postWorkbenchMessage(sessionId, text, attachments, refs, courses, pickedSkills.forMessage(text))');
        edit('await draftConversation!.start({','await draftConversation!.start({\n              ...pickedSkills.forMessage(text),');
      }
      break;
    }
    case 'first-message-session.ts':
      edit('export async function startConversationWithFirstMessage(\n  input: {',
        'export async function startConversationWithFirstMessage(\n  input: {\n    readonly camusSkillChoices?: unknown;');
      edit("import { openWorkbenchForExistingCourse }", "import { beginCourseMessage, refreshDeliveries } from '@camus/continuous/classroom-choices.mjs';\nimport { activeWorkspaceId } from '@camus/continuous/tutor-workspace-scope';\nimport { openWorkbenchForExistingCourse }");
      edit('  const create = deps.create ?? openWorkbenchForExistingCourse;',
        '  const recovery = await beginCourseMessage(input,activeWorkspaceId());\n' +
        '  const create = deps.create ?? (input.camusSkillChoices ? (args:{stageId:string;prompt:string}) => createWorkbenchSession({...args,existingCourse:true,camusSkillChoices:input.camusSkillChoices}) : openWorkbenchForExistingCourse);');
      edit('const session = await launch({', 'const session = await launch({\n      ...(input.camusSkillChoices ? {camusSkillChoices: input.camusSkillChoices} : {}),');
      edit('  const meta = await create({ stageId: input.stageId, prompt: input.text });',
        '  const meta = await create({ stageId: input.stageId, prompt: input.text }).catch(error=>{\n    if(recovery)refreshDeliveries();\n    throw error;\n  });');
      edit('    input.courseRefs ?? [],\n  );', '    input.courseRefs ?? [],\n    ...(input.camusSkillChoices || recovery ? [{camusSkillChoices: input.camusSkillChoices,recovery}] : []) as [{camusSkillChoices: unknown;recovery?:unknown}?],\n  );');
      break;
    case 'fetch-event-source.ts':
      edit('export class FetchEventSource extends EventTarget {',
        "import { withClassroomStream } from '@camus/continuous/classroom-streams.mjs';\nexport class FetchEventSource extends EventTarget {");
      edit('    this.controller = controller;', `    this.controller = controller;
    const run = () => this.consume(controller);
    if (location.protocol !== 'http:') return run();
    return withClassroomStream(controller.signal, run, () => {
      if (this.controller !== controller || controller.signal.aborted) return;
      this.stopConnection();
      this.scheduleReconnect();
    });
  }

  private async consume(controller: AbortController): Promise<void> {`);
      break;
    case 'session-store.ts':
      edit("'use client';", `'use client';
import {sendClassroomSkill as sendScoped} from '@camus/continuous/classroom-choices.mjs';
import {activeWorkspaceId} from '@camus/continuous/tutor-workspace-scope';
const sendClassroomSkill=(url:string, init:RequestInit & {recovery?:unknown})=>{
  const {recovery,...request}=init;
  return sendScoped(url,request,activeWorkspaceId(),recovery);
};`);
      for(const path of ["'/api/agent/sessions'",'`/api/agent/sessions/${encodeURIComponent(sessionId)}/messages`']){
        const call = "fetch("+path+", {\n    method: 'POST',";
        edit(call,call.replace("fetch(", "sendClassroomSkill("));
      }
      edit('export async function createWorkbenchSession(input: {',
        'export async function createWorkbenchSession(input: {\n  camusSkillChoices?: unknown;');
      edit('      prompt: input.prompt,\n      ...(input.skill', '      prompt: input.prompt,\n      ...(input.camusSkillChoices ? {camusSkillChoices: input.camusSkillChoices} : {}),\n      ...(input.skill');
      edit('  courseRefs: readonly CourseRef[] = [],\n): Promise<{ elementRefsAccepted:',
        '  courseRefs: readonly CourseRef[] = [],\n  picked?: {camusSkillChoices?: unknown; recovery?: unknown},\n): Promise<{ elementRefsAccepted:');
      edit('sendClassroomSkill(`/api/agent/sessions/${encodeURIComponent(sessionId)}/messages`, {',
        'sendClassroomSkill(`/api/agent/sessions/${encodeURIComponent(sessionId)}/messages`, {\n    recovery:picked?.recovery,');
      edit('      text,\n      ...(materials.length', '      text,\n      ...(picked?.camusSkillChoices ? {camusSkillChoices: picked.camusSkillChoices} : {}),\n      ...(materials.length');
      break;
    case 'composer-doc.ts':
      edit('const shown = text.startsWith(\'/\') ? source.skills.get(text.slice(1)) : undefined;',
        'const shown = text.startsWith(\'/\') ? source.skills.get(text.slice(1)) ?? packageLabel(text.slice(1)) : undefined;');
      // Formatting a prior handle must never register it in the live menu.
      edit('segmentSkillHandles(line, names)', 'segmentSkillHandles(line, [...names, ...packageHandles(line)])');
      result = "import {packageHandles,packageLabel} from '@camus/continuous/skill-choices.mjs';\n" + result;
      break;
    case 'use-skill-chip-names.ts':
      edit("'use client';", "'use client';\nimport {useClassroomGuidance} from '@camus/continuous/skill-selection.jsx';");
      edit('  const answered =', '  const guidance = useClassroomGuidance() as readonly {id:string;title:string}[];\n  const answered =');
      edit('    return new Map(list.map((skill) => [skill.name, skillTitle(skill, t) ?? skill.name]));',
        '    const labels = new Map(list.map((skill) => [skill.name, skillTitle(skill, t) ?? skill.name]));\n    for (const row of guidance) if (!labels.has(row.id)) labels.set(row.id, row.title);\n    return labels;');
      edit('  }, [answered, skills, t]);','  }, [answered, skills, t, guidance]);');
      break;
    case 'compose-extras.tsx':
      edit('/{skill.name}', '{("camusPackage" in skill && skill.camusPackage) ? "Camus" : "/" + skill.name}');
      edit("'use client';", "'use client';\nimport {useSkillSelection} from '@camus/continuous/skill-selection.jsx';");
      edit('  onPick,\n  onDismiss,', '  onPick: chooseNativeSkill,\n  onDismiss,');
      edit('  const matches = [...skills]', '  const {choose: onPick, notice, extend, commands} = useSkillSelection("classroom", filter, chooseNativeSkill);\n  const matches = [...(extend(skills) as AgentSkillInfo[])]');
      edit('{title}\n      </p>\n      <ul className="max-h-56', '{title}\n      </p>\n      {notice}\n      {commands(extend(skills),filter)}\n      <ul className="max-h-56');
      break;
    case 'ChatComposer.tsx':
      use("useDraftInput");
      edit('"use client";', '"use client";\nimport {useChatDraftSkills} from "@camus/continuous/skill-selection.jsx";');
      edit('  const doSend = useCallback(', '  const camusDraft = useChatDraftSkills(resourceSelection, resourceCatalog?.skills, onResourceSelectionChange);\n  const doSend = useCallback(');
      edit('      onSend(content);', '      if (camusDraft.blocked) return false;\n      onSend(content);');
      edit('      cancelDraftSave, enqueueDraftWrite, focusTextarea,', '      camusDraft.blocked, cancelDraftSave, enqueueDraftWrite, focusTextarea,');
      edit('    : !hasIntent\n', '    : !hasIntent || camusDraft.blocked\n');
      edit('?.skills.find((option) => option.id === id)?.name || id,', '?.skills.find((option) => option.id === id)?.name || camusDraft.label(id) || id,');
      edit('          <SelectedResources items={contextTreeItems}/>', '          {camusDraft.notice}\n          <SelectedResources items={contextTreeItems}/>');
      edit("  const inputHandleRef = useRef<ComposerInputHandle>(null);",
        "  const inputHandleRef = useRef<ComposerInputHandle>(null);\n  useDraftInput(inputHandleRef);");
      break;
    case 'ComposerTray.tsx':
      use('ConversationSkillPicker');
      edit('"use client";', '"use client";\nimport {HubProposal} from "@camus/continuous/hub-proposal.jsx";');
      edit('  const needle = query.trim().toLocaleLowerCase();',
        '  const {choose, notice, extend, commands} = useSkillSelection("tutor", JSON.stringify([query,selected]), (option: WorkspaceResourceOption, decision: {versionRef: string | null}) => onChange(addSkillSelection(selected,option,decision)));\n  const needle = query.trim().toLocaleLowerCase();');
      edit('"use client";', '"use client";\nimport {addSkillSelection} from "@camus/continuous/skill-choices.mjs";\nimport {useSkillSelection} from "@camus/continuous/skill-selection.jsx";');
      edit('  const rows = options.filter((option) =>', '  const visibleSkills = extend(options,selected) as WorkspaceResourceOption[];\n  const rows = visibleSkills.filter((option) =>');
      edit('{options.length >= SEARCH_FROM && (\n        <TraySearch value={query} onChange={setQuery} placeholder={t("composer.tray.searchSkills")}', '{visibleSkills.length >= SEARCH_FROM && (\n        <TraySearch value={query} onChange={setQuery} placeholder={t("composer.tray.searchSkills")}');
      edit('<TrayList label={t("Skills")} multi>', '{notice}\n      {commands(visibleSkills,query,selected,onNavigate)}\n      <TrayList label={t("Skills")} multi>');
      edit('onChange(checked ? selected.filter((id) => id !== option.id) : [...selected, option.id])',
        'checked ? onChange(selected.filter((id) => id !== option.id)) : choose(option)');
      edit('<SkillsMenu {...resources} placement={placement} />',
        '<ConversationSkillPicker count={resources.selection.skills.length} proposal={<HubProposal engine="tutor" selected={resources.selection.skills} options={resources.catalog.skills} onAdd={(option: WorkspaceResourceOption, decision: {versionRef: string}) => resources.onChange({...resources.selection,skills:addSkillSelection(resources.selection.skills,option,decision)})} />} fallback={<SkillsMenu {...resources} placement={placement} />}>\n' +
        '          {(close: () => void) => <SkillList options={resources.catalog.skills} selected={resources.selection.skills}\n' +
        '            onChange={(skills) => resources.onChange({ ...resources.selection, skills })} onNavigate={close} />}\n' +
        '        </ConversationSkillPicker>');
      break;
    default: throw Error('Unexpected Chat control adapter target');
  }
  return result;
};
