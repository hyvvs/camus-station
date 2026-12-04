"""Prepare stock Classroom presentation over exact existing local build inputs."""
from pathlib import Path
import secrets
import shutil
import subprocess
from prepare_continuous_context import guard_local_desktop_storage

ROOT = Path(__file__).resolve().parents[1]

def main():
    guard_local_desktop_storage()
    subprocess.run(['node', str(ROOT / 'apps/shell/scripts/build-brand.mjs')], cwd=ROOT, check=True, capture_output=True)
    out = ROOT / '.phase0-artifacts' / ('classroom-identity-context-' + secrets.token_hex(5))
    subprocess.run(['node', str(ROOT / 'apps/shell/scripts/prepare-classroom-identity.cjs'), '--out', str(out)], cwd=ROOT, check=True, capture_output=True)
    shutil.copyfile(ROOT / 'deploy/Dockerfile.classroom-identity', out / 'Dockerfile')
    print(out)

if __name__ == '__main__':
    main()
