"""Exercise source identity with real native files in check_fresh_runtime's synthetic project."""
import hashlib
import json
from pathlib import Path
import subprocess
from urllib.parse import quote


def prepare(request, csrf):
    root = Path(__file__).resolve().parents[2]
    pdf = subprocess.check_output(["node", "-e",
        "process.stdout.write(require('./apps/shell/scripts/check-native-documents.cjs').syntheticPdf())"],
        cwd=root, timeout=20)
    expected = hashlib.sha256(pdf).hexdigest()

    def post(path, value):
        status, body = request('POST', path, json.dumps(value).encode(), {'X-CSRF-Token': csrf})
        assert status == 200, (path, status)
        return json.loads(body)

    def upload(workspace):
        boundary = 'camus-source-35'
        content = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="source.pdf"\r\n'
                   'Content-Type: application/pdf\r\n\r\n').encode() + pdf
        for field, value in [('filename','source.pdf'), ('mime_type','application/pdf')]:
            content += f'\r\n--{boundary}\r\nContent-Disposition: form-data; name="{field}"\r\n\r\n{value}'.encode()
        content += f'\r\n--{boundary}--\r\n'.encode()
        status, body = request('POST', '/native/tutor/files/library/?dt_workspace='+quote(workspace,safe=''),
                               content, {'Content-Type':'multipart/form-data; boundary='+boundary})
        assert status == 200, ('library upload',status)
        file = json.loads(body)
        assert file['sha256'] == expected
        return dict(reference=dict(engine='tutor',kind='file',id=file['id']),
                    workspace=dict(engine='tutor',kind='workspace',id=workspace))

    scope = post('/native/tutor/api/settings/workspace/registrations',{'name':'Source identity fixture'})
    general = upload('')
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
    references = [scoped,lesson,general]
    intent = dict(context=context,selection=dict(mode='selected',references=references))
    saved = post(base+'/materials/select',dict(intent,revision=selected['revision']))
    capture = base+'/materials/capture'
    body = dict(intent,revision=saved['revision'])
    snapshot = post(capture, body)
    rows = snapshot['sources']
    assert [r['reference'] for r in rows] == [r['reference'] for r in references]
    assert len({r['sourceId'] for r in rows}) == len({r['versionId'] for r in rows}) == 3
    assert rows[0]['version']['value'] == rows[2]['version']['value'] == expected
    assert rows[1]['versionStrength'] == 'metadata-only' and not snapshot['contentTransferred']

    def after_restart():
        assert post(capture, body) == snapshot
        path = '/native/tutor/files/library/'+quote(general['reference']['id'],safe='')
        assert request('DELETE',path+'?dt_workspace=')[0] == 200
        assert request('POST',capture,json.dumps(body).encode(),{'X-CSRF-Token':csrf})[0] == 404
        status, data = request('GET',base+'/materials')
        retained = json.loads(data)
        assert status == 200 and retained['revision'] == saved['revision']
        assert retained['materials']['selection']['references'] == references
        assert retained['materials']['status'] == 'unavailable'
    return after_restart
