"""Copy reviewed source and immutable presentation assets into a unique build context."""
from pathlib import Path
import argparse, hashlib, json, os, secrets, shutil, subprocess
ROOT=Path(__file__).resolve().parents[1]

def require_build_headroom(path, minimum=10 * 1024**3):
    free=shutil.disk_usage(path).free
    if free < minimum:
        raise RuntimeError(f"Local Docker storage drive has {free / 1024**3:.2f} GiB free; {minimum / 1024**3:.2f} GiB required before another build. Preserve installed/rollback images and volumes when reclaiming build space.")

def guard_local_desktop_storage():
    if os.name!="nt": return
    disk=Path(os.environ.get("LOCALAPPDATA",""))/"Docker/wsl/disk/docker_data.vhdx"
    if not disk.is_file(): return
    host=os.environ.get("DOCKER_HOST","").strip()
    if not host:
        host=subprocess.check_output(["docker","context","inspect","--format","{{.Endpoints.docker.Host}}"],text=True,timeout=10).strip()
    if host.lower().startswith("npipe:"):
        require_build_headroom(disk.resolve())

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--assets',required=True);args=parser.parse_args()
    guard_local_desktop_storage()
    assets=(ROOT/args.assets).resolve();artifact=(ROOT/'.phase0-artifacts').resolve()
    if not assets.is_relative_to(artifact) or not (assets/'manifest.json').is_file():raise RuntimeError('Invalid immutable asset input')
    out=artifact/('continuous-context-'+secrets.token_hex(5));out.mkdir()
    tracked=subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).decode().split('\0')
    selected={p for p in tracked if p.startswith(('apps/shell/','upstream/deeptutor/web/','upstream/openmaic/'))}
    for directory in ['apps/shell/continuous','apps/shell/scripts','apps/shell/components','apps/shell/tests','apps/shell/lib']:
        selected.update(p.relative_to(ROOT).as_posix() for p in (ROOT/directory).iterdir() if p.is_file())
    selected.update(['THIRD_PARTY_LICENSES.md','upstream/deeptutor/LICENSE'])
    hashes={}
    for name in sorted(selected):
        p=ROOT/name
        if not p.is_file() or any(v in p.parts for v in ['node_modules','.next']):continue
        if p.name.startswith('.env') or p.suffix in ['.pem','.key']:continue
        q=out/name;q.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,q)
        hashes[name]=hashlib.sha256(p.read_bytes()).hexdigest()
    # Reviewed tracked public inputs were copied above. Desktop/brand build
    # output is regenerated in prepare-continuous.mjs; do not pull unrelated
    # untracked workspace images or stale generated bundles into this context.
    shutil.copytree(assets,out/'.phase0-artifacts/native-assets')
    shutil.copyfile(ROOT/'deploy/Dockerfile.continuous',out/'Dockerfile')
    (out/'source-inputs.json').write_text(json.dumps({'sourceCommit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'files':hashes},indent=2)+'\n',encoding='utf-8')
    print(out)

if __name__=='__main__':main()
