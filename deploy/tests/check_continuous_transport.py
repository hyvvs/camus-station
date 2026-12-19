"""Disposable Caddy transport acceptance with feature off and on; no owner stack."""
from pathlib import Path
import os, secrets, socket, subprocess, sys, tempfile

ROOT = Path(__file__).resolve().parents[2]
ARTIFACTS = ROOT / '.phase0-artifacts'
COMPOSE = ROOT / 'deploy/compose.proxy-smoke.yaml'


def main():
    project = 'camus-transport-' + secrets.token_hex(5)
    ARTIFACTS.mkdir(exist_ok=True)
    desktop = Path(os.environ.get('ProgramFiles', 'C:/Program Files')) / 'Docker/Docker/resources/cli-plugins/docker-compose.exe'
    cli = [str(desktop)] if os.name == 'nt' and desktop.is_file() else ['docker', 'compose']
    def docker(*args):
        return subprocess.check_output(['docker', *args], cwd=ROOT, text=True, timeout=30).strip().splitlines()
    existing, volumes = set(docker('ps', '-aq')), set(docker('volume', 'ls', '-q'))
    def free():
        with socket.socket() as sock:
            assert sock.connect_ex(('127.0.0.1', 18080)) != 0, 'Dedicated transport test port is occupied'
    free()
    with tempfile.TemporaryDirectory(prefix='transport-', dir=ARTIFACTS) as tmp:
        empty = Path(tmp)/'empty.env'; empty.write_text('', encoding='utf-8')
        base = [*cli, '--env-file', str(empty), '-f', str(COMPOSE), '-p', project]
        env = {k:v for k,v in os.environ.items() if k.upper() in {'SYSTEMROOT','WINDIR','PATH','PATHEXT','USERPROFILE','HOMEDRIVE','HOMEPATH','TEMP','TMP','APPDATA','LOCALAPPDATA'}}
        def compose(*args):
            subprocess.run([*base, *args], cwd=ROOT, env=env, check=True, timeout=90, stdout=subprocess.DEVNULL)
        try:
            for mode, script in [('0', 'check_proxy.py'), ('1', 'check_continuous_proxy.py')]:
                env['CAMUS_CONTINUOUS_FRONTEND'] = mode
                compose('config', '--quiet'); compose('up', '-d', '--no-build', '--pull', 'never')
                import time
                from http.client import HTTPConnection
                for _ in range(40):
                    try:
                        conn=HTTPConnection('127.0.0.1',18080,timeout=1);conn.request('GET','/',headers={'Host':'shell.localhost'});response=conn.getresponse();response.read();conn.close()
                        if response.status==200:break
                    except OSError:pass
                    time.sleep(.25)
                else:raise RuntimeError('Synthetic Caddy readiness failed')
                subprocess.run([sys.executable,'-B',str(ROOT/'deploy/tests'/script)],cwd=ROOT,env=env,check=True,timeout=40)
                print('PASS edge feature mode '+mode,flush=True)
        finally:
            compose('down','--volumes','--remove-orphans')
            assert not docker('ps','-aq','--filter','label=com.docker.compose.project='+project)
            assert not docker('volume','ls','-q','--filter','label=com.docker.compose.project='+project)
            assert not docker('network','ls','-q','--filter','label=com.docker.compose.project='+project)
            assert existing <= set(docker('ps','-aq')) and volumes <= set(docker('volume','ls','-q'))
            free(); print('PASS only isolated test resources removed; pre-existing containers/volumes retained; port closed',flush=True)


if __name__=='__main__':main()
