// Build-only source aliases; native sources/locks remain original and independent.
const path = require('node:path');
module.exports.nativeImports = function nativeImports(config, {webpack}, root) {
  const tutor=path.join(root,'upstream/deeptutor/web'),classroom=path.join(root,'upstream/openmaic');
  const scope=path.join(root,'apps/shell/continuous/tutor-workspace-scope.ts');
  config.resolve.alias={...config.resolve.alias,'@tutor':tutor,'@classroom':classroom,'@native-tutor-workspace-scope':path.join(tutor,'lib/workspace-scope.ts'),'@native-tutor-page-chrome':path.join(tutor,'components/layout/PageChrome.tsx')};
  config.module.rules.unshift({test:/\.json$/,include:[path.join(tutor,'locales'),path.join(classroom,'lib/i18n/locales'),path.join(classroom,'lib/i18n/workbench-locales')],type:'json',use:[path.join(root,'apps/shell/continuous/brand-messages-loader.cjs')]});
  const normalize=value=>value.replaceAll('\\','/').toLowerCase();
  config.plugins.push(new webpack.NormalModuleReplacementPlugin(/^(?:@\/|\.{1,2}\/)/,resource=>{
    const context=normalize(resource.context),t=normalize(tutor),c=normalize(classroom);
    const base=context===t||context.startsWith(t+'/')?tutor:context===c||context.startsWith(c+'/')?classroom:null;
    if(!base)return;
    const local=resource.request.startsWith('@/')?path.join(base,resource.request.slice(2)):path.resolve(resource.context,resource.request);
    if(base===tutor&&normalize(local).replace(/\.tsx?$/,'')===normalize(path.join(tutor,'lib/workspace-scope'))){resource.request=scope;return;}
    if(base===tutor&&normalize(local).replace(/\.tsx?$/,'')===normalize(path.join(tutor,'components/layout/PageChrome'))){resource.request=path.join(root,'apps/shell/continuous/tutor-page-chrome.jsx');return;}
    if(base===classroom&&normalize(local).replace(/\.tsx?$/,'')===normalize(path.join(classroom,'lib/workbench/workspace-actions'))){resource.request=path.join(root,'apps/shell/continuous/classroom-actions.ts');return;}
    if(resource.request.startsWith('@/'))resource.request=local;
  }));
  return config;
};
