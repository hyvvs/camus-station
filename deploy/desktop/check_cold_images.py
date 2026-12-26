"""Cold import rehearsal with unique, untagged OCI indexes and no executable files.

The private desktop package has both single-platform builds and indexes
that describe additional platforms whose layers are absent locally.
Never remove a real service image to simulate a missing cache.
"""
import hashlib
import io
import json
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tarfile
import tempfile


ROOT = Path(__file__).resolve().parents[2]
LABEL = 'app.camus.station.cold-fixture'
MEDIA = 'application/vnd.oci.image.'
LOAD = ['image', 'load', '--platform', 'linux/amd64', '--input']


def docker(*args, check=True):
    return subprocess.run(['docker', *args], cwd=ROOT, capture_output=True, check=check, timeout=90)


def create_archive(path, token):
    blobs = {}

    def add(kind, doc):
        data = doc if isinstance(doc, bytes) else json.dumps(doc).encode()
        digest = hashlib.sha256(data).hexdigest()
        blobs['blobs/sha256/' + digest] = data
        return dict(mediaType=MEDIA + kind, digest='sha256:' + digest, size=len(data))

    def manifest(n):
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode='w') as layer:
            data = (token + '-' + str(n)).encode()
            info = tarfile.TarInfo('fixture.txt')
            info.size = len(data)
            layer.addfile(info, io.BytesIO(data))
        part = add('layer.v1.tar', buffer.getvalue())
        image = add('config.v1+json', dict(os='linux', architecture='amd64', config={'Labels': {LABEL:token}},
                     rootfs=dict(type='layers',diff_ids=[part['digest']])))
        result = add('manifest.v1+json', dict(schemaVersion=2,mediaType=MEDIA+'manifest.v1+json',
                     config=image,layers=[part]))
        return dict(result, platform=dict(os='linux',architecture='amd64'))

    roots = []
    for n in range(10):
        entries = [manifest(n)]
        if n < 2:
            entries.append(dict(entries[0],digest='sha256:'+secrets.token_hex(32),
                                platform=dict(os='linux',architecture='arm64')))
        roots.append(add('index.v1+json',dict(schemaVersion=2,mediaType=MEDIA+'index.v1+json',manifests=entries)))
    blobs['index.json'] = json.dumps(dict(schemaVersion=2,mediaType=MEDIA+'index.v1+json',manifests=roots)).encode()
    blobs['oci-layout'] = b'{"imageLayoutVersion":"1.0.0"}'
    with tarfile.open(path,'x') as out:
        for name,data in blobs.items():
            item=tarfile.TarInfo(name)
            item.size=len(data)
            out.addfile(item,io.BytesIO(data))
    return {entry['digest'] for entry in roots}


def run():
    if not __debug__ or (sys.platform == 'win32' and shutil.disk_usage('C:/').free < 12*2**30):
        raise RuntimeError('Check assertions and disk reserve')
    if not json.loads(docker('context','inspect').stdout)[0]['Endpoints']['docker']['Host'].startswith(('unix://','npipe://')):
        raise RuntimeError('Use a local Docker Desktop context')
    token = secrets.token_hex(24)
    def own():
        return set(docker('image','ls','--no-trunc','-aq','--filter','label='+LABEL+'='+token).stdout.decode().split())
    with tempfile.TemporaryDirectory(dir=ROOT/'.phase0-artifacts') as directory:
        path=Path(directory)/'synthetic.tar'
        ids=create_archive(path,token)
        assert not own() and len(ids)==10 and path.stat().st_size<256*1024
        for image in ids:
            assert docker('image','inspect',image,check=False).returncode
        try:
            docker(*LOAD,str(path))
            assert own()==ids, 'Docker did not preserve all ten original OCI index identities'
            inspected=json.loads(docker('image','inspect',*sorted(ids)).stdout)
            assert all(i['Os']=='linux' and i['Architecture']=='amd64' for i in inspected)
            print('Cold desktop import retained all ten synthetic linux/amd64 image IDs')
        finally:
            for image in own():
                item,=json.loads(docker('image','inspect',image).stdout)
                if (item['Id'] not in ids or item['RepoTags'] or item['Config']['Labels'].get(LABEL)!=token):
                    raise RuntimeError('Unexpected fixture identity, retained for review')
                docker('image','rm',image)
            assert not own()


if __name__ == '__main__':
    run()
