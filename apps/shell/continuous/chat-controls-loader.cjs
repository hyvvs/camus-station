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
      edit('"use client";', '"use client";\nimport {retainSkillChoices,skillTurnCommand} from "@camus/continuous/skill-choices.mjs";');
      edit('resourceSelection: action.selection,',
        'resourceSelection: {...action.selection, skills:retainSkillChoices(session.resourceSelection.skills,action.selection.skills)},');
      edit('resourceSelection: {skills:[...effectiveResources.skills],mcp:',
        'resourceSelection: {skills:retainSkillChoices(effectiveResources.skills,[...effectiveResources.skills]),mcp:');
      edit('      const originalRequest = replaySnapshot?.submissionRequest;',
        '      command = skillTurnCommand(command, effectiveResources.skills);\n      const originalRequest = replaySnapshot?.submissionRequest;');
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
    case 'compose-extras.tsx':
      edit("'use client';", "'use client';\nimport {useSkillSelection} from '@camus/continuous/skill-selection.jsx';");
      edit('  onPick,\n  onDismiss,', '  onPick: chooseNativeSkill,\n  onDismiss,');
      edit('  const matches = [...skills]', '  const {choose: onPick, notice} = useSkillSelection("classroom", filter, chooseNativeSkill);\n  const matches = [...skills]');
      edit('{title}\n      </p>\n      <ul className="max-h-56', '{title}\n      </p>\n      {notice}\n      <ul className="max-h-56');
      break;
    case 'ComposerTray.tsx':
      use('ConversationSkillPicker');
      edit('  const needle = query.trim().toLocaleLowerCase();',
        '  const {choose, notice} = useSkillSelection("tutor", JSON.stringify([query,selected]), (option: WorkspaceResourceOption, decision: {versionRef: string | null}) => onChange(addSkillSelection(selected,option,decision)));\n  const needle = query.trim().toLocaleLowerCase();');
      edit('"use client";', '"use client";\nimport {addSkillSelection} from "@camus/continuous/skill-choices.mjs";\nimport {useSkillSelection} from "@camus/continuous/skill-selection.jsx";');
      edit('<TrayList label={t("Skills")} multi>', '{notice}\n      <TrayList label={t("Skills")} multi>');
      edit('onChange(checked ? selected.filter((id) => id !== option.id) : [...selected, option.id])',
        'checked ? onChange(selected.filter((id) => id !== option.id)) : choose(option)');
      edit('<SkillsMenu {...resources} placement={placement} />',
        '<ConversationSkillPicker count={resources.selection.skills.length} fallback={<SkillsMenu {...resources} placement={placement} />}>\n' +
        '          {(close: () => void) => <SkillList options={resources.catalog.skills} selected={resources.selection.skills}\n' +
        '            onChange={(skills) => resources.onChange({ ...resources.selection, skills })} onNavigate={close} />}\n' +
        '        </ConversationSkillPicker>');
      break;
    default: throw Error('Unexpected Chat control adapter target');
  }
  return result;
};
