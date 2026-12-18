"""Report gaps between offline SDK fixtures and the pinned personal Chat API.

Use the existing native test venv. Read distribution metadata only. Never
install wheels, resolve dependencies online or inspect the running app.
"""
import argparse
from email.parser import BytesParser
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tomllib
from zipfile import ZipFile

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name, parse_wheel_filename

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "deploy"))
from native_rollout import API_IMAGE

PROFILES = {"matrix": "matrix", "light": "rag-lightrag", "graph": "graphrag"}
SNAPSHOT = """
import importlib.metadata as md, json
from packaging.markers import default_environment
from packaging.tags import sys_tags
print(json.dumps([default_environment(), list(map(str, sys_tags())),
    [(d.name, d.version, d.requires or []) for d in md.distributions()]]))
"""


def requirements(packages, environment):
    """Include transitive extras and recheck consumers of changed dependencies."""
    todo = [(name, "") for name in packages]
    visited, blocked = set(), set()
    while todo:
        name, extra = todo.pop()
        if (name, extra) in visited:
            continue
        visited.add((name, extra))
        for raw in packages[name][1]:
            req = Requirement(raw)
            if req.marker and not req.marker.evaluate({**environment, "extra": extra}):
                continue
            target = canonicalize_name(req.name)
            found = packages.get(target)
            if not found or not req.specifier.contains(found[0], prereleases=True) or req.url:
                reason = "unverified direct URL" if req.url else (found[0] if found else "missing")
                blocked.add(f"{name} requires {target}{req.specifier} ({reason})")
            if found:
                todo.extend((target, item) for item in req.extras)
    return blocked


def compare(base, additions, environment, feature):
    """Distinguish adding missing SDKs from replacing existing packages."""
    existing = requirements(base, environment)
    extra = {"camus-feature": ("0", feature)}
    additive = requirements({**additions, **base, **extra}, environment) - existing
    replaced = requirements({**base, **additions, **extra}, environment) - existing
    changes = {name: (base[name][0], data[0]) for name, data in additions.items()
               if name in base and base[name][0] != data[0]}
    return additive, replaced, changes


def overlay(cache, lock, profile, tags, environment):
    packages = {}
    for group in ([profile, "arrow"] if profile == "graph" else [profile]):
        for filename, (digest, _) in lock[group].items():
            file = (cache / group / filename).resolve(strict=True)
            if file.name != filename or not file.is_relative_to(cache):
                raise ValueError("Invalid wheel path")
            if hashlib.sha256(file.read_bytes()).hexdigest() != digest:
                raise ValueError(f"Unverified wheel {filename}")
            name, version, _, wheel_tags = parse_wheel_filename(filename)
            with ZipFile(file) as wheel:
                meta, = [f for f in wheel.namelist() if f.endswith(".dist-info/METADATA")]
                info = BytesParser().parsebytes(wheel.read(meta), headersonly=True)
            if name in packages or name != canonicalize_name(info["Name"]) or str(version) != info["Version"]:
                raise ValueError(f"Ambiguous wheel {filename}")
            if not tags.intersection(map(str, wheel_tags)) or not SpecifierSet(
                info.get("Requires-Python", "")
            ).contains(environment["python_full_version"]):
                raise ValueError(f"Incompatible wheel {filename}")
            packages[name] = (str(version), info.get_all("Requires-Dist", []))
    return packages


def main(cache):
    raw = subprocess.check_output([
        "docker", "run", "--rm", "--pull=never", "--network=none", "--read-only",
        "--cap-drop=ALL", "--security-opt=no-new-privileges:true",
        "--entrypoint", "python", API_IMAGE, "-B", "-c", SNAPSHOT,
    ], timeout=45)
    environment, tags, rows = json.loads(raw)
    base = {canonicalize_name(k): (v, reqs) for k, v, reqs in rows}
    if len(base) != len(rows):
        raise ValueError("Ambiguous distributions in API image")
    lock = json.loads(Path(__file__).with_name("optional-provider-wheels.json").read_text())
    config = tomllib.loads((ROOT / "upstream/deeptutor/pyproject.toml").read_text(encoding="utf-8"))
    features = config["tool"]["deeptutor"]["optional-dependencies"]
    base["camus-core"] = ("0", config["project"]["dependencies"])
    existing = requirements(base, environment)
    print(f"Base {API_IMAGE[:15]} · {len(rows)} distributions · {len(existing)} existing gaps")
    versions = {}
    for profile, feature in PROFILES.items():
        additions = overlay(cache, lock, profile, set(tags), environment)
        for key, (version, _) in additions.items():
            versions.setdefault(key, set()).add(version)
        additive, replaced, changes = compare(base, additions, environment, features[feature])
        print(f"{profile} · {len(additions)} wheels · gaps keeping installed versions = {len(additive)}")
        for issue in sorted(additive):
            print("  " + issue)
        if changes:
            print(f"  Isolated test replacements {changes} · {len(replaced)} gaps")
            for issue in sorted(replaced):
                print("    " + issue)
    for name, choices in sorted(versions.items()):
        if len(choices) > 1:
            print(f"Conflicting fixtures for {name} · {', '.join(sorted(choices))}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    main(parser.parse_args().cache.resolve(strict=True))
