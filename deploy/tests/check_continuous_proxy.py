"""Synthetic byte-level common-origin edge acceptance; no real user/model data."""
from http.client import HTTPConnection
import hashlib
import json
import time
from check_proxy import PORT, AUTH, request, check_stream, check_websocket


def check_classroom_voice():
    def post(host, route, status, authenticated=True):
        conn = HTTPConnection("127.0.0.1", PORT, timeout=5)
        try:
            headers = {"Host": host, "Origin": "http://" + host}
            if authenticated:
                headers.update(AUTH)
            conn.request("POST", route, str(status).encode(), headers=headers)
            response = conn.getresponse()
            body = response.read()
            assert response.status == (status if authenticated else 401)
            if authenticated:
                assert response.getheader("Content-Type").startswith("application/json")
                return json.loads(body)
        finally:
            conn.close()

    for host in ("shell.localhost", "classroom.localhost"):
        for path, code in (("/api/generate/tts", "GENERATION_FAILED"), ("/api/transcription", "TRANSCRIPTION_FAILED")):
            post(host, path, 500, authenticated=False)
            for route in (path, path + "/", path + "?lesson=one"):
                failure = post(host, route, 500)
                assert failure["success"] is False and failure["errorCode"] == code
                assert "synthetic-provider-detail" not in json.dumps(failure)
                assert "Connections & models" in failure["error"]
            for status in (400, 413, 429, 502):
                assert post(host, path, status) == {"error": "synthetic-provider-detail"}
            assert post(host, path, 200)["bodySha256"] == hashlib.sha256(b"200").hexdigest()
        assert post(host, "/api/other", 500) == {"error": "synthetic-provider-detail"}
    print("PASS Classroom voice errors, authorization, retries and unaffected routes on both hosts")


def main():
    check_classroom_voice()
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
    for engine, prefix in [('tutor', '/native/tutor'), ('classroom', '')]:
        for route in ['drop-read', 'drop-auth-read']:
            status, body = request('shell.localhost', prefix+'/api/'+route, authorized=True)
            assert status == 200, (engine, route, status)
        conn = HTTPConnection('127.0.0.1', PORT, timeout=5)
        conn.request('POST', prefix+'/api/drop-write', body=b'already-received-write', headers={'Host':'shell.localhost', **AUTH, 'Origin':'http://shell.localhost'})
        response=conn.getresponse();response.read();conn.close();assert response.status==502
        status,body=request('shell.localhost',prefix+'/api/drop-counts',authorized=True);assert status==200
        counts=json.loads(body)['drop_counts'];assert counts[engine+':write']==1, 'An already-received write must not be replayed';assert counts[engine+':drop-read']==3;assert counts[engine+':auth']==3
    began=time.monotonic();assert request('shell.localhost','/native/tutor/api/drop-always',authorized=True)[0]==502;assert 0.1<time.monotonic()-began<5, 'Read recovery must be bounded'
    print('PASS edge restart recovery: fresh transport EOF/read-only auth retried; received POST exactly once; persistent failure bounded')
    print('PASS common-origin edge: native destinations/query/body/range/download/SSE/WS; forged auth replaced; browser cookies/private secret excluded; private/cross-origin/unauthenticated access denied')


if __name__ == '__main__':
    main()
