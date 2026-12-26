"""Read-only verification of the private draft's complete cross-platform set."""
from pathlib import Path
import hashlib
import json
import subprocess

ROOT=Path(__file__).resolve().parents[3]
REPO='hyvvs/camus-station'
TAG='v0.1.0'
PLATFORMS=['windows-x64','macos-arm64','macos-x64']


def api(path,raw=False):
    args=['gh','api',path]
    if raw:args+=['-H','Accept: application/octet-stream']
    data=subprocess.check_output(args,cwd=ROOT,timeout=120)
    return data if raw else json.loads(data)


def main():
    releases=[r for r in api(f'repos/{REPO}/releases?per_page=100') if r['tag_name']==TAG]
    assert len(releases)==1 and releases[0]['draft'] is True
    release=releases[0];assets={row['name']:row for row in release['assets']}
    assert len(assets)==14,'The three-platform candidate set is incomplete'
    expected_names=set()
    for platform in PLATFORMS:
        name=f'Camus-Station-0.1.0-{platform}-manifest.json';expected_names.add(name)
        data=api(f"repos/{REPO}/releases/assets/{assets[name]['id']}",True)
        assert assets[name]['digest']=='sha256:'+hashlib.sha256(data).hexdigest()
        manifest=json.loads(data)
        assert manifest['sourceCommit']==release['target_commitish'] and manifest['platform']==platform
        assert manifest['version']=='0.1.0' and manifest['scope']=='desktop-client-candidate' and manifest['privateEngineImagesIncluded'] is False
        for row in manifest['files']:
            expected_names.add(row['file']);asset=assets[row['file']]
            assert asset['digest']=='sha256:'+row['sha256'] and asset['size']==row['bytes'],f"Cross-platform asset mismatch: {platform} {row['file']}"
        checksum_name=f'Camus-Station-0.1.0-{platform}-SHA256SUMS.txt';expected_names.add(checksum_name)
        data=api(f"repos/{REPO}/releases/assets/{assets[checksum_name]['id']}",True)
        expected=''.join(f"{row['sha256']}  {row['file']}\n" for row in manifest['files']).encode()
        assert data==expected and assets[checksum_name]['digest']=='sha256:'+hashlib.sha256(data).hexdigest()
    assert set(assets)==expected_names,'An unexpected asset is present in the draft'
    print(json.dumps({'draftCandidateVerified':True,'platforms':PLATFORMS,'assets':len(assets),'sourceCommit':release['target_commitish'],'allServerDigestsAndCrossPlatformChecksumsMatch':True,'published':False}))


if __name__=='__main__':main()
