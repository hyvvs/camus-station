"""Exercise source identity with real native files in check_fresh_runtime's synthetic project."""
import hashlib
import json
from pathlib import Path
import subprocess
from urllib.parse import quote


def prepare(request, csrf, documents=False, standard_documents=False):
    root = Path(__file__).resolve().parents[2]
    pdf = subprocess.check_output(["node", "-e",
        "process.stdout.write(require('./apps/shell/scripts/check-native-documents.cjs').syntheticPdf())"],
        cwd=root, timeout=20)
    if documents:
        from check_document_jobs import book
        pdf = book()
    expected = hashlib.sha256(pdf).hexdigest()

    def post(path, value):
        status, body = request('POST', path, json.dumps(value).encode(), {'X-CSRF-Token': csrf})
        assert status == 200, (path, status)
        return json.loads(body)

    def upload(workspace, data=pdf, filename="source.pdf", mime="application/pdf"):
        boundary = 'camus-source-35'
        content = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
                   f'Content-Type: {mime}\r\n\r\n').encode() + data
        for field, value in [('filename',filename), ('mime_type',mime)]:
            content += f'\r\n--{boundary}\r\nContent-Disposition: form-data; name="{field}"\r\n\r\n{value}'.encode()
        content += f'\r\n--{boundary}--\r\n'.encode()
        status, body = request('POST', '/native/tutor/files/library/?dt_workspace='+quote(workspace,safe=''),
                               content, {'Content-Type':'multipart/form-data; boundary='+boundary})
        assert status == 200, ('library upload',status)
        file = json.loads(body)
        assert file['sha256'] == hashlib.sha256(data).hexdigest()
        return dict(reference=dict(engine='tutor',kind='file',id=file['id']),
                    workspace=dict(engine='tutor',kind='workspace',id=workspace))

    scope = post('/native/tutor/api/settings/workspace/registrations',{'name':'Source identity fixture'})
    general = upload('')
    assert upload('') == general, "Duplicate bytes must reuse the native file"
    scoped = upload(scope['workspace']['workspace_id'])
    status, data = request('POST','/api/materials?extract=false',pdf,
                           {'Content-Type':'application/pdf','X-Material-Filename':'source.pdf'})
    assert status == 201, ('Classroom upload',status)
    lesson = dict(reference=dict(engine='classroom',kind='material',id=json.loads(data)['materialId']),workspace=None)
    context = dict(reference=general['workspace'], workspace=None)
    base = '/gateway/study-context'
    status, data = request('GET',base)
    assert status == 200
    selected = post(base+'/select', dict(context,revision=json.loads(data)['revision']))
    # Search existing originals from both stores without creating a Reading
    # copy. Equal file names and bytes still have independent grants.
    if documents:
        data = b"Spectroscope calibration for laboratory instruments."
        library = upload('', data, "lab.txt", "text/plain")
        status, response = request('POST','/api/materials?extract=false',data,
                                   {'Content-Type':'text/plain','X-Material-Filename':'lab.txt'})
        assert status == 201, ('Classroom text upload',status)
        classroom = dict(reference=dict(engine='classroom',kind='material',id=json.loads(response)['materialId']),
                         workspace=None)
        library_path = base+'/materials/library/'
        citations = set()
        for pointer in [library, classroom]:
            target = dict(context=context, revision=selected['revision'],
                          selection=dict(mode='selected',references=[pointer]))
            captured = post(library_path+'capture',target)['sources'][0]

            def read(action, **options):
                doc = dict(sourceId=captured['sourceId'],versionId=captured['versionId'],options=options)
                return post(library_path+'documents/'+action,dict(target,document=doc))

            queued = read("prepare")
            sha = hashlib.sha256(data).hexdigest()
            assert queued["unit"] == "section" and queued["sha256"] == sha
            assert read("step",sha256=sha,cursor=queued["cursor"])["state"] == "ready"
            hit = read("search",sha256=sha,query="calibration")["hits"][0]
            proof = {k:hit[k] for k in ("first","last","page","start","quote","citationId")}
            assert read("verify",sha256=sha,**proof)["text"].strip() == data.decode()
            citations.add(hit["citationId"])
        assert len(citations) == 2
    references = [scoped,lesson,general]
    if documents:
        parts = (b'--reading-pdf\r\nContent-Disposition: form-data; name="file"; filename="source.pdf"\r\n'
                 b'Content-Type: application/pdf\r\n\r\n' + pdf + b'\r\n--reading-pdf--\r\n')
        status, data = request('POST','/native/tutor/api/reading/materials?dt_workspace=',parts,
                               {'Content-Type':'multipart/form-data; boundary=reading-pdf'})
        assert status == 200 and json.loads(data)['unit_count'] == 25
        references.append(dict(reference=dict(engine='tutor',kind='reading-material',
                                              id=json.loads(data)['material_id']),workspace=general['workspace']))
    intent = dict(context=context,selection=dict(mode='selected',references=references))
    saved = post(base+'/materials/select',dict(intent,revision=selected['revision']))
    capture = base+'/materials/capture'
    body = dict(intent,revision=saved['revision'])
    snapshot = post(capture, body)
    rows = snapshot['sources']
    assert [r['reference'] for r in rows] == [r['reference'] for r in references]
    assert len({r['sourceId'] for r in rows}) == len({r['versionId'] for r in rows}) == len(references)
    assert rows[0]['version']['value'] == rows[2]['version']['value'] == expected
    assert rows[1]['versionStrength'] == 'metadata-only' and not snapshot['contentTransferred']

    if standard_documents:
        # Metadata alone cannot turn a disabled original reader into access.
        path = base+'/materials/documents/prepare'
        doc = dict(sourceId=rows[1]['sourceId'],versionId=rows[1]['versionId'],options={})
        status, data = request('POST', path, json.dumps(dict(body,document=doc)).encode(), {'X-CSRF-Token':csrf})
        assert status == 404 and b'source.pdf' not in data and b'quote' not in data
        assert post(capture, body) == snapshot
    if documents:
        from check_document_jobs import before_restart
        verify = before_restart(post, body, rows, expected)

    def after_restart():
        if documents:
            search, query = verify()
        assert post(capture, body) == snapshot
        final_body = body
        if documents:
            # Drop one grant while keeping an equal-hash copy from another
            # workspace and a Classroom source. Neither grants the old read.
            prior = post(search, query)["hits"]
            reduced = dict(body, selection=dict(mode="selected", references=references[1:]))
            reduced["revision"] = post(base+"/materials/select", reduced)["revision"]
            assert post(capture, reduced)["sources"] == rows[1:]
            for stale in (query, dict(reduced, document=query["document"])):
                status, data = request("POST", search, json.dumps(stale).encode(), {"X-CSRF-Token": csrf})
                assert status == 409 and b"telescope" not in data and b"quote" not in data
            # A selection change never deletes the original or its checkpoints.
            restored = post(base+"/materials/select", dict(body, revision=reduced["revision"]))
            final_body = dict(body, revision=restored["revision"])
            assert post(capture, final_body)["sources"] == rows
            query = dict(final_body, document=query["document"])
            assert prior and post(search, query)["hits"] == prior
            print("Source removal, equal-hash isolation and exact citation reuse passed", flush=True)
        path = '/native/tutor/files/library/'+quote(general['reference']['id'],safe='')
        assert request('DELETE',path+'?dt_workspace=')[0] == 200
        assert request('POST',capture,json.dumps(final_body).encode(),{'X-CSRF-Token':csrf})[0] == 404
        if documents:
            status, data = request('POST',search,json.dumps(query).encode(),{'X-CSRF-Token':csrf})
            assert status == 404 and b'telescope' not in data
        status, data = request('GET',base+'/materials')
        retained = json.loads(data)
        assert status == 200 and retained['revision'] == final_body['revision']
        assert retained['materials']['selection']['references'] == references
        assert retained['materials']['status'] == 'unavailable'
    return after_restart
