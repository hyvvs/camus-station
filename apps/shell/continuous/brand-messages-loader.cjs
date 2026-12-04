const {brandMessages,brandText}=require('./brand-messages.cjs');
const manifest=require('../lib/native-branding.json');
module.exports=function(source){this.cacheable?.();const value=JSON.parse(source);
 if(this.resourcePath.replaceAll('\\','/').endsWith('/deeptutor/web/locales/en/app.json')){
  // Native trace counts use i18next's existing count argument.
  value['{{count}} tool calls_one']='{{count}} tool call';
  value['{{count}} tool calls_other']='{{count}} tool calls';
  for(const row of manifest.systemTemplates)if(!Object.hasOwn(value,row.template))value[row.template]=brandText(row.template);
  for(const row of manifest.entries)if(row.action==='translation'&&!Object.hasOwn(value,row.template))value[row.template]=brandText(row.template);
 }
 return JSON.stringify(brandMessages(value));
};
