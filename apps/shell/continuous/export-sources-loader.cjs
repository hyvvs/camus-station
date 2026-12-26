// Pin native exporters before adding references. Fail the build on version
// drift so new upstream layouts cannot silently lose citations or assets.
const {createHash} = require('node:crypto');
const {basename} = require('node:path');
const hashes = {
  'use-export-html.ts': '72dae8c8a9434ac7a6d66ec1d8c6798fbe62e9477bf75f6397fe8ce57beb2c79',
  'use-export-classroom.ts': '0912a0770f4ebad69f86c8db254d4012a5035f76f8cbed752f3349ed72744942',
  'use-export-pptx.ts': '608f4ca3900b2ac2cf59e8e564a252ad7c04f2ca73fe7a637e9faafac888dd95',
  'use-export-script.ts': 'dc260828902f5b3f97c77e2d30e1ab7a620a42c86a5f038e7fa98b3e2dc2a151',
};

module.exports = function exportSources(input) {
  const name = basename(this.resourcePath);
  let source = input.replace(/\r\n/g, '\n');
  if (createHash('sha256').update(source).digest('hex') !== hashes[name])
    throw Error('Review native export integration for ' + name);
  function patch(anchor, replacement) {
    if (source.split(anchor).length !== 2) throw Error('Review export anchor in ' + name);
    source = source.replace(anchor, replacement);
  }

  if (name === 'use-export-script.ts') {
    // Ordinary Markdown must still download synchronously in the user gesture.
    patch("      const scripts = collectSceneScripts(scenes, (order) => t('export.slideFallback', { order }));",
          "      const fallback = (order: number) => t('export.slideFallback', { order });\n" +
          "      const reading = scenes.some(isReading);\n" +
          "      let scripts = collectSceneScripts(scenes, fallback);");
    patch('if (scripts.length === 0)', 'if (!reading && scripts.length === 0)');
    patch("const isAsync = format === 'docx';", "const isAsync = reading || format === 'docx';");
    const file = '        const fileName = stage?.name';
    patch(file, [
      "        if (reading) {",
      "          const refs = await nativeEvidence(stage?.id, scenes, toast);",
      "          scripts = citedScripts(scenes, scripts, refs, format, fallback);",
      "          if (!scripts.length) {",
      "            toast.warning(t('export.nothingToExport'));",
      "            return;",
      "          }",
      "        }",
      file,
    ].join('\n'));
  } else if (name === 'use-export-html.ts') {
    patch('await buildStandaloneHtmlExport(stage, scenes, {',
          'await buildStandaloneHtmlExport(sharedLesson(stage), sharedLesson(offlineScenes(scenes, await nativeEvidence(stage.id, scenes, toast))), {');
  } else if (name === 'use-export-pptx.ts') {
    const create = '  const pptx = new PptxGen();';
    patch(create, create + '\n  const refs = await nativeEvidence(stageId, slideScenes, toast);' +
          '\n  slides = sharedLesson(slides);\n  slideScenes = sharedLesson(slideScenes);');
    patch('const notes = buildSpeakerNotes(scene);',
          "const notes = [buildSpeakerNotes(scene), refs.get(scene.id)?.locator].filter(Boolean).join('\\n\\n');");
  } else {
    // The snapshot is used for sharing as well as file downloads.
    patch("  const exportStage = stage;", "  const exportStage = sharedLesson(stage);");
    patch("  const exportScenes = documentScenes;", "  const exportScenes = sharedLesson(documentScenes);");
    patch("    manifest,\n    files,", "    manifest: sharedLesson(manifest),\n    files,");
    const manifest = "  zip.file('manifest.json', JSON.stringify(snapshot.manifest, null, 2));";
    patch(manifest, manifest + '\n' +
      '  const references = archiveReferences(scenes, await nativeEvidence(stage.id, scenes, toast));\n' +
      "  if (references) zip.file('Camus references.txt', references);");
  }
  return source + '\nimport {isReading, nativeEvidence, citedScripts, archiveReferences, offlineScenes, sharedLesson} from "@camus/continuous/export-sources.mjs";\n';
};
