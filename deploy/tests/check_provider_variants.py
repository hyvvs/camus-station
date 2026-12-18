"""Run native provider and client contracts without account access.

Both engines run with private test inputs and network access disabled.
Run the separate checkout-only media inventory with the original Git tools.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from check_native_rag_pipeline import IMAGE

ROOT = Path(__file__).resolve().parents[2]

CHAT = """
from pathlib import Path
import sys
import pytest
from deeptutor.services.setup.init import init_user_directories

init_user_directories()
groups = {
  "clients": ["services/llm", "services/embedding", "services/fetch", "services/cli_apps/test_provider.py",
              "cli/test_provider_cli.py", "cli/test_config_cli.py", "cli/test_kb_cli.py",
              "core/test_provider_stream_lifecycle.py", "core/test_agentic_client_provider_kwargs.py",
              "services/session/test_provider_response_state.py"],
  "knowledge": ["services/rag", "services/parsing", "knowledge/test_manager_embedding_flags.py"],
  "channels": ["services/partners", "services/partner_groups"],
}
cases = []
for name in groups[sys.argv[1]]:
    item = Path("tests") / name
    assert item.exists(), item
    items = sorted(item.glob("test_*.py")) if item.is_dir() else [item]
    for path in items:
        # Run optional dependencies via check_optional_providers.py. The
        # integration pipeline has a separate local HTTP fixture.
        if (path.name.startswith(("test_lightrag", "test_graphrag")) or
                path.name in {"test_llm_live.py", "test_matrix_delivery_retry.py",
                              "test_pipeline_integration.py"}):
            continue
        cases.append(str(path))
print("Exercising", len(cases), "native files for", sys.argv[1], flush=True)
opts = ["--basetemp=/parser-check/tests"] if sys.argv[1] == "knowledge" else []
expected = {
    "clients": ["tests/services/llm/test_codebuddy_provider.py::test_fetch_codebuddy_models_finds_a_shim_under_a_path_with_spaces"],
    "knowledge": ["tests/services/parsing/test_mineru_process_lifecycle.py::test_cleanup_accepts_zombie_group_reaped_during_snapshot"],
    "channels": [],
}
skips = []
class Coverage:
    def pytest_runtest_logreport(self, report):
        if report.skipped:
            skips.append(report.nodeid)

    def pytest_collectreport(self, report):
        if report.skipped:
            skips.append(report.nodeid)

status = pytest.main([*opts, "-q", "--tb=short", "-rs", "--disable-warnings",
                      "-p", "no:cacheprovider", *cases], plugins=[Coverage()])
if sorted(skips) != expected[sys.argv[1]]:
    raise SystemExit("Review changed platform coverage: " + repr(skips))
sys.exit(status)
"""


def chat():
    failed = []
    for group in ("clients", "knowledge", "channels"):
        # The original MinerU check creates a throwaway executable and checks
        # os.access(X_OK). Only trusted fixtures get this isolated scratch area.
        scratch = (["--tmpfs", "/parser-check:rw,exec,nosuid,nodev,size=160m,mode=1777"]
                   if group == "knowledge" else [])
        result = subprocess.run([
            "docker", "run", "--rm", "--label", "com.docker.compose.project=camus-provider-fixture",
            "--pull=never", "--read-only", "--network=none",
            "--cap-drop=ALL", "--security-opt=no-new-privileges:true",
            "--tmpfs", "/tmp:rw,noexec,nosuid,size=448m,mode=1777",
            "--tmpfs", "/native-tests/data:rw,noexec,nosuid,size=128m,mode=1777",
            *scratch, "-e", "HOME=/tmp", "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "PIP_NO_INDEX=1",
            "-e", "HF_HUB_OFFLINE=1", "-i", "--entrypoint", "python", IMAGE, "-B", "-", group,
        ], input=CHAT.encode(), timeout=320)
        if result.returncode:
            failed.append(group)
    if failed:
        raise SystemExit("Failed checks: " + ", ".join(failed))


CLASSROOM_IMAGE = "sha256:620943a061c5b14ab3cd7f932afb2e5169fe15bda7f12149a33366d04c627800"
CLASSROOM = r"""
const fs = require('node:fs');
const {createHash} = require('node:crypto');
const {spawnSync} = require('node:child_process');
const files = JSON.parse(fs.readFileSync(0, 'utf8'));
for (const [file, hash] of Object.entries(files)) {
  const text = fs.readFileSync(file, 'utf8').replace(/\r\n/g, '\n');
  if (createHash('sha256').update(text).digest('hex') !== hash)
    throw Error('Review changed Classroom input: ' + file);
}
const cases = Object.keys(files).filter(f => f.endsWith('.test.ts'));
console.log('Exercising', cases.length, 'Classroom files');
const result = spawnSync(process.execPath, [
  'node_modules/vitest/vitest.mjs', 'run', '--maxWorkers=3', '--reporter=json', ...cases,
], {encoding:'utf8', maxBuffer:64*1024*1024});
if (result.error) throw result.error;
let report;
try { report = JSON.parse(result.stdout); }
catch {
  console.error(result.stderr.slice(-900));
  throw Error('Missing Classroom test report');
}
console.log(report.numPassedTests, 'passed,', report.numFailedTests, 'failed,',
            report.numTotalTests - report.numPassedTests - report.numFailedTests, 'other');
for (const suite of report.testResults) {
  if (suite.status === 'failed') console.error('FAILED', suite.name, suite.message.slice(0,200));
  for (const test of suite.assertionResults) {
    if (test.status !== 'passed')
      console.error(test.status, suite.name, test.title, (test.failureMessages[0]||'').slice(0,230));
  }
}
if (result.status !== 0 || !report.success || report.numPassedTests !== report.numTotalTests ||
    cases.length !== report.testResults.length) process.exit(1);
"""


def classroom():
    root = ROOT / "upstream/openmaic"
    files = {"tests/setup-env.ts", "tests/pg-contract-database.ts", "vitest.config.ts"}
    for group in ("ai", "audio", "media", "model-settings", "settings", "server/model-config",
                  "rag", "web-search", "providers"):
        for path in (root / "tests" / group).glob("*.test.ts"):
            if not path.name.endswith((".smoke.test.ts", ".pg.test.ts")):
                files.add(path.relative_to(root).as_posix())
    # This one test invokes git grep or GNU grep over the whole source
    # checkout. The Alpine image has only BusyBox. Run it on the host.
    files.remove("tests/media/media-placeholder-lease-guard.test.ts")
    for group, names in {
        "api": ("media-provider-transport", "probe-models", "verify-model", "verify-pdf-provider"),
        "agent-runtime": ("generate-image", "generate-video", "generate-media-force-off",
                          "web-search", "scene-tts", "tts-abort-timeout"),
        "server": ("audio-provider-fetch", "provider-quota-retry", "model-fetch-timeout",
                   "provider-result-fetch", "model-routes", "web-search-config"),
    }.items():
        files.update(f"tests/{group}/{name}.test.ts" for name in names)
    mounts = []
    for name in ("README.md", "README-zh.md", "openmaic.example.yml"):
        mounts.extend(["--mount", f"type=bind,source={root / name},target=/app/{name},readonly"])
    hashes = {f: hashlib.sha256((root / f).read_text(encoding="utf-8").encode()).hexdigest()
              for f in sorted(files)}
    result = subprocess.run([
        "docker", "run", "--rm", "--label", "com.docker.compose.project=camus-provider-fixture",
        "--pull=never", "--read-only", "--network=none",
        "--cap-drop=ALL", "--security-opt=no-new-privileges:true", "--user", "1001:1001",
        # Only the test container can see this static DNS fixture. Use
        # the same public address as the native validator's own tests.
        "--add-host=api.openai.com:93.184.216.34", *mounts,
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=256m,mode=1777",
        "--tmpfs", "/app/node_modules/.vite:rw,noexec,nosuid,size=64m,mode=1777",
        "--tmpfs", "/app/node_modules/.vite-temp:rw,noexec,nosuid,size=32m,mode=1777",
        "-e", "HOME=/tmp", "-e", "CI=true", "-e", "TEST_LOAD_LOCAL_ENV=0",
        "-e", "NEXT_TELEMETRY_DISABLED=1", "-i", "--entrypoint", "node",
        CLASSROOM_IMAGE, "-e", CLASSROOM,
    ], input=json.dumps(hashes).encode(), timeout=470)
    if result.returncode:
        raise SystemExit("Classroom contracts failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=["chat", "classroom", "both"], default="both")
    args = parser.parse_args()
    if args.engine != "classroom":
        chat()
    if args.engine != "chat":
        classroom()
