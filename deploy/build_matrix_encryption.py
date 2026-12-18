"""Add reviewed Matrix encryption dependencies only to the private Matrix worker."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

if __package__:
    from .build_provider_runtime import ROOT, docker, verified_receipt
else:
    from build_provider_runtime import ROOT, docker, verified_receipt

FILES = {
    "atomicwrites-1.4.1.tar.gz": "81b2c9071a49367a7f770170e5eec8cb66567cfbbc8c73d20ce5ca4a8d71cf11",
    "cachetools-5.5.2-py3-none-any.whl": "d26a22bcc62eb95c3beabd9f1ee5e820d3d2704fe2967cbe350e20c8ffcd3f0a",
    "peewee-3.18.3.tar.gz": "62c3d93315b1a909360c4b43c3a573b47557a1ec7a4583a71286df2a28d4b72e",
    "python_olm-3.2.16-cp311-cp311-manylinux_2_17_x86_64.manylinux2014_x86_64.whl":
        "d41ce8cf04bfe0986c802986d04d2808fbb0f8ddd7a5a53c1f2eef7a9db76ae1",
}
NOTICES = ROOT / "deploy/notices/matrix-encryption.txt"


def fingerprints():
    return {**FILES, "matrix-encryption.txt": hashlib.sha256(NOTICES.read_bytes()).hexdigest()}


def stage(cache, dest):
    for name, digest in fingerprints().items():
        src = NOTICES if name == NOTICES.name else cache / name
        data = src.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Unexpected Matrix dependency {name}")
        (dest / name).write_bytes(data)


def build(parent, cache):
    record = verified_receipt(parent)
    if "matrix" not in record["profiles"] or "matrixEncryption" in record:
        raise ValueError("Select the original Matrix worker profile")
    if sys.platform == "win32" and shutil.disk_usage("C:/").free < 16 * 2**30:
        raise RuntimeError("Insufficient Docker disk reserve")
    tag = "camus-private:matrix-base-" + parent.split(":")[1]
    if not docker("image", "ls", "-q", tag):
        docker("tag", parent, tag)
    if json.loads(docker("image", "inspect", tag))[0]["Id"] != parent:
        raise ValueError("Unexpected Matrix base")
    scratch = ROOT / ".phase0-artifacts"
    with tempfile.TemporaryDirectory(dir=scratch) as work:
        root = Path(work)
        stage(cache, root)
        # Keep compilers, caches and source archives out of the runnable layer.
        (root / "Dockerfile").write_text(f"""FROM {tag} AS build
USER deeptutor
RUN --mount=type=bind,target=/inputs HOME=/tmp NO_SQLITE=1 PIP_CONFIG_FILE=/dev/null python -B -m pip install --no-build-isolation --no-deps --no-index --disable-pip-version-check --no-cache-dir --no-compile --target /tmp/extra /inputs/*.whl /inputs/*.tar.gz
FROM {tag}
COPY --from=build /tmp/extra/ /opt/camus-workers/matrix/
COPY matrix-encryption.txt /opt/camus-workers/matrix/
""", encoding="utf-8")
        subprocess.run(["docker", "build", "--network=none", "--pull=false", "--iidfile",
                        str(root / "id"), str(root)], check=True)
        image = (root / "id").read_text().strip()
    # Both the SDK feature flag and the original channel must see the add-on.
    check = """from nio.crypto import ENCRYPTION_ENABLED
from deeptutor.partners.channels.matrix import MATRIX_E2EE_AVAILABLE
from pathlib import Path
from importlib.metadata import distribution
assert ENCRYPTION_ENABLED and MATRIX_E2EE_AVAILABLE
for name in ['atomicwrites','cachetools','peewee','python-olm']:
    assert Path(distribution(name).locate_file('')).resolve() == Path('/opt/camus-workers/matrix')
"""
    docker("run", "--rm", "--network=none", "--pull=never", "--read-only", "--cap-drop=ALL",
           "--tmpfs", "/tmp:rw,noexec,nosuid,size=32m,mode=1777",
           "--tmpfs", "/app/data:rw,noexec,nosuid,size=64m,mode=1777",
           "-e", "PYTHONPATH=/opt/camus-workers/matrix:/app", "-e", "HOME=/tmp",
           "--entrypoint", "python", image, "-B", "-c", check)
    result = dict(record, image=image, matrixEncryption={"parent": parent, "inputs": fingerprints()})
    (scratch / ("providers-" + image.split(":")[1] + ".json")).write_text(json.dumps(result, indent=2))
    verified_receipt(image)
    return image


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--providers", required=True)
    parser.add_argument("--cache", type=Path, required=True)
    args = parser.parse_args()
    print("Private Matrix encryption image", build(args.providers, args.cache))
