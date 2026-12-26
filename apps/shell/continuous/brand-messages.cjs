// System-owned templates only. Never apply to interpolated or learner data.
const brand=require('../lib/brand.json');
const names=/\b(?:Deep[ \t]*Tutor|OpenMAIC|MAIC[ \t]+Agent|(?:l['’])?agent[ \t]+MAIC|DEEPTUTOR)\b/g;
function brandText(value){
 // Preserve URLs, repository identifiers, inline code and literal package paths.
 return value.split(/(https?:\/\/[^\s<>"`]+|`[^`]*`|(?:[A-Za-z0-9_.-]+\/)+(?:DeepTutor|OpenMAIC)[A-Za-z0-9_.\/-]*)/g).map((part,i)=>i%2?part:part.replace(names,brand.name).replace(/\bDito\b/g,'Camus')).join('');
}
function brandMessages(value){
 if(typeof value==='string')return brandText(value);
 if(Array.isArray(value))return value.map(brandMessages);
 if(value&&typeof value==='object')return Object.fromEntries(Object.entries(value).map(([key,item])=>[key,brandMessages(item)]));
 return value;
}
module.exports={brandText,brandMessages};
