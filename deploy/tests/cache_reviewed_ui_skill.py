"""Cache exact already-approved starter bytes for isolated no-egress UI checks."""
import asyncio
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
for relative in ("services/gateway", "packages/contracts/python"):
    sys.path.insert(0, str(ROOT / relative))
from deeptutor_client import fetch_socratic

if __name__ == "__main__":
    source, notice = asyncio.run(fetch_socratic())  # Original pinned blob checks.
    cache = ROOT / ".phase0-artifacts/ui-reviewed-socratic"
    cache.mkdir(parents=True, exist_ok=True)
    (cache / "SKILL.md").write_bytes(source)
    (cache / "LICENSE.md").write_bytes(notice)
    print("PASS exact owner-reviewed source and notice cached; no model request")
