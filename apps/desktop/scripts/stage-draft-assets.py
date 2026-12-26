"""Upload only bounded desktop candidates to an existing private draft release.

Publishing is deliberately absent. Exact target commit and draft state are
required; personal engine images and raw QA are never eligible asset inputs.
"""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess

ROOT=Path(__file__).resolve().parents[3]
REPO='hyvvs/camus-station'
TAG='v0.1.0'


def gh(*args):
    return subprocess.check_output(['gh',*args],cwd=ROOT,text=True,encoding='utf-8',timeout=120)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--platform',choices=['windows-x64','macos-arm64','macos-x64'],required=True);options=parser.parse_args()
    commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    out=ROOT/'.phase0-artifacts/desktop-candidate-assets'/commit[:12]/options.platform
    manifest=json.loads((out/f'Camus-Station-0.1.0-{options.platform}-manifest.json').read_text(encoding='utf-8'))
    assert manifest['sourceCommit']==commit and manifest['scope']=='desktop-client-candidate' and manifest['privateEngineImagesIncluded'] is False
    drafts=[r for r in json.loads(gh('api',f'repos/{REPO}/releases?per_page=100')) if r['tag_name']==TAG]
    if len(drafts)!=1 or drafts[0]['draft'] is not True or drafts[0]['target_commitish']!=commit:
        raise RuntimeError('Prepare a private draft for this exact source commit before staging assets')
    selected=[]
    for row in manifest['files']:
        name=row['file'];assert Path(name).name==name and name.startswith('Camus-Station-0.1.0-')
        path=out/name;assert path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest()==row['sha256']
        if options.platform=='windows-x64' or name.endswith('.dmg'):selected.append(path)
    selected.extend([out/f'Camus-Station-0.1.0-{options.platform}-SHA256SUMS.txt',out/f'Camus-Station-0.1.0-{options.platform}-manifest.json'])
    assert all(p.is_file() and p.parent==out for p in selected)
    gh('release','upload',TAG,'--repo',REPO,'--clobber',*[str(p) for p in selected])
    release=json.loads(gh('api',f"repos/{REPO}/releases/{drafts[0]['id']}"))
    assert release['draft'] is True and release['target_commitish']==commit
    assets={a['name']:a for a in release['assets']}
    for path in selected:
        asset=assets[path.name]
        if asset['size']!=path.stat().st_size or asset.get('digest')!='sha256:'+hashlib.sha256(path.read_bytes()).hexdigest():
            raise RuntimeError('Draft asset server checksum differs or was not provided')
    print(json.dumps({'draftAssetsStaged':len(selected),'platform':options.platform,'sourceCommit':commit,'published':False,'privateEngineImagesIncluded':False}))


if __name__=='__main__':main()
