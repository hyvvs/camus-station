"""Native grant-filtered catalogs; no Book open/resume or title-to-ID guesses."""
import unittest
import httpx
import test_material_resolution as material_fixture


class TutorCatalogTests(unittest.TestCase):
    native = material_fixture.MaterialResolutionTests.native
    pointer = material_fixture.MaterialResolutionTests.pointer
    call = material_fixture.MaterialResolutionTests.call

    def setUp(self):
        material_fixture.MaterialResolutionTests.setUp(self)
        self.bad_revision = False
        self.duplicate = False
        self.invalid = False

    def native_material(self, request):
        if request.url.path not in ('/api/reading/materials', '/api/books', '/api/knowledge-bases'):
            return material_fixture.MaterialResolutionTests.native_material(self, request)
        self.assertEqual(request.method, 'GET')
        self.assertEqual(request.headers['authorization'], 'Bearer synthetic.native.session')
        self.calls.append((request.url.host, request.url.path, dict(request.url.params)))
        if request.url.path in self.denied:
            return httpx.Response(self.denied[request.url.path])
        revision = True if self.bad_revision else 2 if request.url.params.get('dt_workspace') == 'study' else 1
        if request.url.path == '/api/reading/materials':
            value = [{'material_id': 'reading-1', 'revision': revision, 'byte_size': 42, 'unit_count': 3, 'mime': 'application/pdf', 'filename': 'synthetic-private-title'}]
        elif request.url.path == '/api/books':
            rows = [{'id': id, 'revision': revision, 'page_count': 4, 'chapter_count': 2, 'status': 'generating', 'title': 'synthetic-private-title'} for id in ('book-1', 'book-2')]
            value = {'books': rows + ([rows[0]] if self.duplicate else [])}
        else:
            value = [{'id': 'admin:kb:opaque:name', 'name': 'synthetic-private-title', 'available': False, 'statistics': {'files': 2}, 'status': 'needs_reindex', 'metadata': {'description': 'synthetic-private-description'}, 'path': 'synthetic-private-path'}]
        if self.invalid:
            value = {'unexpected': []}
        return httpx.Response(200, json=value)

    def test_ordered_all_native_kinds_strip_content_and_keep_version_meaning(self):
        refs = [self.pointer(kind='reading-material', id='reading-1'), self.pointer(kind='book', id='book-1'), self.pointer(kind='knowledge-base', id='admin:kb:opaque:name')]
        r = self.call(refs)
        self.assertEqual(r.status_code, 200, r.text)
        rows = r.json()['references']
        self.assertEqual([row['reference'] for row in rows], [r['reference'] for r in refs])
        self.assertEqual([row['version']['kind'] for row in rows], ['native-revision', 'native-revision', 'native-metadata'])
        self.assertFalse(rows[-1]['metadata']['available'])
        self.assertEqual(rows[-1]['metadata']['state'], 'needs_reindex')
        self.assertTrue(all(row['availability'] == 'registered' for row in rows))

    def test_books_use_one_catalog_per_scope_and_never_open_or_resume(self):
        r = self.call([self.pointer(kind='book', id=id) for id in ('book-1', 'book-2')])
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual([path for _, path, _ in self.calls], ['/api/books'])
        self.assertEqual([v['metadata']['state'] for v in r.json()['references']], ['generating', 'generating'])

    def test_native_scope_changes_version_without_aliasing_store(self):
        r = self.call([self.pointer(kind='reading-material', id='reading-1', scope=s) for s in ('', 'study')])
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual([v['version']['value'] for v in r.json()['references']], [1, 2])
        self.assertEqual(self.call([self.pointer(kind='book', id='book-1', scope=None)]).status_code, 400)

    def test_id_not_found_or_name_is_not_reinterpreted_as_resource(self):
        for kind, id in [('book', 'missing'), ('knowledge-base', 'synthetic-private-title'), ('reading-material', 'missing')]:
            self.assertEqual(self.call([self.pointer(kind=kind, id=id)]).status_code, 404)

    def test_original_catalog_denial_and_malformed_contract_fail_closed(self):
        for code in (401, 403, 404, 302):
            self.denied['/api/books'] = code
            self.assertEqual(self.call([self.pointer(kind='book', id='book-1')]).status_code, code if code in (401, 403, 404) else 502)
        self.denied.clear()
        self.bad_revision = True
        self.assertEqual(self.call([self.pointer(kind='book', id='book-1')]).status_code, 502)
        self.bad_revision = False
        self.duplicate = True
        self.assertEqual(self.call([self.pointer(kind='book', id='book-1')]).status_code, 502)
        self.duplicate = False
        self.invalid = True
        self.assertEqual(self.call([self.pointer(kind='reading-material', id='reading-1')]).status_code, 503)


if __name__ == '__main__':
    unittest.main()
