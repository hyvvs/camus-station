"""Rehearse optional API activation on a trusted local cold backup.

No published ports, external networks, persistent restore volumes or model
calls. Compare app state inside the clone and report only check outcomes.
"""
import argparse
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import shutil
import subprocess
import sys
import tarfile
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "deploy/desktop"), str(ROOT / "deploy")]
from generate_recipe import generate, SERVICES
from prepare_runtime import inventory

OWNER = "merge-kit-local-owner_"
LABEL = "camus.provider-restore"
VOLUMES = {"classroom-data", "classroom-postgres", "gateway-state", "tutor-cliapps",
           "tutor-data", "tutor-outputs", "tutor-redis", "tutor-workspace"}
MIB = 2 ** 20


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def reserve():
    if os.name == "nt":
        require(shutil.disk_usage("C:/").free >= 15 * 2**30, "Insufficient RAM-test disk reserve")
        require(ROOT.drive.upper() != "C:", "Use the off-system checkout")


def check_archives(folder):
    manifest = json.loads((folder / "manifest-private.json").read_bytes())
    require(manifest["consistentShutdown"] is True and manifest["status"] == "archives-verified",
            "A verified cold backup is required")
    require(set(manifest["volumes"]) == {OWNER + v for v in VOLUMES}, "Wrong volume set")
    paths = {}
    total = 0
    for name in sorted(VOLUMES):
        filename = OWNER + name + ".tar.gz"
        info = manifest["archives"][filename]
        archive = folder / filename
        require(archive.resolve(strict=True) == archive, "Unexpected archive link")
        with archive.open("rb") as stream:
            require(info["completeReadVerified"] and archive.stat().st_size == info["bytes"]
                    and hashlib.file_digest(stream, "sha256").hexdigest() == info["sha256"],
                    "Backup checksum mismatch")
        with tarfile.open(archive, "r:gz") as source:
            members = source.getmembers()
            require(len(members) == info["members"], "Invalid archive inventory")
            size = 0
            for member in members:
                path = PurePosixPath(member.name)
                require(not path.is_absolute() and ".." not in path.parts
                        and (member.isfile() or member.isdir()), "Unsupported archive entry")
                size += member.size
            total += size
            require(size <= 112 * MIB and total <= 256 * MIB, "Backup exceeds RAM restore budget")
        paths[name] = (archive, info["sha256"])
    return paths


def isolate(config, volumes):
    require(set(config["services"]) == SERVICES and set(config["volumes"]) == VOLUMES,
            "Unexpected deployment")
    require(set(volumes) == VOLUMES, "Incomplete temporary volume set")
    key = next(iter(volumes))
    prefix = volumes[key].removesuffix("-" + key)
    require(re.fullmatch("camus-restored-[0-9a-f]{12}", prefix)
            and all(value == prefix + "-" + k for k, value in volumes.items()),
            "Only temporary restore volumes are permitted")
    config["volumes"] = {key: {"external": True, "name": value} for key, value in volumes.items()}
    require(not any(config.get(k) for k in ("configs","secrets","include","name")), "External project inputs")
    for network in config["networks"].values():
        require(not network.get("external") and not network.get("name"), "External network")
        network.update(internal=True)
    for service in config["services"].values():
        require(not any(service.get(k) for k in ("network_mode", "privileged", "container_name",
                "extra_hosts", "devices", "volumes_from", "build", "env_file",
                "pid", "ipc", "secrets", "configs", "external_links", "provider", "use_api_socket")), "Unexpected host access")
        require(re.fullmatch(r"sha256:[0-9a-f]{64}", service["image"]), "Unpinned image")
        require(service.get("networks") and set(service["networks"]) <= set(config["networks"]),
                "Missing isolated network")
        require("SYS_ADMIN" not in service.get("cap_add", []), "Unexpected capabilities")
        for mount in service.get("volumes", []):
            require(mount["type"] == "volume" and mount["source"] in VOLUMES, "Non-clone mount")
        service.pop("ports", None)
        service.update(restart="no", logging={"driver": "none"})
    config["services"]["gateway"]["environment"]["GATEWAY_LOCAL_USERNAME"] = "${GATEWAY_LOCAL_USERNAME:?}"


def docker(*args, check=True, data=None, timeout=160):
    from provision_local_owner import clean_env
    result = subprocess.run(["docker", *map(str, args)], input=data, capture_output=True,
                            timeout=timeout, env=clean_env(), cwd=ROOT)
    if check and result.returncode:
        # CLI diagnostics may contain expanded settings. Never echo them.
        raise RuntimeError("Restore command failed in " + args[0] + " (exit " + str(result.returncode) + ")")
    return result


EXTRACT = """
from pathlib import Path
import hashlib, os, tarfile
dest = Path('/restore')
assert any(row.split()[4] == '/restore' and ' - tmpfs ' in row for row in Path('/proc/self/mountinfo').read_text().splitlines())
assert not list(dest.iterdir())
with open('/snapshot', 'rb') as f:
    assert hashlib.file_digest(f, 'sha256').hexdigest() == __import__('sys').argv[1]
with tarfile.open('/snapshot', 'r:gz') as archive:
    entries = archive.getmembers()
    archive.extractall(dest, filter='data')
    # Read in archive order. Rewinding a large compressed database per
    # member would require re-inflating it thousands of times.
    for item in entries:
        out = dest / item.name
        if item.isfile():
            with out.open('rb') as f, archive.extractfile(item) as source:
                assert hashlib.file_digest(f, 'sha256').digest() == hashlib.file_digest(source, 'sha256').digest()
    for item in reversed(entries):
        out = dest / item.name
        os.chown(out, item.uid, item.gid)
        os.chmod(out, item.mode & 0o777)
"""


def hold_volumes(stack, run, prefix, volumes, image, size=160, *, sizes=None):
    require(re.fullmatch(r"camus-restored-[0-9a-f]{12}", prefix) and prefix == "camus-restored-" + run
            and all(name == prefix + "-" + key for key, name in volumes.items()),
            "Only fresh test volumes are allowed")
    def remove(name):
        row, = json.loads(docker("volume", "inspect", name).stdout)
        require(row["Labels"].get(LABEL) == run and row["Options"]["type"] == "tmpfs",
                "Refusing to remove unrelated storage")
        docker("volume", "rm", name)

    mounts = []
    for key, name in volumes.items():
        require(docker("volume", "inspect", name, check=False).returncode != 0, "Volume collision")
        limit = (sizes or {}).get(key, size)
        docker("volume", "create", "--driver", "local", "--label", LABEL + "=" + run,
               "--opt", "type=tmpfs", "--opt", "device=tmpfs", "--opt", f"o=size={limit}m,nosuid,nodev", name)
        stack.callback(remove, name)
        mounts += ["--mount", f"type=volume,source={name},target=/keep/{key},volume-nocopy"]
    # Hold the temporary filesystems open across API replacement.
    helper = ["run", "--rm", "--pull=never", "--network=none", "--read-only",
              "--label", "com.docker.compose.project=" + prefix + "-extract",
              "--log-driver=none", "--cap-drop=ALL", "--security-opt=no-new-privileges:true"]
    cid = docker(*helper, "-d", "--name", prefix + "-hold", "--label", LABEL + "=" + run,
                 *mounts, "--entrypoint", "python", image, "-IB", "-c", "import time;time.sleep(1800)").stdout.decode().strip()
    require(re.fullmatch("[a-f0-9]{64}", cid), "Missing temporary holder")
    stack.callback(docker, "rm", "-f", cid)
    return helper


def restore(stack, run, prefix, volumes, paths, image, *, sizes=None):
    helper = hold_volumes(stack, run, prefix, volumes, image, sizes=sizes)
    for key, (archive, checksum) in paths.items():
        docker(*helper, "--cap-add=CHOWN", "--cap-add=DAC_OVERRIDE", "--cap-add=FOWNER", "--user=0:0",
               "--mount", f"type=volume,source={volumes[key]},target=/restore,volume-nocopy",
               "--mount", f"type=bind,source={archive},target=/snapshot,readonly",
               "--entrypoint", "python", image, "-IB", "-c", EXTRACT, checksum)
    print("PASS eight archives restored and byte-verified on temporary filesystems", flush=True)


READY = """
from http.client import HTTPConnection
import os, urllib.parse
host = urllib.parse.urlparse(os.environ['GATEWAY_AUTHORITY_ORIGIN']).netloc
for service, port, path in [('caddy', 8080, '/'), ('caddy', 8080, '/gateway/auth/csrf'),
                            ('tutor-core-api', 8001, '/api/auth/status'), ('classroom', 3000, '/api/health')]:
    conn = HTTPConnection(service, port, timeout=3)
    conn.request('GET', path, headers={'Host':host} if service == 'caddy' else {})
    response = conn.getresponse()
    response.read()
    assert response.status == 200
    conn.close()
"""

# All response bodies stay in memory inside the isolated gateway.
PROBE = """
import hashlib, http.cookies, http.client, json, os, sys, urllib.parse
expected = sys.argv[1] == 'yes'
origin = os.environ['GATEWAY_AUTHORITY_ORIGIN']
jar = {}

def call(path, body=None):
    conn = http.client.HTTPConnection('caddy', 8080, timeout=20)
    headers = {'Host':urllib.parse.urlparse(origin).netloc, 'Origin':origin,
               'Cookie':'; '.join(k+'='+v for k,v in jar.items())}
    if body is not None:
        headers.update({'Content-Type':'application/json','X-CSRF-Token':csrf})
    conn.request('GET' if body is None else 'POST', path,
                 None if body is None else json.dumps(body), headers)
    response = conn.getresponse()
    raw = response.read()
    assert response.status == 200
    for name,value in response.getheaders():
        if name.lower() == 'set-cookie':
            jar.update({k:v.value for k,v in http.cookies.SimpleCookie(value).items()})
    conn.close()
    return json.loads(raw)

def get(path):
    return call('/native/tutor/api/'+path)

csrf = call('/gateway/auth/csrf')['csrfToken']
assert call('/gateway/workspace/open', {})['authenticated'] is True
assert get('auth/status')['authenticated'] is True
stages = call('/api/stages')['stages']
assert isinstance(stages,list)
modules = get('modules')['modules']
assert len(modules)==25 and all(m['ready'] for m in modules)
ready = call('/gateway/connections/readiness')
assert ready['modelRequestsMade'] is False
assert all(x['status']=='available' for x in ready['engines'])
assert sorted(len(x['rows']) for x in ready['engines']) == [8,21]
matrix = get('partners/channels/schema')['channels']['matrix']
assert matrix['available'] is expected and not matrix['default_config']['enabled']
providers = {p['id']:p for p in get('knowledge-bases/rag-providers')['providers']}
for name in ['lightrag','graphrag']:
    assert providers[name]['configured'] is expected
    checks = get('knowledge-bases/rag-pipelines/'+name+'/preflight')['checks']
    assert any(r['key']=='package' and r['ok'] is expected for r in checks)
partners = {}
for row in get('partners'):
    key = row['partner_id']
    config = get('partners/'+key)
    assert not (config.get('channels') or {}).get('matrix',{}).get('enabled')
    partners[key] = [{k:v for k,v in config.items()
                      if k not in ('running','started_at','provisioning','last_reload_error')},
                     get('partners/'+key+'/soul')]
groups = {g['group_id']:[{k:v for k,v in g.items() if k!='members'},
          get('partner-groups/'+g['group_id']+'/sessions')] for g in get('partner-groups')}
docs = {d['id']:get('documents/'+d['id']) for d in get('documents')['documents']}
memory = {d['layer']+'/'+d['key']:get('memory/doc/'+d['layer']+'/'+d['key'])
          for d in get('memory/overview')['docs'] if d['exists']}
desktop = call('/gateway/desktop')
sessions = get('sessions?all_workspaces=true&limit=200')
rows = sessions if isinstance(sessions,list) else sessions['sessions']
assert len(rows)<200
values = dict(tutorSettings=get('settings/catalog'), classroomSettings=call('/api/model-config'),
              learning=call('/gateway/connections')['learning'], stages=stages,
              sessionIds=sorted(str(x.get('id',x.get('session_id'))) for x in rows),
              desktop={k:desktop[k] for k in ('revision','appearance','themes','backgrounds')},
              notebooks=get('notebooks'), materials=call('/gateway/study-context/materials'),
              documents=docs, partners=partners, groups=groups, memory=memory)
print(json.dumps({k:hashlib.sha256(json.dumps(v, sort_keys=True).encode()).hexdigest()
                  for k,v in values.items()}))
"""


def exercise(compose, file, config, selected, volumes, prefix):
    api = config['services']['tutor-core-api']
    standard = deepcopy(api)
    others = baseline = previous_api = None
    for phase, optional in [('baseline', False), ('activation', True), ('restart', True),
                            ('rollback', False), ('reactivation', True)]:
        reserve()
        print('Checking ' + phase, flush=True)
        if phase == 'restart':
            compose('restart', 'gateway', 'tutor-core-api', 'classroom')
        else:
            api.update(selected if optional else standard)
            file.write_text(json.dumps(config), encoding='utf-8')
            compose('up', '-d', '--no-build', '--pull', 'never',
                    *([] if baseline is None else ['--no-deps', 'tutor-core-api']))
        ids = compose('ps', '-aq').stdout.decode().split()
        require(len(ids) == len(SERVICES), 'Missing restored service')
        containers = json.loads(docker('inspect', *ids).stdout)
        actual = {}
        mounts = set()
        networks = set()
        for row in containers:
            name = row['Config']['Labels']['com.docker.compose.service']
            require(row['Image'] == config['services'][name]['image'], 'Wrong image')
            require(not row['HostConfig']['PortBindings'], 'Unexpected published port')
            for mount in row['Mounts']:
                if mount['Type'] != 'tmpfs':
                    require(mount['Type'] == 'volume', 'Unexpected host mount')
                    mounts.add(mount['Name'])
            networks.update(row['NetworkSettings']['Networks'])
            if name == 'tutor-core-api':
                if previous_api:
                    require((row['Id'] == previous_api) == (phase == 'restart'), 'Wrong API replacement')
                previous_api = row['Id']
            else:
                actual[name] = row['Id']
        require(mounts == set(volumes.values()), 'Unexpected volumes')
        require(networks == {prefix+'_'+k for k in config['networks']}, 'Unexpected network')
        require(all(n['Internal'] for n in json.loads(docker('network','inspect',*networks).stdout)),
                'Network is not internal')
        require(others is None or others == actual, 'A non-API container was replaced')
        others = actual
        for _ in range(75):
            if not compose('exec','-T','gateway','python','-IB','-c',READY,check=False).returncode:
                break
            time.sleep(1)
        else:
            raise RuntimeError('Restored services did not become ready')
        result = compose('exec','-T','gateway','python','-IB','-', 'yes' if optional else 'no',
                         data=PROBE.encode(), check=False)
        if result.returncode:
            lines = re.findall(rb'File "<stdin>", line (\d+)', result.stderr)
            raise RuntimeError('Clone check failed at probe lines ' + str(lines))
        state = json.loads(result.stdout)
        if baseline is None:
            baseline = state
        require(baseline == state, 'Changed state categories ' + str([k for k in baseline if baseline[k]!=state.get(k)]))
        print(f'PASS {phase} · preserved {len(state)} categories, both transports, 25 modules, '
              '29 readiness rows, Matrix and both graph inventories', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backup', required=True, type=Path)
    parser.add_argument('--providers', required=True)
    args = parser.parse_args()
    reserve()
    folder = args.backup.resolve(strict=True)
    paths = check_archives(folder)
    env = folder / 'deploy/gateway.owner.env'
    require(env.resolve(strict=True) == env and env.is_file(), 'Unexpected backup environment')
    require(not any(os.environ.get(k) for k in ('DOCKER_HOST', 'DOCKER_CONTEXT')), 'Explicit Docker target')
    context = json.loads(docker('context', 'inspect').stdout)[0]
    endpoint = context['Endpoints']['docker']['Host']
    require(endpoint in ('npipe:////./pipe/dockerDesktopLinuxEngine', 'npipe:////./pipe/docker_engine',
                         'unix:///var/run/docker.sock'), 'A local Docker Desktop engine is required')
    require(docker('info','--format','{{.OperatingSystem}}').stdout.strip() == b'Docker Desktop',
            'Docker Desktop required')
    before = inventory()
    pointer = generate('windows', provider_image=args.providers)
    require(set(pointer['optionalProviders']['profiles']) == {'matrix','graph','light'}, 'Incomplete profile')
    output = Path(pointer['folder'])
    config = json.loads((output / 'compose.runtime.json').read_bytes())
    api = config['services']['tutor-core-api']
    selected = {k:deepcopy(api[k]) for k in ('command','image')}
    api.update(pointer['standardApi'])
    run = secrets.token_hex(6)
    prefix = 'camus-restored-' + run
    volumes = {k:prefix+'-'+k for k in sorted(VOLUMES)}
    isolate(config, volumes)
    file = output / 'restore.json'
    file.write_text(json.dumps(config), encoding='utf-8')

    def compose(*parts, **kw):
        return docker('compose','--env-file',env,'-p',prefix,'-f',file,'--profile','local',
                      '--profile','identity','--profile','tutor-core','--profile','classroom',*parts,**kw)

    compose('config','--quiet')
    for kind in ('container','network','volume'):
        require(not docker(kind,'ls','-q','--filter','label=com.docker.compose.project='+prefix).stdout.strip(),
                'Project collision')
    try:
        with ExitStack() as stack:
            restore(stack, run, prefix, volumes, paths, pointer['images']['gateway'])
            stack.callback(compose, 'down','--timeout','15')
            exercise(compose, file, config, selected, volumes, prefix)
    finally:
        require(before == inventory(), 'Owner inventory changed')
    require(not docker('volume','ls','-q','--filter','label='+LABEL+'='+run).stdout.strip(),
            'Temporary restore volumes remain')
    require(not compose('ps','-aq').stdout.strip(), 'Temporary services remain')
    require(not docker('network','ls','-q','--filter','label=com.docker.compose.project='+prefix).stdout.strip(),
            'Temporary networks remain')
    reserve()
    print('PASS clone removed · installed service IDs, mounts and images unchanged')


if __name__ == '__main__':
    main()
