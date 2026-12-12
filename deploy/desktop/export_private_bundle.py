"""Create and verify a private, data-free offline runtime image bundle.

Never publishes images. Only images from verified fresh local profile receipts
are exported; no container writable layer, volume, account or credential file.
"""
from pathlib import Path
import argparse
import hashlib
import json
import secrets
import shutil
import subprocess
import sys
import tarfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'deploy'))
from prepare_continuous_context import guard_local_desktop_storage


def main():
    guard_local_desktop_storage()
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--verify-existing',type=Path);options=parser.parse_args()
    runtime=json.loads((ROOT/'.phase0-artifacts/desktop-runtime-candidate.private.json').read_text(encoding='utf-8'))
    assert runtime['scope']=='private-local-personal-only' and runtime['publicRedistributionCleared'] is False
    recipes={}
    for platform in ['windows','macos']:
        test=json.loads((ROOT/f'.phase0-artifacts/desktop-fresh-runtime-{platform}-check.private.json').read_text(encoding='utf-8'))
        assert test['ok'] and test['freshComposeBootstrapVerified'] and not test['publicRedistributionCleared']
        candidates=[]
        for path in (ROOT/'.phase0-artifacts').glob('desktop-runtime-recipe-*/manifest.private.json'):
            record=json.loads(path.read_text(encoding='utf-8'))
            if record.get('platform')==platform and record.get('packagedProxySha256')==runtime['packagedProxySha256']:
                candidates.append((path,record))
        path,record=max(candidates,key=lambda row:row[0].stat().st_mtime)
        recipes[platform]=(path.parent/'compose.runtime.json',record)
    images=recipes['windows'][1]['images']
    assert images==recipes['macos'][1]['images'] and len(images)==10
    ids=sorted(set(images.values()))
    details=json.loads(subprocess.check_output(['docker','image','inspect',*ids],cwd=ROOT,timeout=60))
    assert {v['Id'] for v in details}==set(ids)
    # Conservative reserve even though shared image layers are exported once.
    estimated=sum(v['Size'] for v in details)
    if shutil.disk_usage(ROOT).free<estimated+10*1024**3:raise RuntimeError('Project drive lacks a safe offline-bundle reserve')
    if options.verify_existing:
        out=options.verify_existing.resolve()
        assert out.is_relative_to((ROOT/'.phase0-artifacts').resolve()) and out.name.startswith('desktop-private-bundle-')
        saved=json.loads((out/'manifest.private.json').read_text(encoding='utf-8'))
        assert saved['scope']=='private-local-personal-only' and saved['images']==images and saved['publicRedistributionCleared'] is False
    else:
        out=ROOT/'.phase0-artifacts'/('desktop-private-bundle-'+secrets.token_hex(5));out.mkdir(parents=True)
    archive=out/'camus-runtime-images.tar'
    manifest={'version':'0.1.0','scope':'private-local-personal-only','publicRedistributionCleared':False,'images':images,'recipes':{}}
    for platform,(source,record) in recipes.items():
        data=source.read_bytes();assert hashlib.sha256(data).hexdigest()==record['composeSha256']
        name=f'runtime-{platform}.compose.json';(out/name).write_bytes(data)
        manifest['recipes'][platform]={'file':name,'sha256':record['composeSha256'],'runtimeHostname':record['runtimeHostname']}
    (out/'manifest.private.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print(json.dumps({'exportingPrivateImageCount':len(ids),'conservativeGiB':round(estimated/1024**3,1),'outputOnProjectDrive':True}),flush=True)
    result=None if options.verify_existing else subprocess.run(['docker','image','save','--output',str(archive),*ids],cwd=ROOT,capture_output=True,timeout=1800)
    if result is not None:(out/'export.private.log').write_bytes(result.stdout+b'\n'+result.stderr)
    if result is not None and result.returncode:raise RuntimeError('Private image export failed; no data/images were removed')
    # Verify original config identities and every OCI blob without extracting
    # executable files or creating another large copy on C:.
    hashes={};metadata={}
    with tarfile.open(archive,mode='r|') as saved:
        for member in saved:
            if not member.isfile():continue
            source=saved.extractfile(member);h=hashlib.sha256();parts=[]
            retain=member.size<16*1024**2
            while True:
                part=source.read(1024**2)
                if not part:break
                h.update(part)
                if retain:parts.append(part)
            digest=h.hexdigest();hashes[member.name]=digest
            if member.name.startswith('blobs/sha256/') and member.name.rsplit('/',1)[1]!=digest:
                raise RuntimeError('An exported OCI blob checksum differs')
            if retain:
                try:metadata[member.name]=json.loads(b''.join(parts))
                except (ValueError,UnicodeDecodeError):pass
    # Docker's containerd store identifies these images by OCI index digest,
    # not by their platform config digest. Official multi-platform indexes may
    # describe unloaded architectures; verify the complete selected amd64 graph.
    index=metadata.get('index.json',{})
    exported_roots={row['digest'] for row in index.get('manifests',[])}
    assert set(ids)<=exported_roots,'Not all exact runtime image roots are in the export'
    expected_layers={row['Id']:row['RootFS']['Layers'] for row in details}
    def read_blob(digest):
        assert digest.startswith('sha256:') and len(digest)==71
        name='blobs/sha256/'+digest[7:]
        if hashes.get(name)!=digest[7:] or name not in metadata:
            raise RuntimeError('A required image metadata blob is absent or invalid')
        return metadata[name]
    def runnable_configs(digest):
        value=read_blob(digest)
        if 'manifests' in value:
            selected=[]
            for descriptor in value['manifests']:
                platform=descriptor.get('platform',{})
                if (platform.get('os')=='linux' and platform.get('architecture')=='amd64') or (not platform and 'index' in descriptor.get('mediaType','')):
                    selected.extend(runnable_configs(descriptor['digest']))
            if not selected:raise RuntimeError('An exact image has no complete linux/amd64 manifest')
            return selected
        config=read_blob(value['config']['digest'])
        if config.get('os')!='linux' or config.get('architecture')!='amd64':
            raise RuntimeError('Unexpected runtime architecture')
        for layer in value['layers']:
            ref=layer['digest'];name='blobs/sha256/'+ref[7:]
            if not ref.startswith('sha256:') or hashes.get(name)!=ref[7:]:
                raise RuntimeError('A required runtime layer is missing or differs')
        return [config]
    for ident in ids:
        configs=runnable_configs(ident)
        if not any(value['rootfs']['diff_ids']==expected_layers[ident] for value in configs):
            raise RuntimeError('The selected exported runtime layers differ from the tested image')
    manifest['platforms']=['linux/amd64']
    manifest['armHostsRequireAmd64ContainerEmulation']=True
    whole=hashlib.sha256()
    with archive.open('rb') as source:
        for part in iter(lambda:source.read(4*1024**2),b''):whole.update(part)
    manifest['archive']={'file':archive.name,'bytes':archive.stat().st_size,'sha256':whole.hexdigest(),'allImageConfigsAndOciBlobsVerified':True}
    (out/'manifest.private.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    (ROOT/'.phase0-artifacts/desktop-private-bundle.private.json').write_text(json.dumps({'folder':str(out),**manifest},indent=2),encoding='utf-8')
    print(json.dumps({'privateRuntimeBundleVerified':True,'imageCount':len(ids),'GiB':round(archive.stat().st_size/1024**3,2),'ownerDataIncluded':False,'publicRedistributionCleared':False,'evidence':str(out.relative_to(ROOT))}),flush=True)


if __name__=='__main__':main()
