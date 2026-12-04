// Reproduce the checked-in wordmark outlines from existing pinned native assets.
// No system fonts, network downloads or additional dependencies are required.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),{createRequire}=require('node:module');
const repo=path.resolve(__dirname,'../../..'),r=createRequire(path.join(repo,'upstream/openmaic/package.json'));
const text=require('../lib/brand.json').shortName,fontPath=r.resolve('@fontsource/noto-sans/files/noto-sans-latin-600-normal.woff2');
const font=r('fontkit').openSync(fontPath),run=font.layout(text);let x=0,y=0;
const paths=run.glyphs.map((g,i)=>{const p=run.positions[i],v={d:g.path.toSVG(),x:x+p.xOffset,y:y+p.yOffset};x+=p.xAdvance;y+=p.yAdvance;return v;});
const data={text,font:'Noto Sans 600',source:'@fontsource/noto-sans',license:'SIL Open Font License 1.1',fontSha256:crypto.createHash('sha256').update(fs.readFileSync(fontPath)).digest('hex'),unitsPerEm:font.unitsPerEm,advance:x,paths};
fs.writeFileSync(path.join(repo,'apps/shell/lib/brand-wordmark.json'),JSON.stringify(data,null,2)+'\n');
