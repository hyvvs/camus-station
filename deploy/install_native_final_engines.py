"""Build/install the exact approved remaining engines offline; acceptance is separate."""
from importlib import metadata
from pathlib import Path
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

SOURCE = Path('/engine-source')
BUILT = Path('/tmp/camus-engine-wheels')
MODULES = ['parser-docling', 'parser-markitdown', 'parser-pymupdf4llm', 'renderer-manim']
APPROVAL = 'Approve this exact local engine profile'


def run(argv, **kwargs):
    return subprocess.run(list(map(str, argv)), check=True, **kwargs)


def external():
    return {re.sub(r'[-_.]+', '-', d.metadata['Name']).lower(): d.version
            for d in metadata.distributions() if not d.metadata['Name'].lower().startswith('deeptutor')}


def system_packages():
    body = subprocess.check_output(['dpkg-query', '-W', '-f=${Package}\t${Version}\t${db:Status-Status}\n'], text=True)
    return {n:v for n,v,s in (line.split('\t') for line in body.splitlines()) if s == 'installed'}


def verify_inputs():
    record = json.loads((SOURCE/'dependency-inputs.json').read_text(encoding='utf-8'))
    inputs = json.loads((SOURCE/'source-inputs.json').read_text(encoding='utf-8'))
    if record.get('ownerApproval', {}).get('response') != APPROVAL or not inputs.get('localPersonalUseOnly') or inputs['modules'] != MODULES:
        raise RuntimeError('Exact personal remaining-engine approval required')
    for name,digest in {**inputs['files'], **inputs['artifacts']}.items():
        path = SOURCE/name
        if not path.resolve().is_relative_to(SOURCE) or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise RuntimeError('Reviewed native/artifact input changed: '+name)
        target = Path('/app')/name
        if name.startswith(('deeptutor/', 'deeptutor_cli/')) and target.is_file():
            source_hash = hashlib.sha256(path.read_bytes().replace(b'\r\n',b'\n')).hexdigest()
            target_hash = hashlib.sha256(target.read_bytes().replace(b'\r\n',b'\n')).hexdigest()
            patch = inputs.get('nativePatches', {}).get(name)
            if patch:
                if name != 'deeptutor/agents/math_animator/layout_probe.py' or source_hash != patch['sourceNormalizedSha256'] or target_hash != patch['baseNormalizedSha256']:
                    raise RuntimeError('Recorded one-line native patch/base changed')
            elif source_hash != target_hash:
                raise RuntimeError('Native source differs from immutable runtime: '+name)
    return record, inputs


def install_system(record, scope):
    before = system_packages()
    mime = Path('/etc/mime.types')
    mime_before = mime.read_bytes() if mime.exists() else None
    additions = {x['package']:x['version'] for x in record['systemPackages'] if scope in x['scope']}
    if len(additions) != (135 if scope == 'build' else 183) or set(before)&set(additions):
        raise RuntimeError('Reviewed all-new system closure/base changed')
    paths = []
    for row in record['systemPackages']:
        if scope not in row['scope']:
            continue
        path = SOURCE/'packages'/row['file']
        if path.parent != SOURCE/'packages' or hashlib.sha256(path.read_bytes()).hexdigest() != row['sha256']:
            raise RuntimeError('Reviewed system archive changed')
        identity = subprocess.check_output(['dpkg-deb', '-f', str(path), 'Package', 'Version', 'Architecture'], text=True)
        if identity != 'Package: '+row['package']+'\nVersion: '+row['version']+'\nArchitecture: '+row['architecture']+'\n':
            raise RuntimeError('System archive identity changed')
        paths.append(path)
    policy = Path('/usr/sbin/policy-rc.d')
    original = policy.read_bytes() if policy.exists() else None
    mode = policy.stat().st_mode & 0o777 if original is not None else None
    try:
        policy.write_bytes(b'#!/bin/sh\nexit 101\n')
        policy.chmod(0o755)
        environment = {**os.environ, 'DEBIAN_FRONTEND':'noninteractive'}
        # Debian's system Python has real Pre-Depends. Satisfy those in order,
        # without --force or a resolver download, before the remaining closure.
        for name in ('libpython3.13-minimal', 'python3.13-minimal', 'python3-minimal'):
            if name in additions:
                row = next(x for x in record['systemPackages'] if x['package'] == name)
                path = SOURCE/'packages'/row['file']
                run(['dpkg', '--unpack', path], env=environment)
                run(['dpkg', '--configure', name], env=environment)
                paths.remove(path)
        run(['dpkg', '--unpack', *paths], env=environment)
        run(['dpkg', '--force-confdef', '--force-confold', '--configure', '--pending'], env=environment)
    finally:
        if original is None:
            policy.unlink()
        else:
            policy.write_bytes(original)
            policy.chmod(mode)
    if mime_before is not None and mime.read_bytes() != mime_before:
        raise RuntimeError('Existing native MIME configuration changed')
    if system_packages() != {**before, **additions}:
        raise RuntimeError('Unapproved existing system package drift')
    audit = subprocess.run(['dpkg', '--audit'], text=True, capture_output=True, check=True)
    if audit.stdout.strip() or audit.stderr.strip():
        raise RuntimeError('Incomplete system package configuration')
    run(['ldconfig'])
    return additions


def build(record, inputs):
    before = external()
    install_system(record, 'build')
    tools = [x for x in record['pythonArtifacts'] if x['scope'] == 'build']
    run([sys.executable, '-m', 'pip', 'install', '--no-index', '--no-deps', *[SOURCE/'wheels'/x['wheel'] for x in tools]])
    expected = {**before, **{re.sub(r'[-_.]+','-',x['name']).lower():x['version'] for x in tools}}
    if external() != expected:
        raise RuntimeError('Unapproved build-tool version drift')
    run([sys.executable, '-m', 'pip', 'check'])
    BUILT.mkdir()
    for row in record['sourceArchives']:
        if row['scope'] == 'runtime-source-build':
            run([sys.executable, '-m', 'pip', 'wheel', '--no-index', '--no-deps', '--no-build-isolation', '--wheel-dir', BUILT, SOURCE/'sources'/row['archive']])
    command = [sys.executable, SOURCE/'scripts/build_modules.py', '--output', BUILT]
    for name in MODULES:
        command += ['--module', name]
    run(command, cwd=SOURCE)
    wheels = sorted(BUILT.glob('*.whl'))
    names = {p.name.split('-')[0] for p in wheels}
    if names != {'pycairo','manimpango', *{'deeptutor_'+n.replace('-','_') for n in MODULES}} or len(wheels) != 6:
        raise RuntimeError('Unexpected built native/source wheel set')
    hashes = {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in wheels}
    (BUILT/'build.json').write_text(json.dumps({'sourceCommit':inputs['sourceCommit'], 'wheels':hashes, 'localPersonalUseOnly':True}, indent=2)+'\n', encoding='utf-8')
    print('PASS original native/source wheels built offline; build tools remain in separate stage', flush=True)


def install_video(record):
    source = SOURCE/'deeptutor/agents/video_lesson/remotion'
    if hashlib.sha256((source/'package-lock.json').read_bytes()).hexdigest() != record['nodeLockSha256']:
        raise RuntimeError('Original video lock changed')
    if subprocess.check_output(['node','--version'],text=True).strip() != 'v22.23.4':
        raise RuntimeError('Approved Node version changed')
    target = Path('/usr/share/camus/video-runtime/remotion')
    target.mkdir(parents=True, exist_ok=False)
    cache = Path('/tmp/camus-final-engine-npm-cache')
    environment = {**os.environ, 'npm_config_cache':str(cache), 'npm_config_update_notifier':'false'}
    for name in ('package.json', 'package-lock.json'):
        shutil.copyfile(source/name, target/name)
    for row in record['nodePackages']:
        path = SOURCE/'node-tarballs'/row['archive']
        if 'sha512-'+base64.b64encode(hashlib.sha512(path.read_bytes()).digest()).decode() != row['integrity']:
            raise RuntimeError('Original npm lock integrity changed')
        run(['npm','cache','add',path,'--offline','--ignore-scripts','--no-audit','--no-fund'], env=environment, stdout=subprocess.DEVNULL)
    run(['npm','ci','--offline','--ignore-scripts','--omit=dev','--no-audit','--no-fund'], env=environment, cwd=target)
    for name,version in json.loads((source/'package.json').read_text(encoding='utf-8'))['dependencies'].items():
        actual = json.loads((target/'node_modules'/name/'package.json').read_text(encoding='utf-8'))['version']
        if actual != version:
            raise RuntimeError('Original video dependency version changed')
    run(['node', '-e', "require('esbuild').transformSync('const x: number = 1', {loader:'ts'}); console.log('PASS actual original esbuild')"], cwd=target)
    shutil.rmtree(cache)


def runtime(record, inputs):
    sys.path[:] = [p for p in sys.path if Path(p).resolve() != SOURCE]
    from deeptutor.modules.catalog import installed, manifests, module_statuses, source_checkout
    base = {n for n in manifests() if installed(n)}
    if source_checkout() or len(base) != 21 or base&set(MODULES):
        raise RuntimeError('Expected immutable twenty-one-module parent')
    before = external()
    additions = install_system(record, 'runtime')
    built = Path('/engine-built')
    build_record = json.loads((built/'build.json').read_text(encoding='utf-8'))
    if not build_record.get('localPersonalUseOnly') or build_record['sourceCommit'] != inputs['sourceCommit']:
        raise RuntimeError('Built native/source wheel provenance changed')
    for name,digest in build_record['wheels'].items():
        path = built/name
        if path.parent != built or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise RuntimeError('Built native/source wheel changed')
    pins = [x for x in record['pythonArtifacts'] if x['scope'] == 'runtime']
    expected = dict(before)
    allowed = {x['name']:(x['from'],x['to']) for x in record['pythonExistingVersionChanges']}
    for row in pins:
        name = re.sub(r'[-_.]+','-',row['name']).lower()
        if name in before and before[name] != row['version'] and allowed.get(name) != (before[name],row['version']):
            raise RuntimeError('Unapproved existing Python change: '+name)
        expected[name] = row['version']
    for row in record['sourceArchives']:
        if row['scope'] == 'runtime-source-build':
            expected[re.sub(r'[-_.]+','-',row['name']).lower()] = row['version']
    run([sys.executable,'-m','pip','install','--no-index','--no-deps',*[SOURCE/'wheels'/x['wheel'] for x in pins],*[built/n for n in build_record['wheels']]])
    if external() != expected:
        raise RuntimeError('Unapproved Python version/addition drift')
    run([sys.executable,'-m','pip','check'])
    for relative in inputs.get('nativePatches', {}):
        shutil.copyfile(SOURCE/relative, Path('/app')/relative)
    asset_root = Path('/usr/share/camus/parser-assets/docling')
    for row in record['modelAssets']:
        target = asset_root/row['target']
        if not target.resolve().is_relative_to(asset_root) or target.exists():
            raise RuntimeError('Never overwrite existing parser asset')
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(SOURCE/'model-assets'/row['target'], target)
    install_video(record)
    notices = Path('/usr/share/licenses/camus-native-final-engines')
    shutil.copytree(SOURCE/'notices', notices)
    shutil.copyfile(SOURCE/'dependency-inputs.json',notices/'dependency-inputs.json')
    states = module_statuses()
    if {r['id'] for r in states if r['installed']} != base|set(MODULES):
        raise RuntimeError('Original module catalogue drift')
    Path('/usr/share/camus/native-final-engines-build.json').write_text(json.dumps({'sourceCommit':inputs['sourceCommit'],'localPersonalUseOnly':True,'exactSystemAdditions':additions,'existingSystemVersionsUnchanged':True,'pythonExistingVersionChanges':record['pythonExistingVersionChanges'],'otherExistingPythonVersionsUnchanged':True,'builtWheels':build_record,'nativePatches':inputs.get('nativePatches',{}),'nativeStatuses':states,'sourceHashes':inputs['files'],'actualOperationAcceptance':'required separately; generated Manim containment required before owner activation'},indent=2)+'\n',encoding='utf-8')
    print('PASS approved remaining engines installed offline; pip/dpkg audits; catalogue has 25 modules; actual operation/security acceptance remains',flush=True)


if __name__ == '__main__':
    record, inputs = verify_inputs()
    {'build':build,'runtime':runtime}[sys.argv[1]](record,inputs)
