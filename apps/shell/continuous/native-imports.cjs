// Build-only source aliases; native sources/locks remain original and independent.
const path = require('node:path');
module.exports.nativeImports = function nativeImports(config, {webpack}, root) {
  const tutor=path.join(root,'upstream/deeptutor/web'),classroom=path.join(root,'upstream/openmaic');
  config.module.rules.unshift({test:/[\\/]settings[\\/]progress[\\/]page\.tsx$/,include:[tutor],enforce:'pre',use:[path.join(root,'apps/shell/continuous/learner-settings-loader.cjs')]});
  config.module.rules.unshift({test:/[\\/](?:components[\\/]workbench[\\/](?:compose-extras|WorkbenchChat|ProLaunchPanel)\.tsx|lib[\\/]utils[\\/]fetch-event-source\.ts|lib[\\/]workbench[\\/](?:first-message-session|session-store|use-skill-chip-names|composer-doc)\.ts)$/,include:[classroom],enforce:'pre',use:[path.join(root,'apps/shell/continuous/chat-controls-loader.cjs')]});
  const scope=path.join(root,'apps/shell/continuous/tutor-workspace-scope.ts');
  config.resolve.alias={...config.resolve.alias,'@tutor':tutor,'@classroom':classroom,'@native-tutor-workspace-scope':path.join(tutor,'lib/workspace-scope.ts'),'@native-tutor-page-chrome':path.join(tutor,'components/layout/PageChrome.tsx'),'@native-tutor-starter-template':path.join(tutor,'app/(workspace)/co-writer/sampleTemplate.ts'),'@native-tutor-tooltip':path.join(tutor,'shared/ui/Tooltip.tsx'),'@native-tutor-settings-shared':path.join(tutor,'components/settings/shared.tsx')};
  config.module.rules.unshift({test:/\.json$/,include:[path.join(tutor,'locales'),path.join(classroom,'lib/i18n/locales'),path.join(classroom,'lib/i18n/workbench-locales')],type:'json',use:[path.join(root,'apps/shell/continuous/brand-messages-loader.cjs')]});
  config.module.rules.unshift({test:/\.[jt]sx?$/,include:[tutor,classroom],enforce:'pre',use:[path.join(root,'apps/shell/continuous/brand-source-loader.cjs')]});
  // Pre-loaders execute right to left. Verify the pinned original before adapting its editor.
  config.module.rules.unshift({test:/[\\/]components[\\/]memory[\\/]MemoryWorkbench\.tsx$/,include:[tutor],enforce:'pre',use:[path.join(root,'apps/shell/continuous/memory-editor-loader.cjs')]});
  config.module.rules.unshift({test:/[\\/]features[\\/]chat[\\/]messages[\\/]ChatMessageList\.tsx$/,include:[tutor],enforce:'pre',use:[path.join(root,'apps/shell/continuous/chat-sources-loader.cjs')]});
  config.module.rules.unshift({test:/[\\/](?:features[\\/]chat[\\/](?:components[\\/]ChatWorkspace|ChatStateAdapter)|components[\\/]chat[\\/]home[\\/](?:ComposerResources|ComposerTray|ChatComposer|AnswerModeMenu))\.tsx$/,include:[tutor],enforce:'pre',use:[path.join(root,'apps/shell/continuous/chat-controls-loader.cjs')]});
  config.module.rules.unshift({test:/[\\/]components[\\/]chat[\\/]use-chat-sessions\.ts$/,include:[classroom],enforce:'pre',use:[path.join(root,'apps/shell/continuous/course-loader.cjs')]});
  config.module.rules.unshift({test:/[\\/]lib[\\/]export[\\/]use-export-(?:script|pptx|classroom|html)\.ts$/,include:[classroom],enforce:'pre',use:[path.join(root,'apps/shell/continuous/export-sources-loader.cjs')]});
  config.module.rules.unshift({test:/[\\/]components[\\/](?:space[\\/]learning[\\/](?:ObjectiveDetail|ModuleOutline|LearningBoard)|scene-renderers[\\/]quiz-view)\.tsx$/,include:[tutor,classroom],enforce:'pre',use:[path.join(root,'apps/shell/continuous/learning-review-loader.cjs')]});
  config.module.rules.unshift({test:/[\\/]lib[\\/]quiz[\\/]runtime\.ts$/,include:[classroom],enforce:'pre',use:[path.join(root,'apps/shell/continuous/learning-review-loader.cjs')]});
  const normalize=value=>value.replaceAll('\\','/').toLowerCase();
  config.plugins.push(new webpack.NormalModuleReplacementPlugin(/^(?:@\/|\.{1,2}\/)/,resource=>{
    const context=normalize(resource.context),t=normalize(tutor),c=normalize(classroom);
    const base=context===t||context.startsWith(t+'/')?tutor:context===c||context.startsWith(c+'/')?classroom:null;
    if(!base)return;
    const local=resource.request.startsWith('@/')?path.join(base,resource.request.slice(2)):path.resolve(resource.context,resource.request);
    if(base===tutor && resource.request==='@/components/settings/SettingsPageContent'){
      resource.request=path.join(root,'apps/shell/continuous/tutor-settings-content.jsx');return;
    }
    // Bridge only the workbench's controlled dialog. The original component
    // remains the sole owner of settings, provider drafts and saving.
    if(base===classroom && normalize(resource.context)===normalize(path.join(classroom,'components/workbench/workspace')) &&
       normalize(local)===normalize(path.join(classroom,'components/settings'))){
      resource.request=path.join(root,'apps/shell/continuous/workbench-settings.jsx');return;
    }
    if(base===tutor&&normalize(local).replace(/\.tsx?$/,'')===normalize(path.join(tutor,'components/settings/shared'))){resource.request=path.join(root,'apps/shell/continuous/tutor-settings-shared.jsx');return;}
    if(base===tutor&&normalize(local).replace(/\.tsx?$/,'')===normalize(path.join(tutor,'shared/ui/Tooltip'))){resource.request=path.join(root,'apps/shell/continuous/tutor-tooltip.jsx');return;}
    if(base===tutor&&normalize(local).replace(/\.tsx?$/,'')===normalize(path.join(tutor,'app/(workspace)/co-writer/sampleTemplate'))){resource.request=path.join(root,'apps/shell/continuous/brand-starter-template.mjs');return;}
    if(base===tutor&&normalize(local).replace(/\.tsx?$/,'')===normalize(path.join(tutor,'lib/workspace-scope'))){resource.request=scope;return;}
    if(base===tutor&&normalize(local).replace(/\.tsx?$/,'')===normalize(path.join(tutor,'components/layout/PageChrome'))){resource.request=path.join(root,'apps/shell/continuous/tutor-page-chrome.jsx');return;}
    if(base===classroom&&normalize(local).replace(/\.tsx?$/,'')===normalize(path.join(classroom,'lib/workbench/workspace-actions'))){resource.request=path.join(root,'apps/shell/continuous/classroom-actions.ts');return;}
    if(resource.request.startsWith('@/'))resource.request=local;
  }));
  return config;
};
