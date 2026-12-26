const path=require('node:path'),fs=require('node:fs');
const root=path.resolve(__dirname,'../../..'),app=path.resolve(process.argv[2]||''),tutor=path.join(root,'upstream/deeptutor/web'),classroom=path.join(root,'upstream/openmaic');
const ts=require(path.join(tutor,'node_modules/typescript'));
function read(base){const file=path.join(base,'tsconfig.json');const config=ts.readConfigFile(file,ts.sys.readFile);if(config.error)throw new Error('Config read failed');return ts.parseJsonConfigFileContent(config.config,ts.sys,base);}
const own=read(app),nativeTutor=read(tutor),nativeClassroom=read(classroom);
own.options.paths={'@tutor/*':[tutor+'/*'],'@classroom/*':[classroom+'/*'],'@camus/*':[root+'/apps/shell/*'],'@native-tutor-workspace-scope':[tutor+'/lib/workspace-scope.ts']};own.options.baseUrl=app;
const options={...own.options,incremental:false,types:['node'],typeRoots:[path.join(classroom,'node_modules/@types')],noEmit:true};
const host=ts.createCompilerHost(options);host.getCurrentDirectory=()=>app;
const normalize=p=>p.replaceAll('\\','/').toLowerCase();
const t=normalize(tutor),c=normalize(classroom);
host.resolveModuleNames=(names,containing)=>names.map(name=>{
 const file=normalize(containing);const native=file.startsWith(t+'/')?nativeTutor:file.startsWith(c+'/')?nativeClassroom:own;
 if(native===nativeTutor&&name==='@/lib/workspace-scope')return ts.resolveModuleName(path.join(root,'apps/shell/continuous/tutor-workspace-scope'),containing,own.options,ts.sys).resolvedModule;
 if(native===nativeClassroom&&name==='@/lib/workbench/workspace-actions')return ts.resolveModuleName(path.join(root,'apps/shell/continuous/classroom-actions'),containing,own.options,ts.sys).resolvedModule;
 const sharedReact=/^react(?:\/|$)/.test(name);
 const resolved=ts.resolveModuleName(name,sharedReact?roots[0]:containing,sharedReact?own.options:native.options,ts.sys).resolvedModule;
 if(!resolved?.packageId)return resolved;
 const resolvedFile=normalize(resolved.resolvedFileName);
 const engine=resolvedFile.startsWith(t+'/')?'tutor':resolvedFile.startsWith(c+'/')?'classroom':null;
 // TypeScript otherwise redirects equal package/version ids across two separate
 // installs with different transitive dependencies (e.g. prosemirror-state).
 if(engine&&!/^(@types\/(react|node)|react(?:-dom)?|next)$/.test(resolved.packageId.name))
  return {...resolved,packageId:{...resolved.packageId,peerDependencies:(resolved.packageId.peerDependencies||'')+'+camus-'+engine}};
 return resolved;
});
host.resolveTypeReferenceDirectives=(names,containing)=>names.map(value=>{const name=typeof value==='string'?value:value.fileName;return ts.resolveTypeReferenceDirective(name,name==='node'?path.join(classroom,'type-probe.ts'):containing,options,ts.sys).resolvedTypeReferenceDirective;});
const roots=ts.sys.readDirectory(path.join(app,'app'),['.ts','.tsx','.js','.jsx']);roots.push(path.join(app,'next-env.d.ts'),path.join(root,'apps/shell/continuous/native-rsc.d.ts'));
for(const config of [nativeTutor,nativeClassroom])roots.push(...config.fileNames.filter(f=>f.endsWith('.d.ts')&&!f.replaceAll('\\','/').includes('/.next/')));
for(const base of [tutor,classroom]){
 const types=path.join(base,'types');if(fs.existsSync(types))for(const f of fs.readdirSync(types))if(f.endsWith('.d.ts'))roots.push(path.join(types,f));
}
const program=ts.createProgram(roots,options,host),diagnostics=ts.getPreEmitDiagnostics(program);
const result={sourceFiles:program.getSourceFiles().length,diagnostics:diagnostics.length,errors:diagnostics.map(d=>({file:d.file?.fileName.replaceAll('\\','/').replace(root.replaceAll('\\','/'),'<repo>'),code:d.code,message:ts.flattenDiagnosticMessageText(d.messageText,' ')}))};
fs.writeFileSync(path.join(app,'type-probe.json'),JSON.stringify(result,null,2));
console.log(JSON.stringify({sourceFiles:result.sourceFiles,diagnostics:result.diagnostics}));
process.exitCode=diagnostics.length?1:0;
