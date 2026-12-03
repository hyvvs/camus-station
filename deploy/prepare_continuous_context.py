"""Copy reviewed source and immutable presentation assets into a unique build context."""
from pathlib import Path
import argparse, hashlib, json, secrets, shutil, subprocess
ROOT=Path(__file__).resolve().parents[1]

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--assets',required=True);args=parser.parse_args()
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
    shutil.copytree(ROOT/'apps/shell/public',out/'apps/shell/public',dirs_exist_ok=True)
    shutil.copytree(assets,out/'.phase0-artifacts/native-assets')
    shutil.copyfile(ROOT/'deploy/Dockerfile.continuous',out/'Dockerfile')
    (out/'source-inputs.json').write_text(json.dumps({'sourceCommit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'files':hashes},indent=2)+'\n',encoding='utf-8')
    print(out)

if __name__=='__main__':main()
