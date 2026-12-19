"""Build a private, opt-in native API variant. No running stack is modified."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "deploy"))
from native_rollout import API_IMAGE
from source_hooks import chat_hooks

GROUPS = {"matrix": ("matrix",), "light": ("light",), "graph": ("graph", "arrow", "graph-runtime")}
TOKENIZER = "fb374d419588a4632f3f557e76b4b70aebbca790"
TOKENIZER_SHA = "446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d"
WORKERS = ROOT / "services" / "provider-workers"


def stage(cache, dest, profiles):
    """Only copy reviewed inputs. Never send the cache or checkout to Docker."""
    lock = json.loads((ROOT / "deploy/tests/optional-provider-wheels.json").read_bytes())
    for name in sorted(profiles):
        expected = {}
        target = dest / "inputs" / name
        target.mkdir(parents=True)
        for group in GROUPS[name]:
            for filename, (sha, _) in lock[group].items():
                if Path(filename).name != filename or not filename.endswith(".whl") or filename in expected:
                    raise ValueError("Invalid wheel lock")
                expected[filename] = (group, sha)
        if name == "light":
            expected[TOKENIZER] = ("encodings", TOKENIZER_SHA)
        for filename, (group, sha) in expected.items():
            src = (cache / group / filename).resolve(strict=True)
            if not src.is_relative_to(cache) or src.name != filename:
                raise ValueError("Unexpected wheel source")
            copy = target / filename
            shutil.copyfile(src, copy)
            with copy.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != sha:
                    raise ValueError(f"Unverified input {filename}")
        (target / "manifest.json").write_text(json.dumps({f: v[1] for f, v in expected.items()}))
    (dest / "src").mkdir()
    shutil.copyfile(WORKERS / "install.py", dest / "src/install.py")
    shutil.copyfile(WORKERS / "Dockerfile", dest / "Dockerfile")


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True).strip()


def build_sdk(cache, profiles):
    base = API_IMAGE
    if not profiles or not set(profiles) <= GROUPS.keys():
        raise ValueError("Unreviewed profile")
    if sys.platform == "win32" and shutil.disk_usage("C:/").free < (17 + int("graph" in profiles)) * 2**30:
        raise RuntimeError("Insufficient Docker disk reserve")
    previous = json.loads(docker("image", "inspect", base))[0]
    tag = "camus-private:provider-base-" + base.split(":")[1]
    if not docker("image", "ls", "-q", tag):
        docker("tag", base, tag)
    if json.loads(docker("image", "inspect", tag))[0]["Id"] != base:
        raise RuntimeError("Unexpected local base pin")
    scratch = ROOT / ".phase0-artifacts"
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch) as work:
        context = Path(work) / "context"
        context.mkdir()
        stage(cache.resolve(strict=True), context, profiles)
        result = Path(work) / "id"
        subprocess.run(["docker", "build", "--network=none", "--pull=false", "--build-arg",
                        "BASE=" + tag, "--iidfile", str(result), str(context)], check=True)
        image = result.read_text().strip()
    meta = json.loads(docker("image", "inspect", image))[0]
    layers = previous["RootFS"]["Layers"]
    if meta["RootFS"]["Layers"][:len(layers)] != layers or meta["Config"]["User"] != previous["Config"]["User"]:
        raise RuntimeError("Unexpected private image")
    return image


def inputs():
    paths = [WORKERS / name for name in ("camus_providers.py", "worker.py", "graph_bridge.py",
                                         "matrix_bridge.py", "install.py")]
    paths.extend((ROOT / "services/native-engine").glob("*.py"))
    return {path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(paths)}


def verify_sdk(image, profiles):
    if not re.fullmatch("sha256:[a-f0-9]{64}", image):
        raise ValueError("Use the full local SDK image digest")
    base, sdk = json.loads(docker("image", "inspect", API_IMAGE, image))
    layers = base["RootFS"]["Layers"]
    if (sdk["RootFS"]["Layers"][:len(layers)] != layers or
            sdk["Config"]["User"] != base["Config"]["User"]):
        raise ValueError("Unexpected SDK image")
    lock = json.loads((ROOT / "deploy/tests/optional-provider-wheels.json").read_bytes())
    expected = {p: {f: entry[0] for group in GROUPS[p] for f, entry in lock[group].items()} for p in profiles}
    if "light" in profiles:
        expected["light"][TOKENIZER] = TOKENIZER_SHA
    code = """import json, hashlib, pathlib
root = pathlib.Path('/opt/camus-workers')
print(json.dumps([{f.parent.name:json.loads(f.read_bytes()) for f in root.glob('*/camus-profile.json')},
                  hashlib.sha256((root/'install.py').read_bytes()).hexdigest()]))
"""
    actual = json.loads(docker("run", "--rm", "--label", "com.docker.compose.project=camus-provider-fixture",
                               "--network=none", "--pull=never", "--read-only",
                               "--cap-drop=ALL", "--entrypoint", "python", image, "-IB", "-c", code))
    if actual != [expected, hashlib.sha256((WORKERS / "install.py").read_bytes()).hexdigest()]:
        raise ValueError("Local worker set differs from requested SDKs or lock")


def assemble(sdk, profiles):
    """Reuse a trusted offline build for code-only updates without duplicating SDK layers."""
    verify_sdk(sdk, profiles)
    if sys.platform == "win32" and shutil.disk_usage("C:/").free < 16 * 2**30:
        raise RuntimeError("Insufficient Docker disk reserve")
    tag = "camus-private:provider-sdk-" + sdk.split(":")[1]
    if not docker("image", "ls", "-q", tag):
        docker("tag", sdk, tag)
    if json.loads(docker("image", "inspect", tag))[0]["Id"] != sdk:
        raise RuntimeError("Unexpected SDK tag")
    scratch = ROOT / ".phase0-artifacts"
    sources = inputs()
    with tempfile.TemporaryDirectory(dir=scratch) as work:
        context = Path(work) / "context"
        for name, digest in sources.items():
            source = ROOT / name
            target = context / ("workers" if source.parent == WORKERS else "bridge") / source.name
            target.parent.mkdir(parents=True, exist_ok=True)
            data = source.read_bytes()
            if hashlib.sha256(data).hexdigest() != digest:
                raise RuntimeError("Changed source")
            target.write_bytes(data)
        hooks = chat_hooks(context / "turns")
        (context / "Dockerfile").write_text(
            f"FROM {tag}\nCOPY workers/ /opt/camus-workers/\nCOPY bridge/ /bridge/\n"
            "COPY turns/ /app/deeptutor/services/\n"
            'LABEL app.camus.runtime.scope="local-personal-only"\n', encoding="utf-8")
        result = Path(work) / "id"
        subprocess.run(["docker", "build", "--network=none", "--pull=false",
                        "--iidfile", str(result), str(context)], check=True)
        image = result.read_text().strip()
    verify_sdk(image, profiles)
    receipt = {"sdk": sdk, "base": API_IMAGE, "image": image, "profiles": sorted(profiles),
               "inputs": sources, "chatHooks": hooks, "scope": "private-local-personal-only"}
    (scratch / ("providers-" + image.split(":")[1] + ".json")).write_text(json.dumps(receipt, indent=2))
    return image


def verified_receipt(image):
    """Read the immutable private API candidate for this checkout."""
    if not re.fullmatch("sha256:[a-f0-9]{64}", image):
        raise ValueError("Expected immutable API image ID")
    filename = ROOT / ".phase0-artifacts" / ("providers-" + image.split(":")[1] + ".json")
    receipt = json.loads(filename.read_bytes())
    if (receipt["base"] != API_IMAGE or receipt["scope"] != "private-local-personal-only"
            or receipt["image"] != image or receipt["inputs"] != inputs() or receipt.get("chatHooks") != chat_hooks()):
        raise ValueError("Rebuild the private providers for the current checkout")
    if not receipt["profiles"] or not set(receipt["profiles"]) <= GROUPS.keys():
        raise ValueError("Unexpected provider profile")
    extra = receipt.get("matrixEncryption")
    if extra is not None:
        if __package__:
            from .build_matrix_encryption import fingerprints
        else:
            from build_matrix_encryption import fingerprints
        parent = extra["parent"]
        if (not re.fullmatch("sha256:[a-f0-9]{64}", parent) or parent == image
                or extra["inputs"] != fingerprints() or "matrix" not in receipt["profiles"]):
            raise ValueError("Unexpected Matrix encryption inputs")
        original = json.loads((filename.parent / ("providers-" + parent.split(":")[1] + ".json")).read_bytes())
        if "matrixEncryption" in original or receipt != dict(original, image=image, matrixEncryption=extra) or original["image"] != parent:
            raise ValueError("Different Matrix base image")
    return receipt


def configure(service, image):
    """Apply a verified private image without replacing any other API arguments or mounts."""
    receipt = verified_receipt(image)
    command = service["command"]
    if command[:4] != ["python", "-m", "uvicorn", "camus_tutor:app"]:
        raise ValueError("Unexpected API entry point")
    command[3:4] = ["--app-dir", "/opt/camus-workers", "camus_providers:app"]
    service["image"] = image
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--cache", type=Path)
    source.add_argument("--reuse-sdk", help="Full image ID from a previous trusted local SDK build")
    parser.add_argument("--profile", action="append", choices=GROUPS, required=True)
    args = parser.parse_args()
    selected = set(args.profile)
    sdk = args.reuse_sdk or build_sdk(args.cache, selected)
    print("Private SDK", sdk)
    print("Private API", assemble(sdk, selected))
