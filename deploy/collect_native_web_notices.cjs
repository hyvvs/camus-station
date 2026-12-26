// Preserve original notice bytes from the immutable, already used dependency tree.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const root='/app/web/node_modules',out='/tmp/camus-web-notices';
fs.mkdirSync(out,{recursive:true});
const entries=[],buffers=[];let offset=0;
function walk(dir){for(const entry of fs.readdirSync(dir,{withFileTypes:true})){
 const file=path.join(dir,entry.name);
 if(entry.isDirectory())walk(file);
 else if(entry.isFile()&&/^(?:licen[cs]e|copying|copyright|notice)(?:[._-].*|$)/i.test(entry.name)){
  const body=fs.readFileSync(file),sha256=crypto.createHash('sha256').update(body).digest('hex');
  const name=path.relative(root,file).split(path.sep).join('/');
  const marker=Buffer.from('\n===== Original '+name+' SHA-256 '+sha256+' =====\n');
  buffers.push(marker,body,Buffer.from('\n'));offset+=marker.length;
  entries.push({name,sha256,offset,bytes:body.length});offset+=body.length+1;
 }
}}
walk(root);if(entries.length<100)throw Error('Expected the complete existing native dependency notices');
const body=Buffer.concat(buffers);fs.writeFileSync(path.join(out,'NOTICES.txt'),body);
fs.writeFileSync(path.join(out,'manifest.json'),JSON.stringify({entries,bytes:body.length,sha256:crypto.createHash('sha256').update(body).digest('hex'),scope:'Original existing native frontend dependency tree; no new install or dependency resolution'},null,2)+'\n');
console.log('PASS preserved '+entries.length+' original existing frontend notice files');
