"""Prepare private immutable runtime images without replacing owner containers.

This only packages existing approved local images and first-party files. It does
not export images publicly, pull another engine, alter accounts or copy volumes.
"""
from pathlib import Path
import hashlib
import json
import secrets
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'deploy'))
from prepare_continuous_context import guard_local_desktop_storage
from source_hooks import chat_hooks

BASE='sha256:ba1f214b5a8805f2c5cd52ca9e576fe6811bb7a2b4e7a28dc56c607841e345ac'
PROXY='caddy:2.10.2-alpine@sha256:4c6e91c6ed0e2fa03efd5b44747b625fec79bc9cd06ac5235a779726618e530d'


def docker(*args):
    p=subprocess.run(['docker',*args],cwd=ROOT,capture_output=True,timeout=300)
    if p.returncode:
        raise RuntimeError(f'Private runtime packaging failed during {args[0]}; inspect its private build log.')
    return p.stdout


def inventory():
    ids=docker('ps','-aq','--filter','label=com.docker.compose.project=merge-kit-local-owner').decode().split()
    if len(ids)!=10:
        raise RuntimeError('Expected the complete existing ten-service owner profile; refusing another inventory.')
    values=json.loads(docker('inspect',*ids))
    return sorted([{'id':v['Id'],'image':v['Image'],'service':v['Config']['Labels']['com.docker.compose.service'],
                    'mounts':v['Mounts']} for v in values],key=lambda v:v['service'])


def main():
    guard_local_desktop_storage()
    before=inventory()
    out=ROOT/'.phase0-artifacts'/('desktop-runtime-context-'+secrets.token_hex(5));out.mkdir(parents=True)
    tracked=subprocess.check_output(['git','ls-files','-z','services/native-engine'],cwd=ROOT).decode().split('\0')
    (out/'bridge').mkdir()
    inputs={}
    for name in sorted(p for p in tracked if p):
        source=ROOT/name
        if source.suffix!='.py' or source.parent!=(ROOT/'services/native-engine'):
            raise RuntimeError('Unexpected bridge source; review before packaging.')
        data=source.read_bytes();(out/'bridge'/source.name).write_bytes(data);inputs[name]=hashlib.sha256(data).hexdigest()
    data=(ROOT/'deploy/Caddyfile').read_bytes();inputs['deploy/Caddyfile']=hashlib.sha256(data).hexdigest()
    marker=b'@host_shell host shell.localhost'
    assert data.count(marker)==1,'Review the proxy matcher before packaging'
    packaged_proxy=data.replace(marker,marker+b' localhost')
    (out/'Caddyfile').write_bytes(packaged_proxy)
    hooks=chat_hooks(out/'turns')
    images={}
    for role,base in [('tutor',BASE),('proxy',PROXY)]:
        guard_local_desktop_storage()
        shutil.copyfile(ROOT/f'deploy/desktop/Dockerfile.{role}',out/f'Dockerfile.{role}')
        tag=f'camus-desktop-{role}:local-candidate'
        parent=json.loads(docker('image','inspect',base))[0]
        alias=f'camus-desktop-{role}-base:'+parent['Id'].split(':')[1][:16]
        prior=subprocess.run(['docker','image','inspect',alias],capture_output=True,timeout=30)
        if prior.returncode==0 and json.loads(prior.stdout)[0]['Id']!=parent['Id']:
            raise RuntimeError('A packaging base alias points at a different image.')
        docker('tag',parent['Id'],alias)
        assert json.loads(docker('image','inspect',alias))[0]['Id']==parent['Id']
        result=subprocess.run(['docker','build','--pull=false','--network=none','--build-arg',f'CAMUS_{role.upper()}_BASE={alias}','-f',str(out/f'Dockerfile.{role}'),'-t',tag,str(out)],cwd=ROOT,capture_output=True,timeout=300)
        (out/f'{role}-build.private.log').write_bytes(result.stdout+b'\n'+result.stderr)
        if result.returncode:
            raise RuntimeError(f'The private {role} image did not build; owner containers stay unchanged.')
        parent=json.loads(docker('image','inspect',base))[0]
        built=json.loads(docker('image','inspect',tag))[0]
        for field in ['User','Env','Cmd','Entrypoint','WorkingDir','ExposedPorts','Healthcheck','Volumes']:
            if parent['Config'].get(field)!=built['Config'].get(field):
                raise RuntimeError(f'Original image runtime configuration changed: {field}')
        if built['RootFS']['Layers'][:len(parent['RootFS']['Layers'])]!=parent['RootFS']['Layers']:
            raise RuntimeError('Original engine layers were not preserved.')
        images[role]={'image':built['Id'],'base':parent['Id'],'originalRuntimeConfigurationPreserved':True}
    assert inventory()==before,'Owner container inventory changed during packaging'
    receipt={'scope':'private-local-personal-only','images':images,'firstPartyInputs':inputs,'chatHooks':hooks,
             'ownerContainersAndMountsUnchanged':True,'publicRedistributionCleared':False,
             'packagedProxySha256':hashlib.sha256(packaged_proxy).hexdigest(),
             'loopbackHosts':['shell.localhost','localhost']}
    (out/'receipt.private.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
    copy=ROOT/'.phase0-artifacts'/('desktop-runtime-'+images['tutor']['image'][7:]+'.private.json')
    copy.write_text(json.dumps({'folder':str(out),**receipt},indent=2),encoding='utf-8')
    (ROOT/'.phase0-artifacts/desktop-runtime-candidate.private.json').write_text(json.dumps({'folder':str(out),**receipt},indent=2),encoding='utf-8')
    print(json.dumps({'privateRuntimeImagesBuilt':len(images),'originalRuntimeConfigurationPreserved':True,'ownerContainersUnchanged':True,'evidence':str(out.relative_to(ROOT))}))


if __name__=='__main__':main()
