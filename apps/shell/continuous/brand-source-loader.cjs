const fs=require('node:fs'),path=require('node:path'),{transform,hash,canonical}=require('./brand-source.cjs');
const manifest=require('../lib/native-branding.json'),root=path.resolve(__dirname,'../../..');
module.exports=function(source){this.cacheable?.();const file=path.relative(root,this.resourcePath).replaceAll('\\','/'),edit=manifest.expressionEdits?.find(r=>r.file===file);
 if(edit&&hash(source)!==edit.sha256)throw new Error('Review changed native presentation expression: '+file);
 let result=transform(canonical(source),this.resourcePath,manifest);
 if(edit){for(const row of edit.changes){if(result.split(row.before).length!==2)throw new Error('Review changed native UI expression: '+file);let replacement=row.after;if(row.stylesheet){if(row.stylesheet!=='apps/shell/lib/export-player.css')throw new Error('Review native export stylesheet');const stylesheet=path.join(root,row.stylesheet);this.addDependency?.(stylesheet);replacement=replacement.replace('__CAMUS_EXPORT_STYLESHEET__',JSON.stringify(canonical(fs.readFileSync(stylesheet,'utf8'))));}result=result.replace(row.before,replacement);}if(edit.import)result=result.replace(/(["']use client["'];?)/,'$1\n'+edit.import);}
 return result;
};
