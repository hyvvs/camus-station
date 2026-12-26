"""Generate an image-pinned private runtime recipe with no checkout mounts.

This produces templates only: no stack start, data migration, credentials from
an existing installation or public engine distribution. Fresh setup must be
verified before this recipe can be delivered as a complete installer runtime.
"""
from pathlib import Path
import argparse
import hashlib
import json
import re
import secrets
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
SERVICES={'caddy','shell','gateway','tutor-core-api','tutor-core-web','classroom','postgres','redis','sandbox-runner-core','manim-worker'}


def generate(platform, *, gateway_image=None, provider_image=None, shell_image=None, tutor_image=None, classroom_image=None):
    if platform not in ('windows','macos'):
        raise ValueError('Unknown desktop platform')
    hostname='localhost' if platform=='macos' else 'shell.localhost'
    candidate='desktop-runtime-candidate.private.json'
    if tutor_image is not None:
        if provider_image or not re.fullmatch(r"sha256:[0-9a-f]{64}",tutor_image):
            raise ValueError('Expected a single immutable local tutor image ID')
        candidate='desktop-runtime-'+tutor_image[7:]+'.private.json'
    receipt=json.loads((ROOT/'.phase0-artifacts'/candidate).read_text(encoding='utf-8'))
    if tutor_image is not None and receipt['images']['tutor']['image']!=tutor_image:
        raise ValueError('Candidate does not match the reviewed tutor image')
    assert receipt['scope']=='private-local-personal-only' and receipt['publicRedistributionCleared'] is False
    from deploy.source_hooks import chat_hooks
    if receipt.get('chatHooks') != chat_hooks():
        raise ValueError('Rebuild the private runtime with the current Chat hooks')
    for name,value in receipt['firstPartyInputs'].items():
        assert name=='deploy/Caddyfile' or (name.startswith('services/native-engine/') and Path(name).suffix=='.py' and len(Path(name).parts)==3)
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==value
    out=ROOT/'.phase0-artifacts'/('desktop-runtime-recipe-'+secrets.token_hex(5));out.mkdir(parents=True)
    project='camus-packaging-template'
    values={name:secrets.token_hex(24) for name in ['GATEWAY_LOCAL_SUBJECT','GATEWAY_LOCAL_PASSWORD_SCRYPT','GATEWAY_SESSION_SECRET','GATEWAY_INTERNAL_SECRET','CAMUS_CLASSROOM_SKILLS_KEY','PERSISTENCE_POSTGRES_PASSWORD']}
    values.update({'GATEWAY_LOCAL_USERNAME':'workspace-owner','MERGE_PROXY_PORT':'18099','CLASSROOM_OWNER_BRIDGE_ENABLED':'1'})
    with tempfile.TemporaryDirectory(prefix='synthetic-recipe-',dir=out) as temp:
        folder=Path(temp);env=folder/'synthetic.env'
        env.write_text(''.join(f'{k}=\'{v}\'\n' for k,v in values.items()),encoding='utf-8')
        overlay=folder/'packaged.yaml'
        overlay.write_text('services:\n  caddy:\n    image: '+receipt['images']['proxy']['image']+'\n    volumes: !reset []\n  tutor-core-api:\n    image: '+receipt['images']['tutor']['image']+'\n    volumes: !override [tutor-data:/app/data, tutor-cliapps:/app/data/cli-apps, tutor-workspace:/workspace, tutor-outputs:/workspace/outputs]\n',encoding='utf-8')
        args=['docker','compose','--env-file',str(env)]
        for name in ['compose.dev.yaml','compose.owner-local.yaml','compose.continuous-local.yaml','compose.native-personal-local.yaml']:
            args+=['-f',str(ROOT/'deploy'/name)]
        args+=['-f',str(overlay),'-p',project]
        for profile in ['local','identity','tutor-core','classroom']:args+=['--profile',profile]
        result=subprocess.run([*args,'config','--format','json'],cwd=ROOT,capture_output=True,timeout=60)
        (out/'compose-generation.private.log').write_bytes(result.stderr)
        if result.returncode:raise RuntimeError('Private recipe composition failed; inspect its synthetic-only private log')
        config=json.loads(result.stdout)
    if set(config['services'])!=SERVICES:raise RuntimeError('The complete ten-service runtime must be preserved')
    ids=subprocess.check_output(['docker','ps','-aq','--filter','label=com.docker.compose.project=merge-kit-local-owner'],cwd=ROOT,text=True,timeout=30).split()
    inventory=json.loads(subprocess.check_output(['docker','inspect',*ids],cwd=ROOT,timeout=30))
    original={v['Config']['Labels']['com.docker.compose.service']:v['Image'] for v in inventory}
    assert set(original)==SERVICES
    images={**original,'caddy':receipt['images']['proxy']['image'],'tutor-core-api':receipt['images']['tutor']['image']}
    if classroom_image is not None:
        if not re.fullmatch(r"sha256:[0-9a-f]{64}",classroom_image):
            raise ValueError("Expected an immutable local Classroom image ID")
        images["classroom"] = classroom_image
    if shell_image is not None:
        if not re.fullmatch(r"sha256:[0-9a-f]{64}",shell_image):
            raise ValueError('Expected an immutable local shell image ID')
        images['shell']=shell_image
    if gateway_image is not None:
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", gateway_image):
            raise ValueError('Expected an immutable local test image ID')
        images['gateway']=gateway_image
    for name,service in config['services'].items():
        service['image']=images[name];service['platform']='linux/amd64';service.pop('build',None)
        if service.get('env_file'):raise RuntimeError('An unresolved environment-file dependency remains')
        service.pop('env_file',None)
        # Compose's normalized JSON elides zero-valued soft/hard fields and
        # emits core: {}, which its own input schema cannot read back. Keep
        # the original disabled-core-dump limit as the equivalent scalar 0.
        for limit,value in service.get('ulimits',{}).items():
            if value=={}:
                if limit!='core':raise RuntimeError('Unreviewed empty normalized resource limit')
                service['ulimits'][limit]=0
        for mount in service.get('volumes',[]):
            if mount.get('type')=='bind':raise RuntimeError(f'A host checkout binding remains in {name}')
    # One authority per fresh platform runtime. Preserve origin-bound sessions
    # and native transport checks rather than widening their authorization.
    gateway=config['services']['gateway']['environment']
    assert receipt['loopbackHosts']==['shell.localhost','localhost']
    gateway['GATEWAY_ALLOWED_ORIGINS']+=',http://localhost:'+values['MERGE_PROXY_PORT']
    authority='http://'+hostname+':'+values['MERGE_PROXY_PORT']
    gateway['GATEWAY_AUTHORITY_ORIGIN']=authority
    gateway['GATEWAY_ISSUER']=authority+'/gateway/auth'
    config['services']['classroom']['environment']['GATEWAY_ISSUER']=authority+'/gateway/auth'
    config.pop('name',None)
    for category in ['volumes','networks']:
        for item in config.get(category,{}).values():
            if item.get('external'):raise RuntimeError('A fresh runtime cannot borrow an existing external resource')
            item.pop('name',None)
    # Replace only the deliberately generated synthetic values. Never read or
    # interpolate the real installation's .env or copy its runtime environment.
    def template(value):
        if isinstance(value,str):
            for name,text in values.items():
                replacement='${MERGE_PROXY_PORT:-8081}' if name=='MERGE_PROXY_PORT' else '${'+name+':?}'
                if name in ['GATEWAY_LOCAL_USERNAME','CLASSROOM_OWNER_BRIDGE_ENABLED']:continue
                value=value.replace(text,replacement)
            if str(ROOT) in value or str(ROOT).replace('\\','/') in value:raise RuntimeError('A checkout path remains in the recipe')
            return value
        if isinstance(value,list):return [template(x) for x in value]
        if isinstance(value,dict):return {k:template(v) for k,v in value.items()}
        return value
    provider_receipt=None
    if provider_image:
        from deploy.build_provider_runtime import configure
        api=config['services']['tutor-core-api']
        standard_api={'image':api['image'],'command':list(api['command'])}
        provider_receipt=configure(api,provider_image)
        images['tutor-core-api']=provider_image
    config=template(config)
    for service in config['services'].values():
        for published in service.get('ports',[]):
            if published.get('host_ip')!='127.0.0.1':raise RuntimeError('Only loopback publication is permitted')
    output=out/'compose.runtime.json';output.write_text(json.dumps(config,indent=2)+'\n',encoding='utf-8')
    manifest={'platform':platform,'runtimeHostname':hostname,'scope':'private-local-personal-only','publicRedistributionCleared':False,'freshSetupVerified':False,
              'images':images,'composeSha256':hashlib.sha256(output.read_bytes()).hexdigest(),
              'firstPartyInputs':receipt['firstPartyInputs'],'packagedProxySha256':receipt['packagedProxySha256'],
              'loopbackHosts':receipt['loopbackHosts'],'hostSourceBindMounts':0,'serviceCount':len(images)}
    if provider_receipt:
        manifest['optionalProviders']=provider_receipt
        manifest['standardApi']=standard_api
    (out/'manifest.private.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    return {'folder':str(out),**manifest}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--platform',choices=['windows','macos'],default='windows')
    parser.add_argument('--providers', help='Create a separate private recipe using a verified optional API image')
    options=parser.parse_args()
    pointer=generate(options.platform,provider_image=options.providers)
    if not options.providers:
        (ROOT/'.phase0-artifacts/desktop-runtime-recipe.private.json').write_text(json.dumps(pointer,indent=2),encoding='utf-8')
    print(json.dumps({'pinnedServices':pointer['serviceCount'],'hostSourceBindMounts':0,'ownerStackChanged':False,
                      'freshSetupVerified':False,'evidence':str(Path(pointer['folder']).relative_to(ROOT))}))


if __name__=='__main__':main()
