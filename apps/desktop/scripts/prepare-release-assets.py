"""Collect only tested desktop installers and licensed source/notice artifacts.

No engine image, volume, private QA, credentials or arbitrary workspace files.
This prepares a reviewable candidate and never publishes a release.
"""
from pathlib import Path
import argparse
import hashlib
import io
import json
import platform
import shutil
import struct
import subprocess
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[3]
TARGET=ROOT/'.phase0-artifacts/desktop-target/release'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--platform',choices=['windows-x64','macos-arm64','macos-x64'],required=True);options=parser.parse_args()
    name=options.platform
    if name=='windows-x64':
        assert sys.platform=='win32' and struct.calcsize('P')==8
        installers=list((TARGET/'bundle/nsis').glob('Camus Station_0.1.0_x64-setup.exe'))
        binary=TARGET/'camus-station.exe';data=binary.read_bytes();pe=struct.unpack_from('<I',data,60)[0]
        assert data[pe:pe+4]==b'PE\0\0' and struct.unpack_from('<H',data,pe+4)[0]==0x8664
        extension='exe'
    else:
        assert sys.platform=='darwin'
        cpu='arm64' if name=='macos-arm64' else 'x86_64';assert platform.machine()==cpu
        binary=TARGET/'bundle/macos/Camus Station.app/Contents/MacOS/camus-station';data=binary.read_bytes()[:16]
        assert struct.unpack_from('<I',data)[0]==0xfeedfacf
        assert struct.unpack_from('<I',data,4)[0]==(0x100000c if cpu=='arm64' else 0x1000007)
        suffix='aarch64' if cpu=='arm64' else 'x64'
        installers=list((TARGET/'bundle/dmg').glob(f'Camus Station_0.1.0_{suffix}.dmg'));extension='dmg'
    assert len(installers)==1 and installers[0].is_file()
    commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    assert len(commit)==40
    out=ROOT/'.phase0-artifacts/desktop-candidate-assets'/commit[:12]/name
    if out.exists():raise RuntimeError('Candidate asset directory already exists; preserve the earlier artifact set')
    out.mkdir(parents=True)
    files=[]
    def copy(source,destination):
        shutil.copyfile(source,out/destination);files.append({'file':destination,'bytes':(out/destination).stat().st_size,'sha256':sha(out/destination)})
    installer_name=f'Camus-Station-0.1.0-{name}-setup.{extension}' if extension=='exe' else f'Camus-Station-0.1.0-{name}.{extension}'
    copy(installers[0],installer_name)
    legal=ROOT/'apps/desktop/src-tauri/generated-licenses'
    inventory=json.loads((legal/'INDEX.json').read_text(encoding='utf-8'));reviewed=json.loads((ROOT/'docs/execution/desktop-client-candidate.json').read_text(encoding='utf-8'));assert {(p['name'],p['version']) for p in inventory['packages']}=={(p['name'],p['version']) for p in reviewed['packages']}
    copy(legal/'THIRD-PARTY-NOTICES.txt','Camus-Station-0.1.0-THIRD-PARTY-NOTICES.txt')
    copy(legal/'ORIGINAL-NOTICES.zip','Camus-Station-0.1.0-original-notices.zip')
    copy(legal/'MPL-CORRESPONDING-SOURCE.zip','Camus-Station-0.1.0-mpl-sources.zip')
    copy(ROOT/'.phase0-artifacts/desktop-release/desktop-third-party-sources.zip','Camus-Station-0.1.0-third-party-sources.zip')
    archive=out/'Camus-Station-0.1.0-desktop-source.zip'
    paths=['apps/desktop','apps/shell/public/brand','docs/execution/desktop-client-candidate.json','THIRD_PARTY_LICENSES.md','docs/DESKTOP-SETUP.md']
    listing=subprocess.check_output(['git','ls-tree','-r','-z','--full-tree',commit,'--',*paths],cwd=ROOT,timeout=60)
    entries=[]
    for record in listing.split(b'\0'):
        if not record:continue
        descriptor,path=record.split(b'\t',1);mode,kind,ident=descriptor.split()
        if kind!=b'blob' or mode not in (b'100644',b'100755'):
            raise RuntimeError('Review the source archive before packaging a non-file entry')
        entries.append((path.decode('utf-8'),int(mode,8),ident))
    entries.sort()
    # Read immutable blobs, avoiding Git archive's host-dependent autocrlf
    # conversion. Source checksums must be identical across all installers.
    raw=subprocess.check_output(['git','cat-file','--batch'],input=b''.join(ident+b'\n' for _,_,ident in entries),cwd=ROOT,timeout=60)
    stream=io.BytesIO(raw)
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_STORED) as output:
        for path,mode,ident in entries:
            header=stream.readline().split();assert header[:2]==[ident,b'blob']
            size=int(header[2]);data=stream.read(size);assert len(data)==size and stream.read(1)==b'\n'
            entry=zipfile.ZipInfo(path,date_time=(2026,1,1,0,0,0));entry.create_system=3
            entry.compress_type=zipfile.ZIP_STORED;entry.external_attr=mode<<16
            output.writestr(entry,data)
        output.comment=('Camus Station desktop source '+commit).encode('ascii')
    files.append({'file':archive.name,'bytes':archive.stat().st_size,'sha256':sha(archive)})
    checksum_file=f'Camus-Station-0.1.0-{name}-SHA256SUMS.txt'
    (out/checksum_file).write_text(''.join(f"{row['sha256']}  {row['file']}\n" for row in files),encoding='utf-8',newline='\n')
    provenance={'product':'Camus Station','version':'0.1.0','sourceCommit':commit,'platform':name,'scope':'desktop-client-candidate','automaticFreshEngineSetupIncluded':True,'runtimeSetupSource':'reviewed-offline-bundle','hostPythonRequired':False,'privateEngineImagesIncluded':False,'signedDistributionAccepted':False,'files':files}
    (out/f'Camus-Station-0.1.0-{name}-manifest.json').write_text(json.dumps(provenance,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'candidateAssetsPrepared':True,'platform':name,'sourceCommit':commit,'privateEngineImagesIncluded':False,'output':str(out.relative_to(ROOT))}))


if __name__=='__main__':main()
