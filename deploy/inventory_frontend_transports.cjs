// Read-only source inventory. Lexical call sites are candidates, not a runtime call graph.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const {execFileSync} = require('node:child_process');
const root = path.resolve(__dirname, '..');
const ts = require(path.join(root, 'upstream/deeptutor/web/node_modules/typescript'));
const output = process.argv[2];
if (!output) throw new Error('Usage: node deploy/inventory_frontend_transports.cjs <output.json>');
const trees = {tutor: 'upstream/deeptutor/web/', classroom: 'upstream/openmaic/'};
const names = new Set(['fetch', 'apiFetch', 'requestJson', 'requestVoid', 'requestBlob', 'apiUrl', 'wsUrl', 'scopedUrl', 'WebSocket', 'EventSource', 'XMLHttpRequest']);
const transportNames = new Set(['fetch', 'apiFetch', 'requestJson', 'requestVoid', 'requestBlob', 'WebSocket', 'EventSource', 'XMLHttpRequest']);
const files = execFileSync('git', ['ls-files', '-z', '--', ...Object.values(trees)], {cwd: root}).toString().split('\0').filter(Boolean);
const report = {kind: 'Tracked application-source lexical transport candidates, including server files; not client reachability, runtime acceptance, full alias/dataflow or server-route coverage', typescript: ts.version, engines: {}};
for (const [engine, prefix] of Object.entries(trees)) {
  const sites = [], sources = {};
  let parsedFiles = 0, parseErrors = 0;
  for (const file of files) {
    const relative = file.slice(prefix.length);
    if (!file.startsWith(prefix) || !/\.[cm]?[jt]sx?$/.test(file) || !/^(app|components|context|features|hooks|i18n|lib|shared|utils)\//.test(relative) || /(^|\/)(__tests__|tests|fixtures|node_modules)\//.test(relative) || /\.(test|spec)\.[cm]?[jt]sx?$/.test(file)) continue;
    const content = fs.readFileSync(path.join(root, file), 'utf8');
    const source = ts.createSourceFile(file, content, ts.ScriptTarget.Latest, true);
    parsedFiles++; parseErrors += source.parseDiagnostics.length;
    const clientDirective = source.statements.some((s, i) => i < 3 && ts.isExpressionStatement(s) && ts.isStringLiteral(s.expression) && s.expression.text === 'use client');
    function visit(node) {
      if ((ts.isCallExpression(node) || ts.isNewExpression(node)) && node.arguments?.length) {
        const expression = node.expression;
        const name = ts.isIdentifier(expression) ? expression.text : ts.isPropertyAccessExpression(expression) && ts.isIdentifier(expression.expression) && ['window', 'globalThis'].includes(expression.expression.text) ? expression.name.text : null;
        if (names.has(name)) {
          const first = node.arguments[0];
          const literal = ts.isStringLiteral(first) || ts.isNoSubstitutionTemplateLiteral(first);
          const template = ts.isTemplateExpression(first);
          const value = literal ? first.text : template ? first.head.text : null;
          sites.push({source: file, line: source.getLineAndCharacterOfPosition(node.getStart(source)).line + 1, call: name, kind: transportNames.has(name) ? 'transport' : 'url-helper', clientDirective, argument: literal ? 'literal' : template ? 'template-prefix' : 'dynamic', path: value?.startsWith('/') ? value : null, externalLiteral: !!value && /^https?:\/\//.test(value)});
          sources[file] = crypto.createHash('sha256').update(content.replaceAll('\r\n', '\n')).digest('hex');
        }
      }
      ts.forEachChild(node, visit);
    }
    visit(source);
  }
  const byCall = {}, rootPaths = [...new Set(sites.filter(s => s.kind === 'transport' && s.argument === 'literal' && s.path?.startsWith('/api/')).map(s => s.path.split('?')[0]))].sort();
  for (const site of sites) byCall[site.call] = (byCall[site.call] || 0) + 1;
  report.engines[engine] = {parsedFiles, parseErrors, lexicalSites: sites.length, byCall, exactLiteralApiPaths: rootPaths, sourceLfSha256: sources, sites};
}
for (const info of Object.values(report.engines)) info.literalApiPathCandidates = [...new Set(info.sites.filter(site => site.argument === 'literal' && site.path?.startsWith('/api/')).map(site => site.path.split('?')[0]))].sort();
report.literalApiPathCandidateOverlap = report.engines.tutor.literalApiPathCandidates.filter(value => report.engines.classroom.literalApiPathCandidates.includes(value));
report.literalTransportPathOverlap = report.engines.tutor.exactLiteralApiPaths.filter(value => report.engines.classroom.exactLiteralApiPaths.includes(value));
fs.writeFileSync(path.resolve(output), JSON.stringify(report, null, 2) + '\n');
for (const [engine, info] of Object.entries(report.engines)) console.log(JSON.stringify({engine, parsedFiles: info.parsedFiles, parseErrors: info.parseErrors, lexicalSites: info.lexicalSites, byCall: info.byCall}));
console.log(JSON.stringify({literalTransportPathOverlap: report.literalTransportPathOverlap}));
if (Object.values(report.engines).some(value => value.parseErrors)) process.exitCode = 1;
