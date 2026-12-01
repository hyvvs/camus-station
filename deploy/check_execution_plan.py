"""Check that execution tracking retains every canonical parity requirement."""
import json
from pathlib import Path
import re

root = Path(__file__).resolve().parents[1]
plan = (root / "docs/EXECUTION-PLAN.md").read_text(encoding="utf-8")
matrix = (root / "docs/PARITY-MATRIX.md").read_text(encoding="utf-8")
requirements = re.findall(r"^\| ([ABC]\d+) \|", matrix, re.M)
tasks = re.findall(r"^\| (S[1-8]-\d+) \|", plan, re.M)
index = json.loads((root / "docs/execution/requirements.json").read_text(encoding="utf-8"))["requirements"]
assert len(requirements) == len(set(requirements)), "Duplicate canonical requirement"
assert len(tasks) == len(set(tasks)), "Duplicate execution task"
pinned = {f"{prefix}{n}" for prefix, total in [("A", 37), ("B", 27), ("C", 54)] for n in range(1, total + 1)}
assert pinned <= set(requirements), "A mandatory pinned requirement was removed"
assert set(index) == set(requirements), "Execution index differs from canonical parity scope"
for requirement, row in index.items():
    assert row["primaryTask"] in tasks, f"Unknown primary task for {requirement}"
    assert row["finalVerification"] == "S8-03", f"Missing full verification for {requirement}"
assert all(f"| S6-0{i} |" in plan for i in [4, 5, 6]), "A required learning journey is missing"
print(f"PASS {len(requirements)} requirements mapped to {len(tasks)} tasks; all three journeys retained")
