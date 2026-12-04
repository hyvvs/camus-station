"""Prepare only the explicitly approved, hash-verified original Office/OCR files."""
import argparse
import hashlib
import json
from pathlib import Path
import secrets
import shutil

ROOT = Path(__file__).resolve().parents[1]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packages", type=Path)
    parser.add_argument("ocr", type=Path)
    parser.add_argument("--personal-only", action="store_true", required=True)
    args = parser.parse_args()
    record = json.loads((ROOT / "docs/execution/native-office-candidate.json").read_text(encoding="utf-8"))
    if record.get("ownerApproval", {}).get("response") != "Approve this exact local Office/OCR profile":
        raise RuntimeError("Exact local Office/OCR approval is required")
    if len(record["packages"]) != 135 or record["existingSystemPackageUpgrades"] != 0:
        raise RuntimeError("Reviewed Office closure changed")
    out = ROOT / ".phase0-artifacts" / ("native-office-context-" + secrets.token_hex(5))
    out.mkdir()
    inputs = {}
    def copy(source, relative, digest=None):
        body = source.read_bytes()
        actual = hashlib.sha256(body).hexdigest()
        if digest is not None and actual != digest:
            raise RuntimeError("Reviewed input changed: " + relative)
        target = out / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(body)
        inputs[relative] = actual
    for row in record["packages"]:
        if Path(row["file"]).name != row["file"] or "\\" in row["file"]:
            raise RuntimeError("Package name must be an ordinary basename")
        copy(args.packages / row["file"], "packages/" + row["file"], row["sha256"])
    copy(args.ocr, "eng.traineddata", record["ocr"]["assets"]["eng.traineddata"]["sha256"])
    copy(ROOT / record["notices"]["file"], "notices/NOTICES.txt", record["notices"]["sha256"])
    for row in record["notices"]["commonLicenseFiles"].values():
        copy(ROOT / "docs/licenses/native-office" / row["file"], "notices/" + row["file"], row["sha256"])
    copy(ROOT / "docs/licenses/native-office/tessdata-best-LICENSE", "notices/tessdata-best-LICENSE", record["ocr"]["assets"]["LICENSE"]["sha256"])
    for source, target in [("deploy/Dockerfile.deeptutor-office-personal", "Dockerfile"), ("deploy/install_native_office.py", "install_native_office.py"), ("docs/execution/native-office-candidate.json", "dependency-inputs.json")]:
        copy(ROOT / source, target)
    (out / "source-inputs.json").write_text(json.dumps({"files":inputs,"localPersonalUseOnly":True}, indent=2) + "\n", encoding="utf-8")
    print(out)

if __name__ == "__main__":
    main()
