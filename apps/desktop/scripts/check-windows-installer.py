"""Exercise the exact Windows NSIS package in a private installation directory.

Refuses to touch an existing registered Camus desktop installation. No visible
window, shortcut creation, model request, login or engine mutation is permitted.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import secrets
import shutil
import subprocess
import sys
import time
import zipfile

ROOT = Path(__file__).resolve().parents[3]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(args, timeout=90):
    result = subprocess.run([str(x) for x in args], capture_output=True, timeout=timeout,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise RuntimeError(f'Isolated installer step failed (exit {result.returncode})')
    return result


def main():
    if os.name != 'nt':
        raise SystemExit('This test requires Windows and never substitutes another platform.')
    import winreg
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('installer', type=Path)
    args = parser.parse_args()
    source = args.installer.resolve()
    assert source.is_file() and source.suffix == '.exe'
    views = (winreg.KEY_WOW64_32KEY, winreg.KEY_WOW64_64KEY)
    product = r'Software\camus\Camus Station'
    uninstall = r'Software\Microsoft\Windows\CurrentVersion\Uninstall\Camus Station'
    def exists(key, view):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_READ | view):
                return True
        except FileNotFoundError:
            return False
    for view in views:
        if exists(product, view) or exists(uninstall, view):
            raise RuntimeError('A registered Camus installation already exists; refusing an owner-installation test.')
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Run') as key:
            winreg.QueryValueEx(key, 'Camus Station')
        raise RuntimeError('An existing Camus startup entry must be preserved; use a clean test account.')
    except FileNotFoundError:
        pass
    root = ROOT / '.phase0-artifacts' / ('camus-installer-smoke-' + secrets.token_hex(5))
    root.mkdir(parents=True)
    install = root / 'installed'
    binary = install / 'camus-station.exe'
    candidate = root / 'candidate-setup.exe'
    shutil.copyfile(source, candidate)
    checks = []
    sentinel = None
    def check(value, label):
        if not value:
            raise AssertionError(label)
        checks.append(label)
    def user_files():
        result = {}
        for location in ('LOCALAPPDATA', 'APPDATA'):
            base = Path(os.environ[location]) / 'app.camus.station'
            for path in base.rglob('*'):
                if path.is_file() and path != sentinel:
                    result[f'{location}/{path.relative_to(base).as_posix()}'] = sha(path)
        return result
    before = user_files()
    try:
        run([candidate, '/S', '/NS', '/D=' + str(install)])
        check(binary.is_file() and (install / 'uninstall.exe').is_file(), 'Exact package installs without interactive windows')
        expected = ROOT / '.phase0-artifacts/desktop-target/release/camus-station.exe'
        original = expected.read_bytes()
        marker = b'__TAURI_BUNDLE_TYPE_VAR_UNK'
        assert original.count(marker) == 1, 'Expected one pinned Tauri bundle marker'
        packaged = original.replace(marker, b'__TAURI_BUNDLE_TYPE_VAR_NSS')
        expected_hash = hashlib.sha256(packaged).hexdigest()
        check(sha(binary) == expected_hash, 'Installed executable matches the exact build plus the pinned NSIS marker')
        legal = install / 'licenses'
        index = json.loads((legal / 'INDEX.json').read_text(encoding='utf-8'))
        reviewed=json.loads((ROOT/'docs/execution/desktop-client-candidate.json').read_text(encoding='utf-8'))
        check({(p['name'],p['version']) for p in index['packages']} == {(p['name'],p['version']) for p in reviewed['packages']} and (legal / 'THIRD-PARTY-NOTICES.txt').stat().st_size > 10000,
              'Installed license inventory and full notices are available')
        with zipfile.ZipFile(legal / 'MPL-CORRESPONDING-SOURCE.zip') as archive:
            rows = json.loads(archive.read('INDEX.json'))['packages']
            check(len(rows) == 5 and all(hashlib.sha256(archive.read(f"crates/{r['name']}-{r['version']}.crate")).hexdigest() == r['sha256'] for r in rows),
                  'Installed corresponding sources match all five locked MPL packages')
        for name in ('THIRD-PARTY-NOTICES.txt', 'INDEX.json', 'ORIGINAL-NOTICES.zip', 'MPL-CORRESPONDING-SOURCE.zip'):
            check(sha(legal / name) == sha(ROOT / 'apps/desktop/src-tauri/generated-licenses' / name),
                  'Installed resource bytes match: ' + name)
        # Also check a marker outside the hosted runner's synthetic runtime.
        sentinel = Path(os.environ['LOCALAPPDATA']) / 'app.camus.station' / ('installer-test-' + secrets.token_hex(8) + '.txt')
        sentinel.parent.mkdir(parents=True, exist_ok=True)
        sentinel.write_bytes(b'CAMUS_INSTALLER_PRESERVE_USER_DATA')
        run([sys.executable, ROOT / 'apps/desktop/scripts/check-platform.py', binary])
        check(before == user_files(), 'Installed hidden platform probe preserves pre-existing app data')
        run([candidate, '/S', '/NS', '/UPDATE', '/D=' + str(install)])
        check(sha(binary) == expected_hash and sentinel.read_bytes() == b'CAMUS_INSTALLER_PRESERVE_USER_DATA' and before == user_files(),
              'Reinstallation/update preserves app data and executable identity')
        run([sys.executable, ROOT / 'apps/desktop/scripts/check-platform.py', binary])
        check(before == user_files(), 'Updated Windows WebView reopens with existing data preserved')
        # NSIS _?= keeps this synchronous and confined to the verified test dir.
        run([install / 'uninstall.exe', '/S', '_?=' + str(install)])
        deadline = time.monotonic() + 10
        while binary.exists() and time.monotonic() < deadline:
            time.sleep(.1)
        check(not binary.exists() and not (install / 'licenses').exists(), 'Uninstall removes the installed application resources')
        check(sentinel.read_bytes() == b'CAMUS_INSTALLER_PRESERVE_USER_DATA' and before == user_files(),
              'Uninstall preserves existing app data by default')
        check(not any(exists(uninstall, view) for view in views), 'Uninstall removes its own registration')
        report = {'ok': True, 'checks': checks, 'installerSha256': sha(candidate),
                  'realModelOrLoginCalls': False, 'ownerDesktopInput': False}
        (root / 'report.private.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
        print(json.dumps({'windowsInstallerLifecycleChecks': len(checks), 'passed': True, 'evidence': str(root.relative_to(ROOT))}))
    finally:
        # If an assertion fails after installation, remove only this test's
        # registered executable/resources. Never run DELETEAPPDATA.
        if binary.exists() and (install / 'uninstall.exe').is_file():
            if not install.resolve().is_relative_to((ROOT / '.phase0-artifacts').resolve()):
                raise RuntimeError('Unsafe test cleanup path')
            run([install / 'uninstall.exe', '/S', '_?=' + str(install)])
        if sentinel is not None and sentinel.exists() and sentinel.read_bytes() == b'CAMUS_INSTALLER_PRESERVE_USER_DATA':
            sentinel.unlink()
        # Restore only registry keys created by this test, after verifying the
        # exact install path. Never remove an existing owner's registration.
        for view in views:
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, product, 0, winreg.KEY_READ | view) as key:
                    location = winreg.QueryValueEx(key, '')[0]
                if Path(location).resolve() == install.resolve() and not binary.exists():
                    winreg.DeleteKeyEx(winreg.HKEY_CURRENT_USER, product, view)
            except FileNotFoundError:
                pass
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, r'Software\camus')
        except OSError:
            pass


if __name__ == '__main__':
    from installed_runtime_fixture import hosted_runtime
    with hosted_runtime():
        main()
