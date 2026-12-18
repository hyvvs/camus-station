"""Validate the vendors' Compose variants without loading owner files or pulling images."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def check(folder, variant, files, expected, *, profile=None, overrides=None):
    command = ["docker", "compose", "--env-file", "empty.env"]
    if profile:
        command.extend(["--profile", profile])
    for name in files:
        command.extend(["-f", name])
    # Explicit interpolation inputs only. Never read a real checkout's .env.local.
    env = {k: v for k, v in os.environ.items() if k.upper() in {
        "PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "COMSPEC", "PROGRAMFILES",
        "USERPROFILE", "HOME", "TEMP", "TMP", "APPDATA", "LOCALAPPDATA",
    }}
    env.update(overrides or {})
    result = subprocess.run([*command, "config", "--format", "json"], cwd=folder, env=env,
                            check=True, capture_output=True, timeout=35)
    config = json.loads(result.stdout)
    services = config["services"]
    assert set(services) == set(expected), (variant, list(services))

    def ports(service):
        return {(row.get("host_ip"), int(row["published"]), row["target"])
                for row in services[service].get("ports", [])}

    if "deeptutor" in services:
        core = services["deeptutor"]
        assert not ports("redis") and "redis" in core["depends_on"]
        assert {p[1] for p in ports("deeptutor")} == {18001, 13782}
        if "sandbox-runner" in services:
            assert not ports("sandbox-runner")
            assert core["build"]["target"] == ("development" if variant == "dev" else "production")
            assert all(item["condition"] == "service_healthy" for item in core["depends_on"].values())
            assert {p[1] for p in ports("pocketbase")} == {18090}
        else:
            assert "build" not in core and core["image"].startswith("ghcr.io/")
    else:
        db = services["postgres"]
        assert db["healthcheck"]["test"] and any(v["type"] == "volume" for v in db["volumes"])
        if "openmaic" in services:
            app = services["openmaic"]
            assert app["depends_on"]["postgres"]["condition"] == "service_healthy"
            assert ports("openmaic") == {("127.0.0.1", 13000, 3000)} and not ports("postgres")
            assert "@postgres:" in app["environment"]["DATABASE_URL"]
            if profile:
                assert config["networks"]["render"]["internal"]
                assert not ports("render-service") and set(services["render-service"]["networks"]) == {"render"}
        else:
            assert ports("postgres") == {("127.0.0.1", 15432, 5432)}
    print("PASS", variant, sorted(services), flush=True)


RELEASE_INDEX = "sha256:368dac975e38956f46fe26e5e594a4420e43ca676293f0e9f347232742c18947"


def registry_index(directory, inventory=False):
    """Check release manifests only, never pull layers or use an owner registry login."""
    repo = "ghcr.io/hkuds/deeptutor"
    def fetch(reference, digest):
        raw = subprocess.check_output([
            "docker", "--config", str(directory), "buildx", "imagetools", "inspect",
            "--raw", repo + reference,
        ], timeout=60)
        if "sha256:" + hashlib.sha256(raw).hexdigest() != digest:
            raise RuntimeError("Review updated Chat registry metadata")
        return json.loads(raw)

    index = fetch(":1.7.4", RELEASE_INDEX)
    platforms = {m["platform"]["architecture"]: m["digest"] for m in index["manifests"]
                 if m["platform"]["os"] == "linux"}
    for arch in ("amd64", "arm64"):
        digest = platforms[arch]
        manifest = fetch("@" + digest, digest)
        size = sum(layer["size"] for layer in manifest["layers"])
        assert size > 0
        print("PASS registry release", arch, digest, size, "compressed bytes, manifests only")

    if inventory:
        attestations = {m["annotations"]["vnd.docker.reference.digest"]:m["digest"]
                        for m in index["manifests"]
                        if m.get("annotations", {}).get("vnd.docker.reference.type") == "attestation-manifest"}
        for arch in ("amd64", "arm64"):
            proof = fetch("@" + attestations[platforms[arch]], attestations[platforms[arch]])
            if not any(layer.get("annotations", {}).get("in-toto.io/predicate-type")
                       == "https://spdx.dev/Document" for layer in proof["layers"]):
                raise ValueError(f"No SPDX attestation for {arch}")
        raw = subprocess.check_output([
            "docker", "--config", str(directory), "buildx", "imagetools", "inspect",
            "--format", "{{json .SBOM}}", repo + "@" + RELEASE_INDEX,
        ], timeout=150)
        from report_provider_requirements import image_packages
        import sys
        sys.path.insert(0, str(ROOT / "deploy"))
        from build_provider_runtime import verified_receipt, GROUPS, verify_sdk
        receipt = verified_receipt(inventory)
        if set(receipt["profiles"]) != set(GROUPS):
            raise ValueError("Compare the complete private candidate")
        verify_sdk(inventory, set(GROUPS))
        _, _, base = image_packages(inventory)
        documents = json.loads(raw)
        for arch in ("amd64", "arm64"):
            summary = compare_packages(documents["linux/" + arch]["SPDX"]["packages"], base)
            print("SPDX", arch, json.dumps(summary, sort_keys=True))


def compare_packages(rows, base):
    """Report metadata differences. SPDX can include bundled Python components."""
    import re
    versions = set()
    for package in rows:
        if any(ref.get("referenceType") == "purl" and ref.get("referenceLocator", "").startswith("pkg:pypi/")
               for ref in package.get("externalRefs", [])):
            name = re.sub(r"[-_.]+", "-", package["name"]).lower()
            versions.add((name, package.get("versionInfo", "")))
    if not versions:
        raise ValueError("No Python inventory")
    known = {name for name, _ in versions}
    return {
        "records": len(rows),
        "pythonNameVersions": len(versions),
        "otherComponents": sum(name not in base for name, _ in versions),
        "otherVersions": sum(name in base and base[name][0] != v for name, v in versions),
        "unlistedWorkers": sorted({"graphrag", "lightrag-hku", "matrix-nio"} - known),
        "declaredWithGPL": sum("GPL" in str(p.get("licenseDeclared", "")) for p in rows),
        "declaredNoAssertion": sum(p.get("licenseDeclared") == "NOASSERTION" for p in rows),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", action="store_true", help="Also verify public OCI manifests without pulling layers")
    parser.add_argument("--compare-providers", metavar="IMAGE", help="Compare SPDX to the private API without running registry code")
    options = parser.parse_args()
    if options.compare_providers and not options.registry:
        parser.error("--compare-providers requires --registry")
    with tempfile.TemporaryDirectory(prefix="native-profiles-") as tmp:
        base = Path(tmp)
        for engine in ("deeptutor", "openmaic"):
            folder = base / engine
            folder.mkdir()
            for src in (ROOT / "upstream" / engine).glob("docker-compose*.yml"):
                shutil.copyfile(src, folder / src.name)
            (folder / "empty.env").touch()
        if options.registry:
            client = base / "registry"
            client.mkdir()
            registry_index(client, options.compare_providers)
        tutor = base / "deeptutor"
        room = base / "openmaic"
        shutil.copyfile(ROOT / "upstream/openmaic/docker-compose.defaults.env", room / "docker-compose.defaults.env")
        (room / ".env.local").touch()
        base_file = ["docker-compose.yml"]
        chat_ports = {"DEEPTUTOR_DOCKER_BACKEND_PORT": "18001", "DEEPTUTOR_DOCKER_FRONTEND_PORT": "13782",
                      "DEEPTUTOR_DOCKER_POCKETBASE_PORT": "18090"}
        chat = {"redis", "pocketbase", "deeptutor", "sandbox-runner"}
        check(tutor, "source", base_file, chat, overrides=chat_ports)
        check(tutor, "dev", [*base_file, "docker-compose.dev.yml"], chat, overrides=chat_ports)
        check(tutor, "registry", ["docker-compose.ghcr.yml"], {"deeptutor", "redis"}, overrides=chat_ports)
        classroom = {"openmaic", "postgres"}
        check(room, "classroom", base_file, classroom, overrides={"OPENMAIC_PORT": "13000"})
        check(room, "export", base_file, classroom | {"render-service"}, profile="video-export",
              overrides={"OPENMAIC_PORT": "13000"})
        check(room, "dev-db", ["docker-compose.db.yml"], {"postgres"}, overrides={"OPENMAIC_DB_PORT": "15432"})


if __name__ == "__main__":
    main()
