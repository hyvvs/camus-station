"""Verify the actual macOS DMG, copied native app, notices and data preservation.

Mounts read-only without Finder and operates only inside a private test folder.
No /Applications installation, owner desktop input, credentials or model calls.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import plistlib
import secrets
import shutil
import subprocess
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[3]


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    if sys.platform!='darwin':raise SystemExit('This acceptance requires a real macOS runner')
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('dmg',type=Path);options=parser.parse_args()
    dmg=options.dmg.resolve();assert dmg.is_file() and dmg.suffix=='.dmg'
    for path in [Path('/Applications/Camus Station.app'),Path.home()/'Applications/Camus Station.app']:
        if path.exists():raise RuntimeError('A desktop installation already exists; use an isolated test account')
    out=ROOT/'.phase0-artifacts'/('camus-macos-installer-smoke-'+secrets.token_hex(5));out.mkdir(parents=True)
    mount=out/'mounted';mount.mkdir()
    checks=[]
    def run(args):return subprocess.run([str(x) for x in args],capture_output=True,timeout=120,check=True)
    def check(value,label):
        if not value:raise AssertionError(label)
        checks.append(label)
    attached=False
    def app_data():
        base=Path.home()/'Library/Application Support/app.camus.station'
        return {p.relative_to(base).as_posix():sha(p) for p in base.rglob('*') if p.is_file()}
    before=app_data()
    try:
        run(['hdiutil','verify',dmg]);checks.append('Actual DMG integrity verifies')
        run(['hdiutil','attach','-nobrowse','-readonly','-mountpoint',mount,dmg]);attached=True
        source=mount/'Camus Station.app';check(source.is_dir(),'DMG contains the named Camus application')
        installed=out/'installed/Camus Station.app';installed.parent.mkdir()
        shutil.copytree(source,installed,symlinks=True)
        source_files={p.relative_to(source).as_posix():sha(p) for p in source.rglob('*') if p.is_file() and not p.is_symlink()}
        installed_files={p.relative_to(installed).as_posix():sha(p) for p in installed.rglob('*') if p.is_file() and not p.is_symlink()}
        check(source_files==installed_files,'Copied application matches every packaged file')
        info=plistlib.loads((installed/'Contents/Info.plist').read_bytes())
        check(info['CFBundleIdentifier']=='app.camus.station' and info['CFBundleShortVersionString']=='0.1.0','Bundle identity and version match Camus Station')
        security=info.get('NSAppTransportSecurity',{})
        check(not security.get('NSAllowsArbitraryLoads') and not security.get('NSAllowsArbitraryLoadsInWebContent') and set(security.get('NSExceptionDomains',{}))=={'localhost'},'Transport exception is confined to localhost')
        binary=installed/'Contents/MacOS'/info['CFBundleExecutable'];check(binary.is_file() and os.access(binary,os.X_OK),'Installed native executable is present and executable')
        dependencies=run(['otool','-L',binary]).stdout.decode().splitlines()[1:]
        check(all(row.strip().startswith(('/System/Library/','/usr/lib/','@rpath/','@executable_path/','@loader_path/')) for row in dependencies),'Native binary has no developer-machine library dependency')
        legal=installed/'Contents/Resources/licenses'
        reviewed=json.loads((ROOT/'docs/execution/desktop-client-candidate.json').read_text(encoding='utf-8'))
        check({(p['name'],p['version']) for p in json.loads((legal/'INDEX.json').read_text(encoding='utf-8'))['packages']}=={(p['name'],p['version']) for p in reviewed['packages']},'Installed dependency inventory is complete')
        for name in ['INDEX.json','THIRD-PARTY-NOTICES.txt','ORIGINAL-NOTICES.zip','MPL-CORRESPONDING-SOURCE.zip']:
            check(sha(legal/name)==sha(ROOT/'apps/desktop/src-tauri/generated-licenses'/name),'Installed resource bytes match: '+name)
        with zipfile.ZipFile(legal/'MPL-CORRESPONDING-SOURCE.zip') as archive:
            rows=json.loads(archive.read('INDEX.json'))['packages']
            check(len(rows)==5 and all(hashlib.sha256(archive.read(f"crates/{r['name']}-{r['version']}.crate")).hexdigest()==r['sha256'] for r in rows),'All five installed MPL source archives match locked hashes')
        probe=run([sys.executable,ROOT/'apps/desktop/scripts/check-platform.py',binary])
        check(b'"passed": true' in probe.stdout,'Actual copied native app passes the platform probe')
        check(before==app_data(),'Running the isolated copied app preserves pre-existing app data')
        # Finder-style replacement/removal only inside this checked private dir.
        assert installed.resolve().is_relative_to(out.resolve()) and not installed.is_symlink()
        shutil.rmtree(installed);shutil.copytree(source,installed,symlinks=True)
        check(before==app_data() and sha(installed/'Contents/MacOS'/info['CFBundleExecutable'])==sha(source/'Contents/MacOS'/info['CFBundleExecutable']),'App replacement preserves executable identity and existing data')
        updated=run([sys.executable,ROOT/'apps/desktop/scripts/check-platform.py',binary])
        check(b'"passed": true' in updated.stdout and before==app_data(),'Replaced Mac WebView reopens with existing data preserved')
        shutil.rmtree(installed)
        check(before==app_data(),'Removing the application preserves existing app data')
        report={'ok':True,'checks':checks,'dmgSha256':sha(dmg),'realModelOrLoginCalls':False,'ownerDesktopInput':False,'signedDistributionAccepted':False}
        (out/'report.private.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        print(json.dumps({'macosDmgChecks':len(checks),'passed':True,'evidence':str(out.relative_to(ROOT))}))
    finally:
        if attached:run(['hdiutil','detach',mount])


if __name__=='__main__':
    from installed_runtime_fixture import hosted_runtime
    with hosted_runtime():
        main()
