"""Install the exact approved offline original converter and default OCR asset."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess

SOURCE = Path("/office-source")

def system_packages():
    raw = subprocess.check_output(["dpkg-query", "-W", "-f=${Package}\t${Version}\t${db:Status-Status}\n"], text=True)
    return {name:version for name,version,status in (line.split("\t") for line in raw.splitlines()) if status == "installed"}

def main():
    record = json.loads((SOURCE / "dependency-inputs.json").read_text(encoding="utf-8"))
    inputs = json.loads((SOURCE / "source-inputs.json").read_text(encoding="utf-8"))
    if record.get("ownerApproval", {}).get("response") != "Approve this exact local Office/OCR profile" or not inputs.get("localPersonalUseOnly"):
        raise RuntimeError("Exact local Office/OCR approval is required")
    for name,digest in inputs["files"].items():
        path = SOURCE / name
        if path.resolve().is_relative_to(SOURCE) is False or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise RuntimeError("Reviewed Office input changed: " + name)
    before = system_packages()
    additions = {row["package"]:row["version"] for row in record["packages"]}
    if len(additions) != 135 or set(before) & set(additions):
        raise RuntimeError("Exact all-new 135-package base changed")
    paths = []
    for row in record["packages"]:
        path = SOURCE / "packages" / row["file"]
        if path.parent != SOURCE / "packages" or hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
            raise RuntimeError("Reviewed system archive changed")
        identity = subprocess.check_output(["dpkg-deb", "-f", str(path), "Package", "Version", "Architecture"], text=True)
        wanted = "Package: " + row["package"] + "\nVersion: " + row["version"] + "\nArchitecture: " + row["architecture"] + "\n"
        if identity != wanted:
            raise RuntimeError("Reviewed package identity changed: " + row["package"])
        paths.append(str(path))
    # Block ordinary service hooks within this isolated image build and restore
    # the original policy afterward. No host files or services are accessible.
    policy = Path("/usr/sbin/policy-rc.d")
    old = policy.read_bytes() if policy.exists() else None
    old_mode = policy.stat().st_mode & 0o777 if old is not None else None
    try:
        policy.write_bytes(b"#!/bin/sh\nexit 101\n"); policy.chmod(0o755)
        # No resolver/network fetch: the complete reviewed closure is already
        # supplied. dpkg preserves package state and normal configuration hooks.
        environment = {**os.environ,"DEBIAN_FRONTEND":"noninteractive"}
        subprocess.run(["dpkg", "--unpack", *paths], check=True, env=environment)
        subprocess.run(["dpkg", "--configure", "--pending"], check=True, env=environment)
    finally:
        if old is None: policy.unlink()
        else: policy.write_bytes(old); policy.chmod(old_mode)
    if system_packages() != {**before, **additions}:
        raise RuntimeError("Unapproved system package drift")
    audit = subprocess.run(["dpkg", "--audit"], check=True, text=True, capture_output=True)
    if audit.stdout.strip() or audit.stderr.strip():
        raise RuntimeError("System package configuration is incomplete")
    target = Path(record["ocr"]["assetPath"])
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        raise RuntimeError("Never overwrite an existing OCR asset")
    shutil.copyfile(SOURCE / "eng.traineddata", target)
    target.chmod(0o644)
    assert hashlib.sha256(target.read_bytes()).hexdigest() == record["ocr"]["assets"]["eng.traineddata"]["sha256"]
    version = subprocess.check_output(["libreoffice", "--version"], text=True).strip()
    subprocess.run(["ldconfig"], check=True)
    subprocess.run(["fc-cache", "-s"], check=True)
    Path("/usr/share/camus/native-office-build.json").write_text(json.dumps({"localPersonalUseOnly":True,"exactSystemAdditions":additions,"existingSystemVersionsUnchanged":True,"packageAuditPassed":True,"libreOfficeVersion":version,"ocrAssetSha256":record["ocr"]["assets"]["eng.traineddata"]["sha256"],"sourceHashes":inputs["files"],"runtimeAcceptance":"required separately"}, indent=2) + "\n", encoding="utf-8")
    print("PASS exact approved Office/OCR installed offline; no existing system versions changed; dpkg audit; actual runtime verification follows")

if __name__ == "__main__":
    main()
