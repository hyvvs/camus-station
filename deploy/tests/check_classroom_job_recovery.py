"""Verify durable Classroom jobs in a private, prebuilt test copy under .phase0-artifacts."""
import argparse
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
IMAGE = "sha256:721873c34ceb9f8d8fc265984940dc982404c105f19ad51be9fdc5970a6080ea"
SUITE = Path("tests/server/generation-runs.pg.test.ts")
MARKER = "describe.skipIf(!contractUrl)('generation runs on PostgreSQL',"


def docker(*args, env=None):
    return subprocess.run(
        ["docker", *args], env=env, text=True, capture_output=True, check=True, timeout=60,
    ).stdout.strip()


def isolated_environment(work, url):
    keep = {"PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "COMSPEC", "PROGRAMFILES",
            "PROGRAMFILES(X86)", "NUMBER_OF_PROCESSORS"}
    env = {k: v for k, v in os.environ.items() if k.upper() in keep}
    env.update(TEMP=str(work), TMP=str(work), HOME=str(work), USERPROFILE=str(work),
               LOCALAPPDATA=str(work / "local"), APPDATA=str(work / "appdata"),
               TEST_LOAD_LOCAL_ENV="0", CI="true", NEXT_TELEMETRY_DISABLED="1",
               COREPACK_ENABLE_NETWORK="0", PG_CONTRACT_URL=url)
    return env


def exercise(app, work, url, contracts, snapshots=None):
    node = shutil.which("node")
    if not node or not (app / "node_modules/vitest/vitest.mjs").is_file():
        raise RuntimeError("Prebuild the isolated Classroom workspace first")
    template = (ROOT / "upstream/openmaic" / SUITE).read_text(encoding="utf-8")
    if template.count(MARKER) != 1 or (app / SUITE).read_text(encoding="utf-8") != template:
        raise RuntimeError("Review updated native generation fixtures")
    fixture = template.split(MARKER)[0]
    test = Path(__file__).with_name("classroom_job_recovery.ts").read_text(encoding="utf-8")
    env = isolated_environment(work, url)
    if snapshots:
        env["CAMUS_LESSON_SNAPSHOTS"] = str(snapshots)
    with tempfile.TemporaryDirectory(dir=app / "tests", prefix="camus-recovery-") as suite:
        path = Path(suite) / "restart.pg.test.ts"
        path.write_text(fixture + test, encoding="utf-8")
        config = Path(suite) / "vitest.config.ts"
        config.write_text("import config from '../../vitest.config';\n"
                          "export default { ...config, envDir: false };\n", encoding="utf-8")
        runs = [(phase, [path.relative_to(app).as_posix()]) for phase in ("start", "resume", "reopen")]
        for name in ("lib/server/agent-runtime/web-search.ts", "lib/server/web-search-config.ts",
                     "lib/web-search/searxng.ts", "lib/server/model-config/runtime.ts",
                     "lib/persistence/workspace-model-config.ts"):
            if (ROOT / "upstream/openmaic" / name).read_bytes() != (app / name).read_bytes():
                raise RuntimeError(f"Refresh the isolated Classroom test copy of {name}")
        search = Path(suite) / "search.pg.test.ts"
        search.write_text(fixture + Path(__file__).with_name("classroom_search_switch.ts").read_text(
            encoding="utf-8"), encoding="utf-8")
        runs.append(("search", [search.relative_to(app).as_posix()]))
        if contracts:
            cases = [SUITE.as_posix(), "tests/server/generation-run-hooks.pg.test.ts",
                     "tests/persistence/workspace-model-config.pg.test.ts"]
            cases.extend("tests/agent-runtime/" + name + ".pg.test.ts" for name in (
                "park-attempt-budget", "event-notify", "session-events-live", "prior-run-record",
            ))
            runs.append(("contracts", cases))
        for phase, cases in runs:
            result = subprocess.run(
                [node, "node_modules/vitest/vitest.mjs", "run", "--config",
                 config.relative_to(app).as_posix(), "--maxWorkers=1", "--reporter=json",
                 *cases],
                env={**env, "CAMUS_RECOVERY_PHASE": phase}, cwd=app, text=True,
                encoding="utf-8", errors="replace", capture_output=True,
                timeout=360 if contracts else 100,
            )
            try:
                report = json.loads(result.stdout)
            except ValueError:
                report = {}
            passed = report.get("numPassedTests", 0)
            if (result.returncode or not report.get("success") or passed != report.get("numTotalTests")
                    or len(report.get("testResults", [])) != len(cases)
                    or (passed < 102 if phase == "contracts" else passed != 1)):
                failures = [Path(row["name"]).name for row in report.get("testResults", [])
                            if row.get("status") != "passed"]
                raise RuntimeError(f"{phase} returned {result.returncode}, {passed} passed, failures {failures}")
            print(f"PASS Classroom job {phase} ({passed} tests)", flush=True)


def storage_contracts(app, work, url):
    """Run the original SDK contracts in the same disposable database after recovery."""
    relative = Path("packages/@openmaic/storage")
    workspace = (app / relative).resolve(strict=True)
    if not workspace.is_relative_to(app) or any(workspace.glob(".env*")):
        raise ValueError("Use a private storage workspace without local settings")
    source = ROOT / "upstream/openmaic" / relative
    cases = sorted(file.relative_to(source).as_posix() for file in (source / "test").glob("*.pg.test.ts"))
    if len(cases) != 7:
        raise RuntimeError("Review updated storage contract inventory")
    for case in cases:
        target = (workspace / case).resolve(strict=True)
        if not target.is_relative_to(workspace) or target.read_bytes() != (source / case).read_bytes():
            raise ValueError(f"Refresh the isolated Classroom test copy of {case}")
    env = isolated_environment(work, url)
    env["STORAGE_PG_CONTRACT_REQUIRED"] = "1"
    result = subprocess.run([
        shutil.which("node"), str(app / "node_modules/vitest/vitest.mjs"), "run",
        "--maxWorkers=1", "--reporter=json", "--testTimeout=60000", *cases,
    ], env=env, cwd=workspace, capture_output=True, timeout=600)
    report = json.loads(result.stdout)
    count = report.get("numPassedTests", 0)
    if (result.returncode or not report.get("success") or count < 276
            or report.get("numTotalTests") != count or len(report.get("testResults", [])) != len(cases)):
        raise RuntimeError(f"PostgreSQL storage contracts failed ({count} passed)")
    print(f"PASS Classroom storage ({count} tests)", flush=True)


def main(app, contracts, *, storage=False, ram_only=False, lesson_snapshots=False):
    app = app.resolve(strict=True)
    if not app.is_relative_to((ROOT / ".phase0-artifacts").resolve(strict=True)):
        raise ValueError("Use a private Classroom test copy")
    if not (app / "tests").resolve(strict=True).is_relative_to(app):
        raise ValueError("The test directory must be in the private copy")
    # Ordinary runs retain the existing headroom for writable Docker layers.
    # A separate bounded mode permits only RAM writes and off-system-drive scratch.
    flags = []
    reserve = 17
    if ram_only:
        if os.name == "nt" and app.drive.upper() == "C:":
            raise ValueError("RAM-only mode needs the test workspace off C:")
        flags = ["--read-only", "--memory=1g", "--memory-swap=1g", "--log-driver=none",
                 "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=24m,mode=1777",
                 "--tmpfs", "/run/postgresql:rw,noexec,nosuid,nodev,size=8m,mode=1777"]
        reserve = 15
    if os.name == "nt" and shutil.disk_usage("C:/").free < reserve * 2**30:
        raise RuntimeError("Reserve C drive space before running Docker")
    password = secrets.token_hex(27)
    cid = docker(
        "run", "--rm", "-d", "--pull=never", "--name", "camus-recovery-" + secrets.token_hex(6),
        *flags, "--tmpfs", "/var/lib/postgresql/data:rw,nosuid,nodev,size=640m",
        "-p", "127.0.0.1::5432", "-e", "POSTGRES_PASSWORD", "-e", "POSTGRES_DB=camus_test",
        IMAGE, env={**os.environ, "POSTGRES_PASSWORD": password},
    )
    if not re.fullmatch("[a-f0-9]{64}", cid):
        raise RuntimeError("Expected the ID of the temporary database")
    try:
        port = docker("port", cid, "5432/tcp")
        if not re.fullmatch(r"127\.0\.0\.1:\d+", port):
            raise RuntimeError("Expected a loopback-only port")
        for _ in range(45):
            try:
                docker("exec", cid, "pg_isready", "-h", "127.0.0.1", "-U", "postgres", "-d", "camus_test")
                break
            except subprocess.CalledProcessError:
                time.sleep(.5)
        else:
            raise RuntimeError("Isolated database unavailable")
        with tempfile.TemporaryDirectory(dir=app.parent) as folder:
            url = f"postgres://postgres:{password}@{port}/camus_test"
            snapshots = None
            if lesson_snapshots:
                snapshots = ROOT / ".phase0-artifacts" / ("generated-lesson-" + secrets.token_hex(5))
                snapshots.mkdir()
            exercise(app, Path(folder), url, contracts, snapshots)
            if snapshots:
                assert all((snapshots / name).is_file() for name in ("partial.json", "complete.json"))
                print("Synthetic lesson snapshots", snapshots.name, flush=True)
            if storage:
                storage_contracts(app, Path(folder), url)
    finally:
        docker("stop", "-t", "10", cid)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path)
    parser.add_argument("--contracts", action="store_true", help="Also run seven original database suites")
    parser.add_argument("--storage", action="store_true", help="Include the seven native storage SDK suites")
    parser.add_argument("--ram-only", action="store_true", help="Cap PostgreSQL memory, no swap, logs or writable root")
    parser.add_argument("--lesson-snapshots", action="store_true", help="Export synthetic scenes for the separate private Library restart check")
    args = parser.parse_args()
    main(args.app, args.contracts, storage=args.storage, ram_only=args.ram_only, lesson_snapshots=args.lesson_snapshots)
