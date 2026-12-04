"""Prepare only the identity adapter/manifest and canonical brand; no owner data."""
import json
from pathlib import Path
import secrets
import shutil
from adapt_native_identity import prepare
from prepare_continuous_context import guard_local_desktop_storage

ROOT = Path(__file__).resolve().parents[1]

def main():
    guard_local_desktop_storage()
    manifest = json.loads((ROOT / "deploy/native-identity.json").read_text(encoding="utf-8"))
    brand = json.loads((ROOT / "apps/shell/lib/brand.json").read_text(encoding="utf-8"))
    prepare(ROOT / "upstream/deeptutor", manifest, brand)
    out = ROOT / ".phase0-artifacts" / ("native-identity-context-" + secrets.token_hex(5))
    out.mkdir()
    for name in ["adapt_native_identity.py", "native-identity.json", "adapt_native_test_copy.py", "native-test-copy.json"]:
        shutil.copyfile(ROOT / "deploy" / name, out / name)
    shutil.copyfile(ROOT / "apps/shell/lib/brand.json", out / "brand.json")
    shutil.copyfile(ROOT / "deploy/Dockerfile.native-identity", out / "Dockerfile")
    print(out)

if __name__ == "__main__":
    main()
