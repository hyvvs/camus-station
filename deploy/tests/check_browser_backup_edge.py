"""Synthetic proxy checks: maintenance files cannot open native engine access."""
from http.client import HTTPConnection
import json
from pathlib import Path
import sys

FILES=['browser-backup.html','browser-backup.mjs','backup-core.mjs','browser-backup.css']

def request(host,path,method='GET',headers=None):
    conn=HTTPConnection('127.0.0.1',18080,timeout=5)
    conn.request(method,path,headers={'Host':host,**(headers or {})})
    response=conn.getresponse();result=response.status,dict(response.headers),response.read()
    conn.close();return result

def main():
    enabled='--enabled' in sys.argv
    real_shell='--real-shell' in sys.argv
    hosts=['shell.localhost','tutor.localhost','classroom.localhost'] if real_shell else ['tutor.localhost','classroom.localhost']
    for host in hosts:
        for name in FILES:
            status,headers,body=request(host,'/desktop/maintenance/'+name,headers={'Cookie':'not-authorized','Authorization':'Bearer forged','X-Gateway-Internal-Secret':'forged'})
            assert status==(200 if enabled else 401),(host,name,status)
            if enabled:
                normalized={k.lower():v for k,v in headers.items()}
                assert "connect-src 'none'" in normalized['content-security-policy']
                assert "frame-ancestors 'none'" in normalized['content-security-policy']
                assert normalized['cache-control']=='no-store',(host,name,'cache-control')
                assert normalized['x-content-type-options']=='nosniff',(host,name,'nosniff')
                assert normalized['referrer-policy']=='no-referrer',(host,name,'referrer-policy')
                assert 'set-cookie' not in normalized,(host,name,'set-cookie')
                if real_shell:
                    assert body==(Path(__file__).parents[1]/'browser-backup'/name).read_bytes(),(host,name,'file-bytes')
                    head_status,head_headers,head_body=request(host,'/desktop/maintenance/'+name,method='HEAD')
                    assert head_status==200 and head_body==b'',(host,name,'HEAD')
                    assert {k.lower():v for k,v in head_headers.items()}['cache-control']=='no-store'
                else:
                    value=json.loads(body)
                    assert not value['internal_secret_seen'] and not value['authorization']
        if host=='shell.localhost':
            continue
        for path in ['/api/stages','/api/settings','/desktop/maintenance/unknown','/']:
            assert request(host,path)[0]==401,(host,path)
        assert request(host,'/internal/camus/workspace-session')[0]==404
        assert request(host,'/gateway/auth/openmaic/assertion')[0]==404
        assert request(host,'/desktop/maintenance/browser-backup.html',method='POST')[0]==401
    assert request('unknown.localhost','/desktop/maintenance/browser-backup.html')[0]==404
    print(json.dumps({'maintenanceEnabled':enabled,'realShellBytesAndHeaders':real_shell,'onlyFourClientFilesExposed':enabled,'nativePagesAndApisStillDenied':True,'internalIssuerStillBlocked':True,'unknownHostDenied':True,'nativeAuthorizationNotForwardedToMaintenance':True,'connectAndFramingDenied':enabled}))

if __name__=='__main__':main()
