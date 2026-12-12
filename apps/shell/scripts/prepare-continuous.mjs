// Reproducible, opt-in composition. Generates only first-party route adapters;
// original native pages, nested layouts, locks and runtimes stay in place.
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {readFile,mkdir,writeFile,readdir,cp,symlink,stat} from 'node:fs/promises';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../../..');
const args=process.argv.slice(2),option=name=>args[args.indexOf(name)+1];
if(!args.includes('--out')||!args.includes('--assets'))throw new Error('--out and --assets are required');
const out=path.resolve(root,option('--out')),assets=path.resolve(root,option('--assets'));
const artifacts=path.join(root,'.phase0-artifacts')+path.sep;
if(!out.startsWith(artifacts)||out===assets||!assets.startsWith(artifacts))throw new Error('Use an isolated artifact directory');
try{await stat(out);throw new Error('Output already exists');}catch(e){if(e.code!=='ENOENT')throw e;}
const manifest=JSON.parse(await readFile(path.join(assets,'manifest.json'),'utf8'));
if(!manifest.images?.tutor?.cssSha256||!manifest.images?.classroom?.cssSha256)throw new Error('Missing immutable asset provenance');
// Build the shared stylesheet from this checkout, never a stale public cache.
await import('./build-desktop.mjs');
await mkdir(out,{recursive:true});
async function write(file,text){const target=path.join(out,file);await mkdir(path.dirname(target),{recursive:true});await writeFile(target,text,'utf8');}
async function files(dir){const result=[];for(const e of await readdir(dir,{withFileTypes:true})){if(e.name==='node_modules'||e.name.startsWith('.'))continue;const p=path.join(dir,e.name);if(e.isDirectory())result.push(...await files(p));else result.push(p);}return result;}
const owners=[],nativeInputs=[];
const relative=p=>path.relative(root,p).replaceAll('\\','/');
const routePath=rel=>'/'+rel.split('/').filter(p=>!p.startsWith('(')).slice(0,-1).join('/');
function pattern(route){return '^'+route.split('/').map(p=>p.startsWith('[')?'[^/]+':p.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).join('/')+'/?$';}
async function adapter(engine,source,slot,routeOverride){
 const nativeBase=path.join(root,engine==='tutor'?'upstream/deeptutor/web/app':'upstream/openmaic/app');
 const rel=path.relative(nativeBase,source).replaceAll('\\','/');
 const dest='app/@'+slot+'/'+(routeOverride||rel);
 const alias=engine==='tutor'?'@tutor/app/':'@classroom/app/';
 await write(dest,`export {default} from ${JSON.stringify(alias+rel.replace(/\.[^.]+$/,''))};\n`);
 nativeInputs.push({engine,source:relative(source),adapter:dest});
 if(path.basename(source).startsWith('page.'))owners.push({engine,path:routePath(routeOverride||rel)});
}
for(const engine of ['tutor','classroom']){
 const dir=path.join(root,engine==='tutor'?'upstream/deeptutor/web/app':'upstream/openmaic/app');
 for(const source of await files(dir)){
  const rel=path.relative(dir,source).replaceAll('\\','/');
  if(!/\/(?:page|layout|loading|error|not-found)\.[jt]sx?$/.test('/'+rel)||rel==='layout.tsx'||rel.startsWith('api/'))continue;
  if(engine==='tutor'){
   if(rel.startsWith('(auth)/')||rel==='(workspace)/page.tsx'||rel==='(settings)/settings/page.tsx')continue;
   await adapter(engine,source,'tutor');
  }else{
   if(rel==='page.tsx')continue;
   if(['workspace/page.tsx','workbench/new/page.tsx','pbl-v3/page.tsx','project-workspace/[workspaceId]/page.tsx'].includes(rel))continue;
   await adapter(engine,source,'classroom');
  }
 }
}
const shell=path.join(root,'apps/shell/app');
for(const source of await files(shell)){
 const rel=path.relative(shell,source).replaceAll('\\','/');
 if(!rel.endsWith('page.jsx')||['sign-in/page.jsx','settings/appearance/page.jsx'].includes(rel))continue;
 await write('app/@shell/'+rel,`export {default} from ${JSON.stringify('@camus/app/'+rel.replace(/\.jsx$/,''))};\n`);
 owners.push({engine:'shell',path:routePath(rel)});
}
const classroomPages={
 'classroom/page.jsx':'NativeClassroomHome',
 'workspace/page.jsx':'NativeWorkbenchPage',
 'workbench/new/page.jsx':'NativeWorkbenchBridge',
 'pbl-v3/page.jsx':'NativePblPage',
 'project-workspace/[workspaceId]/page.jsx':'NativeProjectPage',
};
for(const [file,name] of Object.entries(classroomPages)){
 await write('app/@classroom/'+file,`export {${name} as default} from '@camus/continuous/${name.includes('Pbl')||name.includes('Project')?'native-sandbox-pages':'native-classroom-pages'}.jsx';\n`);
 owners.push({engine:'classroom',path:routePath(file)});
}
// Exact first-party Settings routes win over the original native dynamic section.
owners.sort((a,b)=>a.path.includes('[')-b.path.includes('[')||b.path.length-a.path.length);
const nativeActions=JSON.parse(await readFile(path.join(assets,'classroom/actions.json'),'utf8'));
if(Object.entries(nativeActions).length!==1||!Object.entries(nativeActions).every(([id,value])=>/^[a-f0-9]{42}$/.test(id)&&value.filename==='lib/workbench/workspace-actions.ts'&&value.exportedName==='deleteWorkspaceSession'))throw new Error('Review changed native Server Action inventory');
await write('native-actions.json',JSON.stringify(nativeActions,null,2));
await write('routes.json',JSON.stringify({owners:owners.map(row=>({...row,pattern:pattern(row.path)})),nativeInputs},null,2));
for(const slot of ['shell','tutor','classroom'])await write('app/@'+slot+'/default.jsx','export default function Empty(){return null;}\n');
// A primary leaf anchors metadata on every real URL; the native parallel
// slots still own the visible pages and their retained layout/state trees.
for(const route of new Set(owners.map(row=>row.path)))await write('app'+route+'/page.jsx','export default function RouteAnchor(){return null;}\n');
await write('app/default.jsx','export default function Empty(){return null;}\n');
await write('app/page.jsx','export default function Empty(){return null;}\n');
for(const route of ['sign-in','login','register'])await write('app/'+route+'/page.jsx',`import {redirect} from 'next/navigation';export default function LegacyEntry(){redirect('/');}\n`);
await write('app/healthz/route.js',`export function GET(){return Response.json({status:'ok',frontend:'continuous'});}\n`);
await write('app/layout.jsx',`import {headers,cookies} from 'next/headers';
import {ContinuousRoot} from '@camus/continuous/continuous-root.jsx';
import {readConfig} from '@camus/lib/config.mjs';
import {desktopNavigation} from '@camus/lib/navigation.mjs';
import {BRAND,BRAND_ICONS} from '@camus/lib/brand.mjs';
import {loadLocaleResource} from '@classroom/lib/i18n/load-resource';
import {LOCALE_COOKIE,resolveRequestLocale} from '@classroom/lib/i18n/resolve-locale';
import {identifyRequestDevice} from '@classroom/lib/adaptive/request-device';
import routes from '../routes.json';
export const dynamic='force-dynamic';
export const metadata={title:{default:BRAND.name,template:'%s · '+BRAND.name},applicationName:BRAND.name,icons:BRAND_ICONS,robots:{index:false,follow:false}};
export const viewport={width:'device-width',initialScale:1,interactiveWidget:'resizes-content'};
export default async function Layout({children,shell,tutor,classroom}){
 const [h,c]=await Promise.all([headers(),cookies()]);
 const locale=resolveRequestLocale({cookie:c.get(LOCALE_COOKIE)?.value,acceptLanguage:h.get('accept-language')});
 const resources=await loadLocaleResource(locale),device=identifyRequestDevice(h.get('user-agent'));
 const config=readConfig();if(!config.continuousFrontend)throw new Error('Continuous frontend requires explicit operator opt-in');
 return <html lang={locale} data-merge-native="shell" data-merge-continuous="true" suppressHydrationWarning><head>
 <meta name="color-scheme" content="dark light"/><script src="/desktop/boot.js"/>
 <link rel="preload" as="style" href="/native-assets/tutor/native.css"/>
 <link rel="preload" as="style" href="/native-assets/classroom/native.css"/>
 <link rel="stylesheet" data-native-style="tutor" href="/native-assets/tutor/native.css" media="not all"/>
 <link rel="stylesheet" data-native-style="classroom" href="/native-assets/classroom/native.css" media="not all"/>
 <link rel="stylesheet" href="/desktop/native.css"/>
 </head><body suppressHydrationWarning><ContinuousRoot navigation={desktopNavigation(config)} routeOwners={routes.owners} tutor={tutor} classroom={classroom} locale={locale} resources={resources} initialMobileLayout={device.initialMobileLayout}>{shell}{children}</ContinuousRoot></body></html>;
}
`);
await write('package.json',JSON.stringify({name:'@camus/continuous',private:true,version:'0.1.0',scripts:{build:'next build --webpack',start:'next start --hostname 127.0.0.1'},dependencies:{}},null,2));
// Packages remain independently locked. The composition uses the native Tutor
// Next toolchain; native issuers resolve their own package versions.
await symlink(path.join(root,'upstream/deeptutor/web/node_modules'),path.join(out,'node_modules'),process.platform==='win32'?'junction':'dir');
await write('next.config.js',`const path=require('node:path');
const root=${JSON.stringify(root)};
const {nativeImports}=require(path.join(root,'apps/shell/continuous/native-imports.cjs'));
module.exports={poweredByHeader:false,experimental:{cpus:2,externalDir:true,optimizePackageImports:['@openmaic/storage']},typescript:{ignoreBuildErrors:true},webpack(config,options){
 nativeImports(config,options,root);
 config.resolve.alias['@camus']=path.join(root,'apps/shell');
 config.resolve.alias['next']=path.join(root,'upstream/deeptutor/web/node_modules/next');
 config.plugins.push(new options.webpack.NormalModuleReplacementPlugin(/(?<!\\.module)\\.css$/,resource=>{
  const base=resource.context.replaceAll('\\\\','/');
  if(base.includes('/upstream/deeptutor/web/')||base.includes('/upstream/openmaic/'))resource.request=path.join(root,'apps/shell/continuous/compiled-native.css');
 }));
 return config;
},async headers(){return [{source:'/:path*',headers:[{key:'X-Content-Type-Options',value:'nosniff'},{key:'Referrer-Policy',value:'strict-origin-when-cross-origin'},{key:'X-Frame-Options',value:'DENY'}]}];}};
`);
await write('next-env.d.ts','/// <reference types="next" />\n/// <reference types="next/image-types/global" />\n');
await write('tsconfig.json',JSON.stringify({compilerOptions:{target:'ES2020',lib:['dom','dom.iterable','esnext'],allowJs:true,skipLibCheck:true,strict:true,noEmit:true,esModuleInterop:true,module:'esnext',moduleResolution:'bundler',resolveJsonModule:true,isolatedModules:true,jsx:'react-jsx',plugins:[{name:'next'}]},include:['**/*.ts','**/*.tsx','.next/types/**/*.ts'],exclude:['node_modules']},null,2));
const targetPublic=path.join(out,'public');await mkdir(targetPublic,{recursive:true});
// Public files retain their original root URLs. Any different collision fails
// for review rather than silently discarding an upstream functional asset.
const hashes=new Map(),collisions=[];
const {createHash}=await import('node:crypto');
for(const engine of ['tutor','classroom']){
 const input=path.join(assets,engine);
 await cp(path.join(input,'static'),path.join(targetPublic,'native-assets',engine,'_next/static'),{recursive:true});
 await cp(path.join(input,'public'),path.join(targetPublic,'native-assets',engine),{recursive:true});
 await cp(path.join(input,'native.css'),path.join(targetPublic,'native-assets',engine,'native.css'));
 for(const file of await files(path.join(input,'public'))){
  const rel=path.relative(path.join(input,'public'),file),hash=createHash('sha256').update(await readFile(file)).digest('hex');
  if(hashes.has(rel)&&hashes.get(rel)!==hash){collisions.push(rel);continue;}
  hashes.set(rel,hash);const dest=path.join(targetPublic,rel);await mkdir(path.dirname(dest),{recursive:true});await cp(file,dest);
 }
}
// Generated host assets are canonical chrome/branding only; never native code.
await cp(path.join(root,'apps/shell/public'),targetPublic,{recursive:true,force:true});
// Legacy native image URLs remain valid but serve the canonical Camus identity.
const presentation=JSON.parse(await readFile(path.join(root,'apps/shell/lib/native-branding.json'),'utf8'));
for(const row of presentation.assets) for(const prefix of ['', 'native-assets/tutor/','native-assets/classroom/']){
 const dest=path.join(targetPublic,prefix,row.path);await mkdir(path.dirname(dest),{recursive:true});
 await cp(path.join(targetPublic,'desktop/brand',row.canonical),dest);
}
await write('brand-assets.json',JSON.stringify(presentation.assets,null,2));
if(collisions.length)throw new Error('Different native public assets collide: '+collisions.join(', '));
await write('asset-collisions.json',JSON.stringify(collisions,null,2));
await write('inputs.json',JSON.stringify({kind:'Opt-in continuous frontend build, not installed acceptance',nativeAssets:manifest,routeCount:owners.length,collisions},null,2));
console.log(JSON.stringify({output:out,routes:owners.length,assetCollisions:collisions}));
