"""Run the synthetic L1–L4 material checks together against a private Tutor build.

Use the gateway test environment and installed shell test dependencies. This
runner never starts the installed app. Cold restore and live acceptance are
separate. See docs/execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
ARTIFACTS = ROOT / ".phase0-artifacts"


def check_candidate(image):
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", image):
        raise ValueError("Supply the local Tutor image ID from prepare_runtime.py")
    path = ARTIFACTS / f"desktop-runtime-{image[7:]}.private.json"
    receipt = json.loads(path.read_text(encoding="utf-8"))
    if (receipt["scope"] != "private-local-personal-only" or receipt["images"]["tutor"]["image"] != image
            or not receipt["ownerContainersAndMountsUnchanged"]):
        raise ValueError("Expected a private local candidate")
    for source in (ROOT / "services/native-engine").glob("*.py"):
        expected = receipt["firstPartyInputs"].get(source.relative_to(ROOT).as_posix())
        if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Rebuild the candidate before testing {source.name}")


def reserve():
    if os.name == "nt" and shutil.disk_usage("C:/").free < 10.25 * 1024**3:
        raise RuntimeError("Preserve space on the system drive before continuing")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tutor", required=True, help="Local immutable image ID")
    image = parser.parse_args().tutor
    if not __debug__ or os.environ.get("PYTHONOPTIMIZE"):
        raise RuntimeError("Acceptance checks require Python assertions")
    reserve()
    check_candidate(image)
    suites = [
        "test_context_resolution", "test_selected_context", "test_material_selection", "test_material_resolution",
        "test_tutor_material_catalog", "test_document_jobs", "test_knowledge_document", "test_chat_collection",
        "test_source_comparison", "test_section_lesson", "test_source_course", "test_source_turn",
        "test_study_evidence", "test_study_citations",
    ]
    with tempfile.TemporaryDirectory(dir=ARTIFACTS) as tmp:
        paths = ["packages/contracts/python", "services/gateway", "services/gateway/tests", "deploy", "deploy/tests"]
        env = dict(os.environ, TEMP=tmp, TMPDIR=tmp, TMP=tmp, PYTHONUTF8="1",
                   PYTHONPATH=os.pathsep.join(str(ROOT / p) for p in paths))
        subprocess.run([sys.executable, "-B", "-m", "unittest", *suites], cwd=ROOT, env=env, check=True)
        tests = sorted((ROOT / "apps/shell/tests").glob("*.test.mjs"))
        if not tests:
            raise RuntimeError("Missing shell checks")
        subprocess.run(["node", "--test", *tests], cwd=ROOT / "apps/shell", env=env, check=True)

    for name in ("check_teaching_privacy", "check_memory_edits", "check_native_collections", "check_native_units", "check_long_document"):
        reserve()
        print(f"Running {name} on {image}", flush=True)
        # Collection imports check for 2 GiB of free space before writing.
        # tmpfs allocates on demand. The cgroup still caps actual memory use.
        # The private image inherits the installed Compose project name.
        # Keep this disposable process out of the installation inventory.
        cmd = ["docker", "run", "--pull=never", "--rm",
               "--label", "com.docker.compose.project=camus-isolated-material-acceptance",
               "--network=none", "--read-only", "--memory=2g",
               "--cpus=2", "--tmpfs", "/tmp:rw,size=3g", "--tmpfs", "/app/data:rw,size=64m,mode=1777",
               "-e", "HOME=/tmp", "-e", "TMPDIR=/tmp", "-e", "PYTHONPATH=/app:/bridge:/gateway:/contracts"]
        for src, dst in [(f"deploy/tests/{name}.py", "/check.py"), ("services/gateway", "/gateway"),
                         ("packages/contracts/python", "/contracts"), ("apps/shell/lib", "/apps/shell/lib")]:
            cmd.extend(["--mount", f"type=bind,source={ROOT / src},target={dst},readonly"])
        cmd.extend(["--entrypoint", "python", image, "-u", "-B", "/check.py"])
        if name == "check_long_document":
            cmd.append("--chat")
        subprocess.run(cmd, cwd=ROOT, check=True)
    print("PASS local materials checks. Track connected restores and external checks separately.")


if __name__ == "__main__":
    main()
