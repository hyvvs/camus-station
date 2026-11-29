import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { navigation, linkFor } from '../lib/navigation.mjs';

test('all navigation links go to the configured real upstream origins', () => {
  const origins = { deeptutor: 'http://127.0.0.1:3782', openmaic: 'http://127.0.0.1:3000' };
  assert.deepEqual(navigation.map((section) => section.id), ['tutor', 'classroom']);
  for (const section of navigation) {
    for (const entry of section.entries) {
      const link = new URL(linkFor(origins[section.app], entry.path));
      assert.equal(link.origin, origins[section.app]);
      assert.equal(link.pathname, entry.path);
    }
  }
});

test('navigation refuses protocol-relative and other untrusted paths', () => {
  for (const path of ['//evil.invalid', 'https://evil.invalid/', 'relative/path', '/back\\slash']) {
    assert.throws(() => linkFor('http://127.0.0.1:3000', path));
  }
});

test('listed routes have real page modules at the pinned source tags', () => {
  const sourceFiles = {
    deeptutor: {
      '/chat': 'web/app/(workspace)/chat/page.tsx',
      '/learning': 'web/app/(workspace)/learning/page.tsx',
      '/learning/reading': 'web/app/(workspace)/learning/reading/page.tsx',
      '/learning/books': 'web/app/(workspace)/learning/books/page.tsx',
      '/learning/practice': 'web/app/(workspace)/learning/practice/page.tsx',
      '/knowledge-bases': 'web/app/(utility)/knowledge-bases/page.tsx',
      '/co-writer': 'web/app/(workspace)/co-writer/page.tsx',
      '/memory': 'web/app/(utility)/memory/page.tsx',
      '/kanban': 'web/app/(workspace)/kanban/page.tsx',
      '/settings': 'web/app/(settings)/settings/page.tsx',
      '/space/skills': 'web/app/(utility)/space/skills/page.tsx',
    },
    openmaic: {
      '/': 'app/page.tsx',
      '/workspace': 'app/workspace/page.tsx',
    },
  };
  for (const section of navigation) {
    for (const entry of section.entries) {
      const relativeFile = sourceFiles[section.app][entry.path];
      assert.ok(relativeFile, `No source path mapped for ${section.app} ${entry.path}`);
      const source = fileURLToPath(new URL(`../../../upstream/${section.app}/${relativeFile}`, import.meta.url));
      assert.ok(existsSync(source), `Pinned source does not contain ${source}`);
    }
  }
  const skillSource = fileURLToPath(new URL(
    '../../../upstream/deeptutor/web/app/(utility)/space/skills/page.tsx', import.meta.url,
  ));
  assert.ok(existsSync(skillSource));
});
