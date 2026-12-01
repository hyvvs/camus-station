"""Synthetic byte-level common-origin edge acceptance; no real user/model data."""
from http.client import HTTPConnection
import hashlib
import json
from check_proxy import PORT, AUTH, request, check_stream, check_websocket


def main():
    host = 'shell.localhost'
    for native, path, expected in [('tutor', '/native/tutor/api/context?dt_workspace=study', '/api/context?dt_workspace=study'), ('classroom', '/api/stages?folder=study', '/api/stages?folder=study')]:
        denied, denied_body = request(host, path)
        assert denied == 401, (native, 'unauthenticated status', denied, denied_body[:250])
        status, body = request(host, path, authorized=True, headers={'Authorization': 'Bearer forged-browser-owner', 'X-Gateway-Internal-Secret': 'forged'})
        value = json.loads(body)
        assert status == 200 and value['path'] == expected
        assert value['authorization'] == ('Bearer synthetic-native-tutor' if native == 'tutor' else 'Bearer synthetic-owner-assertion')
        assert value['native_cookie_only'] if native == 'tutor' else not value['cookie_seen']
        assert not value['internal_secret_seen']
        assert value['role'] == 'backend'
        for origin in ['null', 'https://untrusted.invalid']:
            assert request(host, path, authorized=True, headers={'Origin': origin})[0] == 403
        payload = bytes(range(256)) * 32
        conn = HTTPConnection('127.0.0.1', PORT, timeout=5)
        conn.request('POST', path, body=payload, headers={'Host': host, **AUTH, 'Origin': 'http://shell.localhost', 'Content-Type': 'application/octet-stream', 'Authorization': 'Bearer forged'})
        response = conn.getresponse(); value = json.loads(response.read()); conn.close()
        assert response.status == 200 and value['path'] == expected and value['bodyLength'] == len(payload) and value['bodySha256'] == hashlib.sha256(payload).hexdigest()
        assert value['contentType'] == 'application/octet-stream' and not value['internal_secret_seen']
        assert value['native_cookie_only'] if native == 'tutor' else not value['cookie_seen']
    for host in ['shell.localhost', 'tutor.localhost', 'classroom.localhost']:
        for path in ['/gateway/auth/native/tutor', '/gateway/auth/native/classroom', '/native/tutor/internal/camus/workspace-session']:
            assert request(host, path, authorized=True)[0] == 404
    for prefix in ['/native/tutor', '']:
        conn = HTTPConnection('127.0.0.1', PORT, timeout=5)
        conn.request('GET', prefix+'/api/file', headers={'Host': 'shell.localhost', **AUTH, 'Range': 'bytes=1-3'})
        response = conn.getresponse(); data = response.read(); conn.close()
        assert response.status == 206 and data == bytes([1, 2, 3]) and response.getheader('Content-Range') == 'bytes 1-3/2048'
        assert response.getheader('Content-Disposition') == 'attachment; filename="probe.bin"'
    check_stream('shell.localhost', '/native/tutor/api/stream')
    check_stream('shell.localhost', '/api/stream')
    check_websocket(authorized=False, host='shell.localhost', path='/native/tutor/ws')
    check_websocket(authorized=True, host='shell.localhost', path='/native/tutor/ws?dt_workspace=study')
    print('PASS common-origin edge: native destinations/query/body/range/download/SSE/WS; forged auth replaced; browser cookies/private secret excluded; private/cross-origin/unauthenticated access denied')


if __name__ == '__main__':
    main()
