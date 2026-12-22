"""Create and verify a private, data-free offline runtime image bundle.

Never publishes images. Only images from verified fresh local profile receipts
are exported; no container writable layer, volume, account or credential file.
"""
from pathlib import Path
import argparse
import hashlib
import json
import re
import secrets
import shutil
import subprocess
import sys
import tarfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'deploy'))
from prepare_continuous_context import guard_local_desktop_storage


SCRATCH=ROOT/'.phase0-artifacts'
HOSTS={'windows':'shell.localhost','macos':'localhost'}


def require(ok):
    if not ok:
        raise ValueError('Unverified or incompatible desktop profiles. Run both fresh runtime checks again.')


def private(folder,prefix):
    path=folder.resolve(strict=True)
    require(path.parent==SCRATCH.resolve() and path.name.startswith(prefix))
    return path


def check_scope(record):
    require(record['scope']=='private-local-personal-only' and record['publicRedistributionCleared'] is False)


def verify_config(source,digest,images):
    data=source.read_bytes()
    require(hashlib.sha256(data).hexdigest()==digest)
    services=json.loads(data)['services']
    require(len(images)==10 and {name:s['image'] for name,s in services.items()}==images)
    require(all(re.fullmatch(r'sha256:[a-f0-9]{64}',v) for v in images.values()))
    return data


def check_packaged(test, record, skills):
    """Keep packaged rehearsals separate from the two original install profiles."""
    require(test.get('packagedSkills', False) is skills)
    if not skills:
        return
    require(test.get('privateSiteHashes') == {})
    if 'optionalProviders' in record:
        profile = record['optionalProviders']
        require(test.get('upgradeVerified') is True)
        require(profile['profiles'] == ['graph','light','matrix'] and bool(profile.get('matrixEncryption')))
    else:
        require(test.get('methodColdRestore') is True)


def checked_pair(windows=None,macos=None,*,skills=False):
    if bool(windows)!=bool(macos):
        raise ValueError('Choose both test folders or neither.')
    runtime=json.loads((SCRATCH/'desktop-runtime-candidate.private.json').read_bytes())
    check_scope(runtime)
    recipes={}
    for platform,folder in [('windows',windows),('macos',macos)]:
        if not folder:
            pinned=json.loads((SCRATCH/f'desktop-fresh-runtime-{platform}-check.private.json').read_bytes())
            folder=Path(pinned['folder'])
        test=json.loads((private(folder,'camus-runtime-smoke-')/'report.private.json').read_bytes())
        check_scope(test)
        require(test['runtimeProfilePlatform']==platform and test['runtimeHostname']==HOSTS[platform])
        require(all(test.get(field) is True for field in ('ok','freshComposeBootstrapVerified','cleanupVerified')))
        recipe=private(SCRATCH/test['recipe'],'desktop-runtime-recipe-')
        raw=(recipe/'manifest.private.json').read_bytes()
        require(hashlib.sha256(raw).hexdigest()==test['recipeSha256'])
        record=json.loads(raw)
        check_scope(record)
        require(record['platform']==platform and record['runtimeHostname']==HOSTS[platform])
        require(record['packagedProxySha256']==runtime['packagedProxySha256'])
        require(record['images']==test['images'] and record['composeSha256']==test['composeSha256'])
        require(record['hostSourceBindMounts']==0)
        check_packaged(test, record, skills)
        if 'optionalProviders' in record:
            from build_provider_runtime import verified_receipt
            require(windows and test['upgradeVerified'] is True)
            require(record['optionalProviders']==verified_receipt(record['images']['tutor-core-api']))
        source=recipe/'compose.runtime.json'
        verify_config(source,record['composeSha256'],record['images'])
        recipes[platform]=(source,record)
    for field in ('images','optionalProviders','standardApi','firstPartyInputs'):
        require(recipes['windows'][1].get(field)==recipes['macos'][1].get(field))
    return recipes


def read_bundle(folder):
    saved=json.loads((folder/'manifest.private.json').read_bytes())
    check_scope(saved)
    require(set(saved['recipes'])==set(HOSTS))
    for platform,record in saved['recipes'].items():
        require(record['runtimeHostname']==HOSTS[platform] and record['file']==f'runtime-{platform}.compose.json')
        verify_config(folder/record['file'],record['sha256'],saved['images'])
    return saved


def main():
    if not __debug__:
        raise RuntimeError('Image validation requires Python assertions')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--skills', action='store_true', help='Export only the two verified standalone Skills recipes')
    parser.add_argument('--verify-existing',type=Path)
    parser.add_argument('--windows-check',type=Path)
    parser.add_argument('--macos-check',type=Path)
    parser.add_argument('--check-only',action='store_true',help='Validate paired recipes and installed image IDs without exporting')
    options=parser.parse_args()
    if options.skills and (not options.windows_check or not options.macos_check or options.verify_existing):
        parser.error('--skills requires two explicit packaged checks')
    if options.verify_existing:
        if options.windows_check or options.macos_check or options.check_only:
            parser.error('--verify-existing checks the saved bundle alone')
        out=private(options.verify_existing,'desktop-private-bundle-')
        manifest=read_bundle(out)
        images=manifest['images']
    else:
        recipes=checked_pair(options.windows_check,options.macos_check,skills=options.skills)
        images=recipes['windows'][1]['images']
    ids=sorted(set(images.values()))
    details=json.loads(subprocess.check_output(['docker','image','inspect',*ids],cwd=ROOT,timeout=60))
    assert {v['Id'] for v in details}==set(ids)
    if options.check_only:
        print('Verified both tested recipes and all ten service images. No export or promotion.')
        return
    estimated=sum(v['Size'] for v in details)
    if not options.verify_existing:
        guard_local_desktop_storage()
        if shutil.disk_usage(ROOT).free<estimated+10*1024**3:
            raise RuntimeError('Project drive lacks a safe offline-bundle reserve')
        out=SCRATCH/('desktop-private-bundle-'+secrets.token_hex(5));out.mkdir()
        manifest={'version':'0.1.0','scope':'private-local-personal-only','publicRedistributionCleared':False,'images':images,'recipes':{}}
        for platform,(source,record) in recipes.items():
            data=verify_config(source,record['composeSha256'],images)
            name=f'runtime-{platform}.compose.json';(out/name).write_bytes(data)
            manifest['recipes'][platform]={'file':name,'sha256':record['composeSha256'],'runtimeHostname':record['runtimeHostname']}
        if 'optionalProviders' in recipes['windows'][1]:
            manifest['optionalProfiles']=recipes['windows'][1]['optionalProviders']['profiles']
        (out/'manifest.private.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
        print(json.dumps({'exportingPrivateImageCount':len(ids),'conservativeGiB':round(estimated/1024**3,1),'outputOnProjectDrive':True}),flush=True)
    archive=out/'camus-runtime-images.tar'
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
    result={'file':archive.name,'bytes':archive.stat().st_size,'sha256':whole.hexdigest(),'allImageConfigsAndOciBlobsVerified':True}
    if options.verify_existing:
        if 'archive' in manifest:
            require(manifest['archive']==result)
    else:
        manifest['archive']=result
        (out/'manifest.private.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
        pointer='desktop-private-bundle-providers' if 'optionalProfiles' in manifest else 'desktop-private-bundle'
        if options.skills:
            pointer='desktop-private-bundle-provider-skills' if 'optionalProfiles' in manifest else 'desktop-private-bundle-skills'
        pending=out/'pointer.tmp'
        pending.write_text(json.dumps({'folder':str(out),**manifest},indent=2),encoding='utf-8')
        pending.replace(SCRATCH/(pointer+'.private.json'))
    print(json.dumps({'privateRuntimeBundleVerified':True,'imageCount':len(ids),'GiB':round(archive.stat().st_size/1024**3,2),'ownerDataIncluded':False,'publicRedistributionCleared':False,'evidence':str(out.relative_to(ROOT))}),flush=True)


if __name__=='__main__':main()
