import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {transformSync} from 'esbuild';
import adapt from '../continuous/chat-controls-loader.cjs';

const native = new URL('../../../upstream/deeptutor/web/', import.meta.url);
for (const [file, markers] of Object.entries({
  'features/chat/components/ChatWorkspace':['<MainComposer>', 'focusInputRef={focusComposerRef}', 'queueWhileStreaming', 'inputPlaceholderCompletion={askHint}'],
  'components/chat/home/ComposerResources':['data-camus-materials', 't("Materials")','onOpenChange(true)', 'selectedCount'],
  'components/chat/home/ComposerTray':['ConversationSkillPicker','resources.selection.skills', 'resources.onChange', 'fallback={<SkillsMenu', 'TrayReuse', 'ConnectorsMenu'],
  'components/chat/home/AnswerModeMenu':['t("Personalization")','t("Preferences")','persona.onChange','PartnerLinkMenu'],
})) {
  test('adapt primary composer while preserving '+file,()=>{
    const resourcePath=file+'.tsx';
    const original=readFileSync(new URL(resourcePath,native),'utf8');
    const changed=adapt.call({resourcePath},original);
    transformSync(changed,{loader:'tsx'});
    for(const marker of markers)assert.ok(changed.includes(marker),marker);
    assert.throws(()=>adapt.call({resourcePath},original+original),/Review changed/);
  });
}
