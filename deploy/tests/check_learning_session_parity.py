"""Compare both private review adapters using only synthetic attempts and grades."""
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "packages/contracts/python"), str(ROOT / "services/gateway")]
from teaching_path import assessment_groups, difficulty_progress, evidence_window


def fixture(modes):
    attempts, evidence = [], []
    for i, mode in enumerate(modes):
        # A mixed sitting includes one success and one partial answer.
        for item in ("ip" if mode == "m" else mode):
            j = len(attempts)
            common = dict(knowledge_point_id="demo", question_id=f"q{j}", timestamp=2+j)
            correct = item != "p"
            attempt = dict(**common, is_correct=correct, error_type="" if correct else "application",
                           visual_context=dict(hints_used=int(item == "h")))
            if item != "u":
                attempt["independent"] = True
            attempts.append(attempt)
            evidence.append(dict(**common, session_id=f"s{i}", result="correct" if correct else "partial",
                                 hints_used=0, source="mastery_path", assessment_type="quiz"))
    rows = dict(quiz_attempts=attempts, learning_evidence=evidence)
    window = evidence_window(rows, "demo", 1000, 100000, grouped=True)
    groups = list(assessment_groups(rows, window).values())
    expected = dict(independent=sum(g["independent"] for g in groups),
                    misses=sum(g["miss"] for g in groups), **difficulty_progress(groups))
    report = dict(id="demo", gate="quantitative", evidence_count=len(evidence),
                  attempts=[dict(a, at=a["timestamp"]) for a in attempts], evidence=evidence)
    return report, window, expected


# Model the native detail view, then the compact attempt view joined to
# the gateway window. Visual hint context is absent from the latter.
COMPARE = """
import {sessionsForObjective,extendedReport} from './apps/shell/continuous/session-review.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs';
const cases=JSON.parse(fs.readFileSync(0,'utf-8'));
for(const [data,window,expected] of cases){
  const summary={...data,attempts:data.attempts.map(({visual_context,...rest})=>rest)};
  const detailed=sessionsForObjective(data,1000,100000);
  for(const report of [data,extendedReport(summary,window)]){
    const view=sessionsForObjective(report,1000,100000);
    assert.equal(view.status,'ready');
    assert.equal(view.independent,expected.independent);
    assert.equal(view.misses,expected.misses);
    assert.deepEqual(view.progress,expected.progress);
    assert.deepEqual(view,detailed);
    const age=30*86400000;
    // Slide through each boundary, including the two-answer sessions.
    for(const entry of report.attempts) {
      const now=age+entry.at*1000;
      const active=sessionsForObjective(report,1000,now);
      assert.deepEqual(active,sessionsForObjective(data,1000,now));
      if(active.currentCount<2)assert.equal(active.kind,'refresh');
      if(!active.currentCount)assert.equal(active.assistance,undefined);
    }
  }
}
console.log(cases.length,'session sequences matched in detailed and expanded reviews');
"""


if __name__ == "__main__":
    # Independent, visual hint, unknown support, partial, mixed.
    cases = [fixture(modes) for modes in product("ihupm", repeat=4)]
    subprocess.run(["node", "--input-type=module", "-e", COMPARE], cwd=ROOT, check=True,
                   text=True, input=json.dumps(cases))
