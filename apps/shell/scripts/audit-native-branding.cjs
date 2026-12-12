// Fail closed when an upstream update introduces unreviewed system branding.
const fs=require('node:fs'),path=require('node:path'),{literals,transform,hash}=require('../continuous/brand-source.cjs');
const root=path.resolve(__dirname,'../../..'),manifest=require('../lib/native-branding.json');
function audit(){const seen=new Set(),counts={files:0,replace:0,translation:0,preserve:0,adaptedModules:0},problems=[];
 const scan=dir=>{for(const entry of fs.readdirSync(dir,{withFileTypes:true})){
  if(['node_modules','.next','.git','api','locales'].includes(entry.name))continue;const filename=path.join(dir,entry.name);
  if(entry.isDirectory()){scan(filename);continue;}if(!/\.[jt]sx?$/.test(filename)||/(?:\.test|\.spec)\./.test(filename))continue;
  const file=path.relative(root,filename).replaceAll('\\','/'),source=fs.readFileSync(filename,'utf8'),adapted=manifest.adaptedModules.find(r=>r.file===file);
  if(adapted){if(hash(source)!==adapted.sha256)problems.push('Review changed adapted module: '+file);counts.adaptedModules++;continue;}
  const rows=literals(source,filename).rows;if(!rows.length)continue;counts.files++;transform(source,filename,manifest);
  for(const row of rows){const key=file+':'+row.hash;if(seen.has(key))continue;seen.add(key);const rule=manifest.entries.find(r=>r.file===file&&r.hash===row.hash);if(!rule){problems.push('Unreviewed native branding: '+file+':'+row.line);continue;}counts[rule.action]++;}
 }};
 for(const base of ['upstream/deeptutor/web','upstream/openmaic'])for(const part of ['app','components','features','lib']){const dir=path.join(root,base,part);if(fs.existsSync(dir))scan(dir);}
 for(const row of manifest.entries)if(!seen.has(row.file+':'+row.hash))problems.push('Stale presentation rule: '+row.file+':'+row.line);
 if(problems.length)throw new Error(problems.join('\n'));return counts;
}
module.exports={audit};if(require.main===module)console.log(JSON.stringify(audit()));
