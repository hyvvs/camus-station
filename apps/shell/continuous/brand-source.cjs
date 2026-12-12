// Build-time presentation adapter. Native source, identities and user data stay native.
const path=require('node:path'),crypto=require('node:crypto'),{createRequire}=require('node:module');
const root=path.resolve(__dirname,'../../..'),ts=createRequire(path.join(root,'upstream/deeptutor/web/package.json'))('typescript');
const BRAND=/\b(?:Deep[ \t]*Tutor|DEEPTUTOR|OpenMAIC|MAIC[ \t]+Agent|agent[ \t]+MAIC|Dito)\b/,canonical=value=>value.replace(/\r\n/g,'\n'),hash=value=>crypto.createHash('sha256').update(canonical(value)).digest('hex');
function literals(source,filename){
 source=canonical(source);const tree=ts.createSourceFile(filename,source,ts.ScriptTarget.Latest,true,/x$/.test(filename)?ts.ScriptKind.TSX:ts.ScriptKind.TS),rows=[];
 const visit=node=>{if((ts.isStringLiteral(node)||ts.isNoSubstitutionTemplateLiteral(node)||ts.isJsxText(node)||ts.isTemplateHead(node)||ts.isTemplateMiddle(node)||ts.isTemplateTail(node))&&BRAND.test(node.text)){
  const parent=node.parent;rows.push({node,value:node.text,hash:hash(node.text),kind:ts.SyntaxKind[node.kind],parent:ts.SyntaxKind[parent.kind],line:tree.getLineAndCharacterOfPosition(node.getStart(tree)).line+1,translation:ts.isCallExpression(parent)&&parent.arguments[0]===node&&parent.expression.getText(tree)==='t'});
 }ts.forEachChild(node,visit);};visit(tree);return {tree,rows};
}
function transform(source,filename,manifest){
 source=canonical(source);const file=path.relative(root,filename).replaceAll('\\','/'),rules=manifest.entries.filter(r=>r.file===file&&r.action==='replace');
 if(!rules.length)return source;
 const {tree,rows}=literals(source,filename),edits=[],found=new Set();
 for(const row of rows){const rule=rules.find(r=>r.hash===row.hash);if(!rule)continue;found.add(rule.hash);edits.push({start:row.node.getStart(tree),end:row.node.end,text:ts.isJsxText(row.node)?rule.replacement:ts.isTemplateHead(row.node)||ts.isTemplateMiddle(row.node)||ts.isTemplateTail(row.node)?(ts.isTemplateHead(row.node)?'`':'}')+JSON.stringify(rule.replacement).slice(1,-1).replaceAll('`','\\`').replaceAll('${','\\${')+(ts.isTemplateTail(row.node)?'`':'${'):JSON.stringify(rule.replacement)});}
 for(const rule of rules)if(!found.has(rule.hash))throw new Error('Review changed Camus presentation input: '+file+':'+rule.line);
 for(const e of edits.sort((a,b)=>b.start-a.start))source=source.slice(0,e.start)+e.text+source.slice(e.end);
 return source;
}
module.exports={literals,transform,hash,canonical};
