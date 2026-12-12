"""Validate opt-in topology using only synthetic configuration; starts nothing."""
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[2]
PATHS=['deploy/compose.dev.yaml','deploy/compose.owner-local.yaml',
       'deploy/compose.native-modules.yaml','deploy/compose.manim-worker.yaml']


def main():
    env=os.environ.copy()
    sources=[(ROOT/p).read_text(encoding='utf-8') for p in PATHS]
    for source in sources:
        for key in re.findall(r'\$\{([A-Z][A-Z0-9_]*)',source):
            env.pop(key,None)
    for source in sources:
        for key in re.findall(r'\$\{([A-Z][A-Z0-9_]*)\s*:\?',source):
            env[key]='synthetic-config-only'
    env.update(CAMUS_MANIM_WORKER_IMAGE='camus-manim-worker:probe',
               CAMUS_NATIVE_MODULE_IMAGE='camus-native-final-engines-personal-api:probe')
    with TemporaryDirectory(prefix='camus-render-compose-') as temp:
        blank=Path(temp)/'empty.env';blank.write_bytes(b'')
        command=['docker','compose','--env-file',str(blank)]
        for path in PATHS:
            command+=['-f',str(ROOT/path)]
        result=subprocess.run(command+['--profile','tutor-core','config','--no-env-resolution','--format','json'],
                              env=env,capture_output=True,text=True,encoding='utf-8',check=True)
    config=json.loads(result.stdout)
    api=config['services']['tutor-core-api'];worker=config['services']['manim-worker']
    assert set(api['networks'])=={'edge','tutor-internal','manim-private'}
    assert api['networks']['edge']['aliases']==['tutor']
    assert set(worker['networks'])=={'manim-private'} and config['networks']['manim-private']['internal'] is True
    assert not worker.get('ports') and not worker.get('volumes')
    assert worker['read_only'] and worker['user']=='1000:1000' and worker['cap_drop']==['ALL']
    assert 'no-new-privileges:true' in worker['security_opt']
    assert int(worker['mem_limit'])==2147483648 and worker['pids_limit']==256 and worker['cpus']==2
    assert worker['init'] and worker['restart']=='unless-stopped'
    assert api['environment']['CAMUS_MANIM_WORKER_URL']=='http://manim-worker:8086'
    print(json.dumps({'nativeNetworksAndAliasPreserved':True,'workerOnlyDedicatedInternalNetwork':True,
        'noPublishedPortsOrPersistentAppHostMounts':True,'nonRootReadOnlyNoCapabilities':True,
        'workerMemoryBytes':int(worker['mem_limit']),'workerPids':256,'workerCpus':2,'ownerEnvironmentLoaded':False},sort_keys=True))


if __name__=='__main__':main()
