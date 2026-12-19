"""Select the existing local image for native provider switch checks."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]


def runtime(*, bridge=True):
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--packaged", action="store_true", help="Use the standard packaged API")
    source.add_argument("--providers", help="Use a verified private optional API image ID")
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT / "deploy"))
    from native_rollout import API_IMAGE

    env = ["-e", "PYTHONPATH=/bridge:/app"]
    if args.providers:
        from build_provider_runtime import verified_receipt
        receipt = verified_receipt(args.providers)
        if set(receipt["profiles"]) != {"matrix", "light", "graph"}:
            raise ValueError("Check all three worker groups together")
        return receipt["image"], ["-e", "PYTHONPATH=/opt/camus-workers:/bridge:/app",
                                  "-e", "CAMUS_TEST_PROVIDERS=1"]
    if args.packaged:
        receipt = ROOT / ".phase0-artifacts/desktop-runtime-candidate.private.json"
        candidate = json.loads(receipt.read_bytes())
        if candidate["scope"] != "private-local-personal-only":
            raise ValueError("Expected private packaged runtime")
        image = candidate["images"]["tutor"]["image"]
        if image != "sha256:4d597efe5f78f8dac4a9c07923efd62f2f885ad42a87385963248adb90d89b32":
            raise ValueError("Review updated packaged runtime before exercising it")
        return image, env
    if not bridge:
        return API_IMAGE, []
    return API_IMAGE, [*env, "--mount",
                       f"type=bind,source={ROOT / 'services/native-engine'},target=/bridge,readonly"]


def isolated_python(source, *, bridge=False):
    """Run a small contract against the selected API. Leave stdin for fixture data."""
    image, options = runtime(bridge=bridge)
    # The optional image activates its real worker adapters before importing the API.
    if "CAMUS_TEST_PROVIDERS=1" in options:
        source = "import camus_providers\n" + source
    return [
        "docker", "run", "--rm", "--label", "com.docker.compose.project=camus-provider-fixture",
        "--pull=never", "--network=none", "--read-only", "--cap-drop=ALL",
        "--security-opt=no-new-privileges:true",
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=64m,mode=1777",
        "--tmpfs", "/app/data:rw,noexec,nosuid,size=64m,mode=1777",
        *options, "-i", "--entrypoint", "python", image, "-B", "-c", source,
    ]
