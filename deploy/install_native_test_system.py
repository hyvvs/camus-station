"""Provision the exact approved original system utilities without service hooks."""
from pathlib import Path
import hashlib
import json
import subprocess

source = Path("/system-test-source")
record = json.loads((source / "packages.json").read_text(encoding="utf-8"))
if record.get("ownerApproval", {}).get("response") != "Approve these local test utilities":
    raise RuntimeError("Recorded exact test-utility approval required")
if {p["package"]: p["version"] for p in record["packages"]} != {"procps":"2:4.0.4-9", "libproc2-0":"2:4.0.4-9"}:
    raise RuntimeError("Approved system package set changed")
for row in record["packages"]:
    filename = row["file"]
    if Path(filename).name != filename or hashlib.sha256((source / filename).read_bytes()).hexdigest() != row["sha256"]:
        raise RuntimeError("Reviewed Debian package changed")
for row in record["packages"]:
    subprocess.run(["dpkg-deb", "--extract", str(source / row["file"]), "/"], check=True)
# The complete original package files and copyrights are retained, but maintainer
# scripts/services are never run. No existing package version is upgraded.
version = subprocess.check_output(["/bin/ps", "--version"], text=True).strip()
if version != "ps from procps-ng 4.0.4":
    raise RuntimeError("Unexpected original ps utility")
print("PASS real original ps/libproc2 provisioned, exact hashes/version, no package maintenance hooks")
