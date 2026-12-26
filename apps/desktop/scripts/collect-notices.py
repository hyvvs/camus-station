"""Prepare exact desktop third-party notices and unmodified corresponding sources.

Uses Cargo's locked target graph and registry archive checksums. No package is
built, installed or enabled by this script. Generated files contain publisher
sources/notices only; never workspace data, credentials or absolute paths.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tarfile
import tomllib
import zipfile
import urllib.request

ROOT = Path(__file__).resolve().parents[3]
MANIFEST = ROOT / 'apps/desktop/src-tauri/Cargo.toml'
OUTPUT = MANIFEST.parent / 'generated-licenses'
TARGETS = ('x86_64-pc-windows-msvc', 'x86_64-apple-darwin', 'aarch64-apple-darwin')
# Exact expressions reviewed for this locked client, not the engine images.
REVIEWED = {
    '(MIT OR Apache-2.0) AND Unicode-3.0', '0BSD OR MIT OR Apache-2.0',
    'Apache-2.0', 'Apache-2.0 / MIT', 'Apache-2.0 AND MIT', 'Apache-2.0 OR MIT',
    'BSD-3-Clause', 'BSD-3-Clause AND MIT', 'BSD-3-Clause/MIT',
    'CC0-1.0 OR MIT-0 OR Apache-2.0', 'MIT', 'MIT OR Apache-2.0',
    'MIT OR Apache-2.0 OR Zlib', 'MIT OR Zlib OR Apache-2.0',
    'MIT/Apache-2.0', 'MPL-2.0', 'Unicode-3.0', 'Unlicense OR MIT',
    'Unlicense/MIT', 'Zlib', 'Zlib OR Apache-2.0 OR MIT',
}
NOTICE = re.compile(r'^(licen[cs]e|notice|copying|copyright|unlicense)(?:[._-]|$)', re.I)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def zipped(entries: dict[str, bytes]) -> bytes:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_STORED) as archive:
        for name, data in sorted(entries.items()):
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_STORED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data)
    return stream.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-output', type=Path, default=ROOT / '.phase0-artifacts/desktop-release/desktop-third-party-sources.zip')
    args = parser.parse_args()
    lock = tomllib.loads(MANIFEST.with_name('Cargo.lock').read_text(encoding='utf-8'))
    locked = {(p['name'], p['version']): p for p in lock['package']}
    active: dict[tuple[str, str], list[str]] = {}
    for target in TARGETS:
        result = subprocess.run(
            ['cargo', 'tree', '--locked', '--manifest-path', str(MANIFEST),
             '--target', target, '--edges', 'normal,build', '--prefix', 'none', '--format', '{p}'],
            cwd=ROOT, capture_output=True, text=True, encoding='utf-8', timeout=300, check=True,
        )
        for line in result.stdout.splitlines():
            match = re.match(r'^([\w-]+) v([^\s]+)', line)
            if not match:
                raise RuntimeError(f'Unrecognized dependency entry: {line}')
            key = match.groups()
            if key[0] == 'camus-station':
                continue
            if target not in active.setdefault(key, []):
                active[key].append(target)
    profile = json.loads((ROOT / 'docs/execution/desktop-client-candidate.json').read_text(encoding='utf-8'))
    reviewed = {(row['name'], row['version']): row for row in profile['packages']}
    if set(active) - set(reviewed):
        raise RuntimeError(f'Build-host dependencies require source-profile review: {sorted(set(active) - set(reviewed))}')
    cargo = Path(os.environ.get('CARGO_HOME', Path.home() / '.cargo'))
    sources: dict[str, bytes] = {}
    mpl: dict[str, bytes] = {}
    notices: dict[str, bytes] = {}
    rows = []
    supplemental_root = ROOT / 'apps/desktop/legal/supplements'
    supplemental = {(r['name'], r['version']): r for r in json.loads((supplemental_root / 'INDEX.json').read_text(encoding='utf-8'))}
    text = ['Camus Station desktop client - third-party notices',
            'These notices cover the native client, not separately installed learning engines.',
            'Original publisher notices are in ORIGINAL-NOTICES.zip.',
            'Unmodified MPL-2.0 corresponding sources are included in MPL-CORRESPONDING-SOURCE.zip.',
            'All exact third-party source archives are also provided with the release.', '']
    for (name, version), row in sorted(reviewed.items()):
        targets = row['targets']
        package = locked[(name, version)]
        if package['checksum'] != row['sha256']:
            raise RuntimeError('Reviewed source checksum differs from Cargo.lock')
        if package.get('source') != 'registry+https://github.com/rust-lang/crates.io-index':
            raise RuntimeError(f'Unreviewed source for {name} {version}')
        filename = f'{name}-{version}.crate'
        candidates = list((cargo / 'registry/cache').glob(f'*/{filename}'))
        if candidates:
            data = candidates[0].read_bytes()
        else:
            # Include the reviewed host/target union on every platform, even
            # when Cargo correctly omits a host-specific build helper there.
            url = f'https://static.crates.io/crates/{name}/{filename}'
            if row['source'] != url:
                raise RuntimeError('Unreviewed source archive location')
            with urllib.request.urlopen(url, timeout=60) as response:
                data = response.read(64 * 1024**2 + 1)
            if len(data) > 64 * 1024**2:
                raise RuntimeError('Source archive exceeds the bounded collector allowance')
        checksum = digest(data)
        if checksum != package['checksum']:
            raise RuntimeError(f'Original source checksum differs: {filename}')
        prefix = f'{name}-{version}/'
        with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
            manifest_file = archive.extractfile(prefix + 'Cargo.toml')
            if manifest_file is None:
                raise RuntimeError(f'Package manifest missing: {filename}')
            manifest = tomllib.loads(manifest_file.read().decode('utf-8'))['package']
            license_id = manifest.get('license', '')
            if license_id != row['license'] or license_id not in REVIEWED:
                raise RuntimeError(f'License requires review: {name} {version}: {license_id!r}')
            selected = []
            explicit = manifest.get('license-file')
            for member in archive.getmembers():
                if not member.isfile() or not member.name.startswith(prefix):
                    continue
                relative = PurePosixPath(member.name[len(prefix):])
                if '..' in relative.parts or relative.is_absolute():
                    raise RuntimeError('Unsafe source path')
                if str(relative) == explicit or any(NOTICE.match(part) for part in relative.parts):
                    content = archive.extractfile(member).read()
                    notices[member.name] = content
                    selected.append((str(relative), content))
            if not selected:
                recovery = supplemental.get((name, version))
                vcs_file = archive.extractfile(prefix + '.cargo_vcs_info.json')
                if recovery is None or vcs_file is None:
                    raise RuntimeError(f'Original license text missing: {filename}')
                vcs = json.load(vcs_file)
                if (recovery['archiveSha256'] != checksum
                        or recovery['publisherCommit'] != vcs['git']['sha1']
                        or recovery['repository'] != manifest.get('repository')):
                    raise RuntimeError(f'Supplemental notice provenance differs: {filename}')
                for notice in recovery['files']:
                    relative = PurePosixPath(notice['path'])
                    if '..' in relative.parts or relative.is_absolute():
                        raise RuntimeError('Unsafe supplemental notice path')
                    content = (supplemental_root / str(relative)).read_bytes()
                    if digest(content) != notice['sha256']:
                        raise RuntimeError(f'Supplemental notice checksum differs: {filename}')
                    destination = prefix + 'recovered-notices/' + relative.name
                    notices[destination] = content
                    selected.append(('recovered-notices/' + relative.name, content))
                provenance = json.dumps(recovery, indent=2).encode() + b'\n'
                notices[prefix + 'recovered-notices/PROVENANCE.json'] = provenance
                selected.append(('recovered-notices/PROVENANCE.json', provenance))
        sources[f'crates/{filename}'] = data
        if license_id == 'MPL-2.0':
            mpl[f'crates/{filename}'] = data
        rows.append({'name': name, 'version': version, 'license': license_id,
                     'sha256': checksum, 'source': f'https://static.crates.io/crates/{name}/{filename}',
                     'targets': targets, 'notices': [p for p, _ in sorted(selected)]})
        text += [f'--- {name} {version} ---', f'License: {license_id}', f'Original source SHA256: {checksum}']
        for path, content in sorted(selected):
            text += [f'[{path}]', content.decode('utf-8', errors='replace'), '']
    index = json.dumps({'schemaVersion': 1, 'scope': 'reviewed-source-notice-union', 'targets': list(TARGETS), 'packages': rows}, indent=2).encode() + b'\n'
    sources['INDEX.json'] = index
    mpl['INDEX.json'] = json.dumps({'unmodified': True, 'packages': [r for r in rows if r['license'] == 'MPL-2.0']}, indent=2).encode() + b'\n'
    # Installer code is covered separately from the native Rust executable.
    legal = ROOT / 'apps/desktop/legal/windows-installer'
    if not legal.is_dir():
        raise RuntimeError('Windows installer notices are missing')
    for path in sorted(legal.rglob('*')):
        if path.is_file():
            notices['windows-installer/' + path.relative_to(legal).as_posix()] = path.read_bytes()
    for path in sorted((ROOT / 'apps/desktop/legal/standard-terms').glob('*')):
        if path.is_file():
            notices['standard-terms/' + path.name] = path.read_bytes()
    expected = (ROOT / 'apps/desktop/src-tauri/generated-licenses').resolve()
    if OUTPUT.is_symlink() or OUTPUT.resolve() != expected:
        raise RuntimeError('Unsafe generated resource path')
    # Only this exact generated folder is replaceable; never touch app/user data.
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    OUTPUT.mkdir(parents=True)
    (OUTPUT / 'INDEX.json').write_bytes(index)
    (OUTPUT / 'THIRD-PARTY-NOTICES.txt').write_text('\n'.join(text), encoding='utf-8', newline='\n')
    (OUTPUT / 'ORIGINAL-NOTICES.zip').write_bytes(zipped(notices))
    (OUTPUT / 'MPL-CORRESPONDING-SOURCE.zip').write_bytes(zipped(mpl))
    args.source_output.parent.mkdir(parents=True, exist_ok=True)
    args.source_output.write_bytes(zipped(sources))
    print(json.dumps({'packages': len(rows), 'activeBuildHostPackages': len(active), 'mplSourceArchives': len(mpl) - 1,
                      'sourceArchiveSha256': digest(args.source_output.read_bytes()),
                      'noticesSha256': digest((OUTPUT / 'THIRD-PARTY-NOTICES.txt').read_bytes())}))


if __name__ == '__main__':
    main()
