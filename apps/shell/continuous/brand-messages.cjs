// System-owned translation templates only. Never apply to interpolated/user data.
const names=/\b(?:DeepTutor|OpenMAIC|DEEPTUTOR)\b/g;
function brandText(value){
 // Documentation/download URLs retain their original technical destinations.
 return value.split(/(https?:\/\/[^\s<>"`]+|`[^`]*`)/g).map((part,i)=>i%2?part:part.replace(names,'Camus Station').replace(/\bDito\b/g,'Camus')).join('');
}
function brandMessages(value){
 if(typeof value==='string')return brandText(value);
 if(Array.isArray(value))return value.map(brandMessages);
 if(value&&typeof value==='object')return Object.fromEntries(Object.entries(value).map(([key,item])=>[key,brandMessages(item)]));
 return value;
}
module.exports={brandText,brandMessages};
