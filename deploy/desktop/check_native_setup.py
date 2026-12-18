"""Actual native automatic setup on a disposable complete no-egress runtime.

The native binary runs the same provisioning code used by bundled startup.
The isolated entry pins the original image/archive identities, fixed test port,
fresh private state and a unique project. No owner desktop or real AI access.
"""
from pathlib import Path
from http.client import HTTPConnection
from http.cookies import SimpleCookie
import argparse
import hashlib
import json
import os
import secrets
import subprocess
import sys
import re
import time

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'deploy/desktop'))
from prepare_runtime import inventory


def command(args,*,input=None,timeout=120):
    p=subprocess.run([str(x) for x in args],cwd=ROOT,input=input,capture_output=True,timeout=timeout)
    if p.returncode:raise RuntimeError('Isolated fixture command failed; private output was not exposed.')
    return p.stdout


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('binary',type=Path);p.add_argument('--platform',choices=['windows','macos'],default='windows');p.add_argument('--notebook-ui',action='store_true');p.add_argument('--workbench-ui',action='store_true');p.add_argument('--cowriter-ui',action='store_true');p.add_argument('--partner-ui',action='store_true');p.add_argument('--memory-ui',action='store_true');p.add_argument('--partner-rounds-ui',action='store_true');p.add_argument('--learning-ui',action='store_true');p.add_argument('--conditional-ui',action='store_true');p.add_argument('--notebook-shell-image','--ui-shell-image',dest='notebook_shell_image');p.add_argument('--ui-tutor-image');p.add_argument('--providers',action='store_true',help='Use only the separately verified private provider bundle');args=p.parse_args()
    ui_images={}
    if args.ui_tutor_image:
        assert (args.conditional_ui or args.learning_ui or args.memory_ui) and args.notebook_shell_image and re.fullmatch(r'sha256:[0-9a-f]{64}',args.ui_tutor_image)
        command(['docker','image','inspect',args.ui_tutor_image])
        ui_images['tutor-core-api']=args.ui_tutor_image
    if args.notebook_shell_image:
        assert (args.notebook_ui or args.workbench_ui or args.cowriter_ui or args.partner_ui or args.memory_ui or args.partner_rounds_ui or args.learning_ui or args.conditional_ui) and re.fullmatch(r'sha256:[0-9a-f]{64}',args.notebook_shell_image)
        command(['docker','image','inspect',args.notebook_shell_image])
        ui_images['shell']=args.notebook_shell_image
    binary=args.binary.resolve();assert binary.is_file()
    owner=inventory()
    filename='desktop-private-bundle-providers.private.json' if args.providers else 'desktop-private-bundle.private.json'
    pointer=json.loads((ROOT/'.phase0-artifacts'/filename).read_text(encoding='utf-8'))
    assert bool(pointer.get('optionalProfiles'))==args.providers
    assert pointer['publicRedistributionCleared'] is False
    original=Path(pointer['folder'])
    project='camus-native-setup-check-'+secrets.token_hex(5)
    out=ROOT/'.phase0-artifacts'/project;out.mkdir()
    bundle=out/'bundle';bundle.mkdir()
    os.link(original/'camus-runtime-images.tar',bundle/'camus-runtime-images.tar')
    manifest=json.loads((original/'manifest.private.json').read_text(encoding='utf-8'))
    assert dict(manifest, folder=str(original))==pointer
    for platform,recipe in manifest['recipes'].items():
        config=json.loads((original/recipe['file']).read_text(encoding='utf-8'))
        for value in config['networks'].values():value['internal']=True
        config['networks']['test-ingress']={}
        config['services']['caddy']['networks']['test-ingress']=None
        data=(json.dumps(config,indent=2)+'\n').encode();(bundle/recipe['file']).write_bytes(data);recipe['sha256']=hashlib.sha256(data).hexdigest()
    metadata=bundle/'manifest.private.json';metadata.write_text(json.dumps(manifest),encoding='utf-8')
    context=out/'context.private.json';context.write_text(json.dumps({'project':project,'platform':args.platform,'stopAfterBootstrap':True}),encoding='utf-8')
    state=out/'state';checks=[];iteration=0
    def native(ok=True):
        nonlocal iteration
        iteration+=1
        result=subprocess.run([str(binary),'--isolated-runtime-setup',str(context)],cwd=ROOT,capture_output=True,timeout=600)
        (out/f'native-{iteration}.private.log').write_bytes(result.stdout+b'\n'+result.stderr)
        report=json.loads((out/'native-result.private.json').read_text(encoding='utf-8'))
        if ok and (result.returncode or not report['ready']):
            raise RuntimeError('Native setup failed: '+str(report.get('error','unknown error')))
        if not ok:assert result.returncode and not report['ready']
        return report
    def compose(*parts,input=None,timeout=120,overlay=None):
        return command(['docker','compose','--env-file',state/'runtime.env','-f',state/'compose.json',*(['-f',overlay] if overlay else []),'-p',project,*[v for p in ['local','identity','tutor-core','classroom'] for v in ['--profile',p]],*parts],input=input,timeout=timeout)
    def inspect():
        ids=command(['docker','ps','-aq','--filter',f'label=com.docker.compose.project={project}']).decode().split()
        return json.loads(command(['docker','inspect',*ids])) if ids else []
    try:
        print('Exercising actual native first-time provisioningâ€¦',flush=True)
        interrupted=native(False);assert 'interruption after bootstrap' in interrupted['error']
        assert json.loads((state/'installation.json').read_text(encoding='utf-8'))['stage']=='bootstrapped'
        identity_files={n:hashlib.sha256((state/n).read_bytes()).hexdigest() for n in ['runtime.env','native-auth.json','compose.json']}
        key_probe="import hashlib; from pathlib import Path; print(hashlib.sha256(Path('/state/openmaic-issuer-private.pem').read_bytes()).hexdigest())"
        key_initial=compose('run','--rm','--no-deps','-T','--pull','never','--entrypoint','python','gateway','-c',key_probe)
        context.write_text(json.dumps({'project':project,'platform':args.platform,'stopAfterBootstrap':False}),encoding='utf-8')
        assert native()['services']==10
        assert identity_files=={n:hashlib.sha256((state/n).read_bytes()).hexdigest() for n in identity_files}
        assert compose('exec','-T','gateway','python','-c',key_probe)==key_initial
        checks.append('An actual native bootstrap interruption resumes with identical signing key, credentials and configuration')
        checks.append('The actual native setup function provisions and reaches the full ten-service workspace without host Python')
        containers=inspect();assert len(containers)==10 and {v['Config']['Labels']['com.docker.compose.service']:v['Image'] for v in containers}==manifest['images']
        assert not any(m['Type']=='bind' for v in containers for m in v['Mounts'])
        checks.append('Exact original image identities and zero host source binds are retained')
        result=compose('exec','-T','tutor-core-api','python','-c',"from deeptutor.modules.catalog import module_statuses; s=module_statuses(); assert len(s)==25 and all(v['ready'] for v in s); print('ready-25')")
        assert result.strip()==b'ready-25';checks.append('All 25 original native packages remain catalogue-ready')
        jar=SimpleCookie();host='localhost' if args.platform=='macos' else 'shell.localhost'
        def request(method,path,body=None,extra=None):
            headers={'Host':f'{host}:18109','Origin':f'http://{host}:18109'}
            if jar:headers['Cookie']='; '.join(f'{k}={v.value}' for k,v in jar.items())
            if body is not None:headers['Content-Type']='application/json'
            if extra:headers.update(extra)
            c=HTTPConnection('127.0.0.1',18109,timeout=15);c.request(method,path,body,headers);r=c.getresponse();data=r.read()
            for k,v in r.getheaders():
                if k.lower()=='set-cookie':jar.load(v)
            status=r.status;c.close();return status,data
        status,data=request('GET','/');assert status==200 and b'Camus Station' in data
        status,data=request('GET','/gateway/auth/csrf');assert status==200;csrf=json.loads(data)['csrfToken']
        status,data=request('POST','/gateway/workspace/open',b'{}',{'X-CSRF-Token':csrf});assert status==200 and json.loads(data)['authenticated']
        status,data=request('GET','/native/tutor/api/auth/status');assert status==200 and json.loads(data)['authenticated']
        status,data=request('GET','/api/health');assert status==200
        checks.append('The fresh direct workspace opens both actual native transports without separate sign-in')
        status,data=request('POST','/gateway/workspace/open',b'{}',{'X-CSRF-Token':csrf,'Origin':'https://example.test'});assert status==403
        checks.append('Original host, origin and CSRF protections remain effective')
        if args.notebook_ui or args.workbench_ui or args.cowriter_ui or args.partner_ui or args.memory_ui or args.partner_rounds_ui or args.learning_ui or args.conditional_ui:
            # Native provisioning and its exact original image profile stay unchanged.
            # Only selected services in this disposable project are replaced for UI acceptance.
            overlay=out/'notebook-shell.private.json'
            def wait_shell():
                for attempt in range(90):
                    try:
                        status,data=request('GET','/')
                        if status==200 and b'Camus Station' in data:
                            if not args.ui_tutor_image or request('GET','/native/tutor/api/auth/status')[0]==200:return
                    except (OSError,TimeoutError):pass
                    time.sleep(1)
                raise RuntimeError('Isolated Notebook Shell did not become ready')
            model_container=None
            try:
                if args.memory_ui or args.partner_rounds_ui:
                    # No host port or external network: only the disposable API can reach it.
                    native_api=next(v for v in containers if v['Config']['Labels']['com.docker.compose.service']=='tutor-core-api')
                    gateway=next(v for v in containers if v['Config']['Labels']['com.docker.compose.service']=='gateway')
                    networks=set(native_api['NetworkSettings']['Networks']) & set(gateway['NetworkSettings']['Networks'])
                    assert len(networks)==1
                    network=next(iter(networks));assert json.loads(command(['docker','network','inspect',network]))[0]['Internal']
                    frozen=out/'memory-model-fixture.py';frozen.write_bytes((ROOT/'deploy/tests/memory_model_fixture.py').read_bytes())
                    model_container=project+'-memory-model'
                    installation=native_api['Config']['Labels']['app.camus.station.installation']
                    command(['docker','run','-d','--name',model_container,'--network',network,'--network-alias','model-fixture','--label','app.camus.station.installation='+installation,'--label','app.camus.station.fixture='+project,'--read-only','--tmpfs','/tmp','--cap-drop','ALL','--security-opt','no-new-privileges:true','--memory','128m','--pids-limit','32','--mount',f'type=bind,source={frozen},target=/fixture.py,readonly','--entrypoint','python',manifest['images']['gateway'],'-B','/fixture.py'])
                if args.notebook_shell_image:
                    overlay.write_text(json.dumps({'services':{key:{'image':image} for key,image in ui_images.items()}}),encoding='utf-8')
                    compose('up','-d','--no-deps','--no-build','--pull','never',*ui_images,overlay=overlay)
                    wait_shell()
                    running={v['Config']['Labels']['com.docker.compose.service']:v['Image'] for v in inspect()}
                    for key,image in ui_images.items():
                        assert running[key]==json.loads(command(['docker','image','inspect',image]))[0]['Id']
                if args.learning_ui or args.conditional_ui:
                    seed=(ROOT/'deploy/tests/seed_saved_book_ui.py').read_text(encoding='utf-8')+'\n'+(ROOT/'deploy/tests/seed_learning_surfaces_ui.py').read_text(encoding='utf-8-sig')
                    compose('exec','-T','-e','CAMUS_SAVED_BOOK_FIXTURE=isolated-native-ui','tutor-core-api','python','-c',seed)
                test_env=os.environ.copy();test_env.pop('NOTEBOOK_PREVIEW_CSS',None)
                if model_container:test_env['CAMUS_MEMORY_MODEL_CONTAINER']=model_container
                if args.memory_ui:
                    isolated_api=next(v for v in inspect() if v['Config']['Labels']['com.docker.compose.service']=='tutor-core-api')
                    assert isolated_api['Config']['Labels']['app.camus.station.installation']==installation
                    test_env['CAMUS_MEMORY_FIXTURE_API']=isolated_api['Id']
                script='check_conditional_ui.cjs' if args.conditional_ui else 'check_learning_surfaces_ui.cjs' if args.learning_ui else 'check_partner_rounds_ui.cjs' if args.partner_rounds_ui else 'check_memory_jobs_ui.cjs' if args.memory_ui else 'check_partner_groups_ui.cjs' if args.partner_ui else 'check_cowriter_recovery_ui.cjs' if args.cowriter_ui else 'check_saved_workbenches_ui.cjs' if args.workbench_ui else 'check_saved_notebook_ui.cjs'
                subprocess.run(['node',str(ROOT/'deploy/tests'/script),str(out),host],cwd=ROOT,env=test_env,check=True,timeout=600)
            finally:
                if model_container:
                    info=json.loads(command(['docker','inspect',model_container]))[0];assert info['Config']['Labels']['app.camus.station.fixture']==project
                    command(['docker','rm','--force',model_container])
                if args.notebook_shell_image:
                    compose('up','-d','--no-deps','--no-build','--pull','never',*ui_images)
                    wait_shell()
                    current=inspect()
                    for key in ui_images:
                        assert next(v for v in current if v['Config']['Labels']['com.docker.compose.service']==key)['Image']==manifest['images'][key]
                    assert {v['Id'] for v in current if v['Config']['Labels']['com.docker.compose.service'] not in ui_images}=={v['Id'] for v in containers if v['Config']['Labels']['com.docker.compose.service'] not in ui_images}
                    containers=current
            checks.append('Saved native UI production-image controls and persisted records exercised; the disposable candidate services were restored')
        marker=secrets.token_hex(32).encode()
        compose('exec','-T','tutor-core-api','python','-c',"import json,sys; from pathlib import Path; Path('/app/data/.camus-native-setup-marker').write_bytes(sys.stdin.buffer.read()); p=Path('/app/data/user/settings/auth.json'); a=json.loads(p.read_text()); a['token_expire_hours']=72; p.write_text(json.dumps(a))",input=marker)
        probe="import hashlib,json; from pathlib import Path; print(json.dumps({n:hashlib.sha256(Path(n).read_bytes()).hexdigest() for n in ['/app/data/.camus-native-setup-marker','/app/data/user/settings/auth.json']}))"
        native_before=compose('exec','-T','tutor-core-api','python','-c',probe)
        key_probe="import hashlib; from pathlib import Path; print(hashlib.sha256(Path('/state/openmaic-issuer-private.pem').read_bytes()).hexdigest())"
        key_before=compose('exec','-T','gateway','python','-c',key_probe)
        volumes={m['Name'] for v in containers for m in v['Mounts'] if m['Type']=='volume'}
        compose('stop',timeout=120)
        # Installed recovery must not depend on retaining another 5.49 GiB archive.
        (bundle/'camus-runtime-images.tar').unlink()
        assert native()['ready']
        after=inspect();assert {v['Id'] for v in after}=={v['Id'] for v in containers}
        assert {m['Name'] for v in after for m in v['Mounts'] if m['Type']=='volume'}==volumes
        assert compose('exec','-T','tutor-core-api','python','-c',probe)==native_before
        assert compose('exec','-T','gateway','python','-c',key_probe)==key_before
        checks.append('Native recovery works without the offline archive and preserves exact containers, volumes, data, settings and signing key')
        # A foreign receipt must fail before changing installed resources.
        receipt=state/'installation.json';data=receipt.read_bytes();record=json.loads(data);record['project']='foreign-project'
        receipt.write_text(json.dumps(record),encoding='utf-8');report=native(False)
        assert 'another runtime' in report['error'];receipt.write_bytes(data)
        assert {v['Id'] for v in inspect()}=={v['Id'] for v in after}
        checks.append('An unrelated installation receipt is refused without replacing resources')
        removed=next(v for v in after if v['Config']['Labels']['com.docker.compose.service']=='redis')
        command(['docker','rm','--force',removed['Id']]);remaining={v['Id'] for v in inspect()}
        report=native(False);assert 'inventory changed' in report['error']
        assert {v['Id'] for v in inspect()}==remaining
        checks.append('Missing installed services are reported without silent recreation or data reset')
        assert inventory()==owner;checks.append('The existing owner stack and all image/mount/volume mappings stay unchanged')
        report={'ok':True,'checks':checks,'nativeProvisioningFunctionVerified':True,'allImagesAlreadyPresent':True,'archiveImportVerified':False,
                'runtimeProfilePlatform':args.platform,'testHostPlatform':sys.platform,'realModelOrLoginCalls':False,'ownerDesktopInput':False,'publicEngineImagesIncluded':False}
        (out/'report.private.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        suffix='-providers' if args.providers else ''
        (ROOT/f'.phase0-artifacts/native-first-setup-{args.platform}{suffix}-check.private.json').write_text(json.dumps({'folder':str(out),**report},indent=2),encoding='utf-8')
        print(json.dumps({'nativeSetupChecks':len(checks),'passed':True,'evidence':str(out.relative_to(ROOT))}),flush=True)
    finally:
        if (state/'installation.json').exists() and (state/'runtime.env').exists():
            record=json.loads((state/'installation.json').read_text(encoding='utf-8'));assert record['project']==project and project.startswith('camus-native-setup-check-')
            for v in inspect():assert v['Config']['Labels']['app.camus.station.installation']==record['installationId']
            compose('down','--volumes','--remove-orphans',timeout=120)
            assert not inspect()
            assert not command(['docker','volume','ls','-q','--filter',f'label=com.docker.compose.project={project}']).strip()
        assert inventory()==owner
        print('Only isolated native setup resources removed; original owner profile preserved',flush=True)


if __name__=='__main__':main()
