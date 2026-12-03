const {brandText}=require('./brand-messages.cjs');
// Called only for built-in system prose, never imported skills or learner pages.
function brandProse(value,{starter=false}={}){
 let fenced=false;return value.split('\n').map(line=>{
  if(line.startsWith('```')){fenced=!fenced;return line;}
  if(fenced||/^ {4}/.test(line)||/copyright|SPDX|license|版权所有/i.test(line))return line;
  if(starter&&line==='[DeepTutor Website](https://deeptutor.info)')return '[Camus Station repository](https://github.com/hyvvs/camus-station)';
  const result=brandText(line);return starter?result.replaceAll('#deeptutor-','#camus-station-').replaceAll('[deeptutor-doc]','[camus-doc]'):result;
 }).join('\n');
}
function skillDescription(skill){return skill.source==='builtin'?brandText(skill.description):skill.description;}
function skillContent(skill,content){return skill.source==='builtin'?brandProse(content):content;}
const systemTemplates=new Set(require('../lib/native-branding.json').systemTemplates.map(r=>r.template));
function systemText(value){return typeof value==='string'&&systemTemplates.has(value)?brandText(value):value;}
function builtinTools(tools){return tools.map(tool=>({...tool,description:systemText(tool.description),parameters:tool.parameters?.map(p=>({...p,description:systemText(p.description)})),hints:Object.fromEntries(Object.entries(tool.hints||{}).map(([locale,h])=>[locale,{...h,...Object.fromEntries(['short_description','when_to_use','input_format','guideline','note'].map(k=>[k,systemText(h[k])])),aliases:h.aliases?.map(a=>({...a,description:systemText(a.description)}))}]))}));}
module.exports={brandProse,skillDescription,skillContent,systemText,builtinTools};
