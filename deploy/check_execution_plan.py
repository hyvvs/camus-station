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

quality = json.loads((root / "docs/execution/quality-gates.json").read_text(encoding="utf-8"))
assert quality["plan"] == "docs/EXECUTION-PLAN.md"
next_tickets = re.findall(r"^## Current next ticket: ([A-Z0-9-]+)\b", plan, re.M)
assert next_tickets == [quality["nextTicket"]], "Roadmap and quality gates disagree on the active ticket"

assert quality["requirements"] == len(requirements) and quality["tasks"] == len(tasks)
critiques = quality["critiques"]
assert len(critiques) == len({row["id"] for row in critiques})
assert {row["id"] for row in critiques} == {f"UX{i:02}" for i in range(1, 16)}, "An owner critique was omitted"
assert set(quality["mandatoryChangeGates"]) == {"native_functionality", "state_and_permissions", "visual_coherence", "control_correctness", "branding", "accessibility", "recovery", "evidence_and_rollback"}
for row in critiques:
    assert row["tasks"] and set(row["tasks"]) <= set(tasks), f"Unmapped critique {row['id']}"
    assert row["requirements"] and set(row["requirements"]) <= set(requirements)
    assert row["acceptance"] and row["state"] in {"open", "active", "verified", "accepted"}
    if row["state"] in {"verified", "accepted"}:
        assert row["evidence"], f"Missing critique evidence {row['id']}"
print(f"PASS {len(critiques)} owner critiques and all8 per-increment quality gates retained")

# The owner extended existing parity requirements without changing the original inventory.
learning_spec = "execution/LEARNING-MATERIALS-AND-PERSONAL-TEACHING.md"
learning = (root / "docs" / learning_spec).read_text(encoding="utf-8")
program = (root / "docs/MERGE-PROGRAM.md").read_text(encoding="utf-8")
decision = (root / "docs/adr/0023-learning-materials-and-personal-teaching.md").read_text(encoding="utf-8")
for document in (plan, program, matrix, decision):
    assert learning_spec in document, "Missing Library and personal teacher specification link"
learning_rows = re.findall(r"^\| (L\d+) \| ([^|]+) \| (.+) \|$", learning, re.M)
assert len(learning_rows) == 12 and {row[0] for row in learning_rows} == {
    f"L{i}" for i in range(1, 13)
}, "Missing or duplicate learning acceptance check"
covered_tasks = set()
for check, assigned, condition in learning_rows:
    owners = set(assigned.split(", "))
    assert owners <= set(tasks) and condition.strip(), f"Invalid learning check {check}"
    covered_tasks.update(owners)
assert {"S3-01", "S3-03", "S5-04", "S6-01", "S6-02", "S6-03", "S6-04", "S6-05", "S6-06"} <= covered_tasks
print("PASS learning design linked and all 12 checks mapped (planning only, not runtime acceptance)")
