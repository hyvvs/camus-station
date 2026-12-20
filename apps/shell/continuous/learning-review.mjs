// A projection of one open, native result. Never append to the history or
// emit identifiers, answers, topics, model comments or free-form text.
const id = value => typeof value === "string" && value.trim().length > 0;
const time = value => Number.isFinite(value) && value > 0;

// Ambiguous ids cannot contribute two votes or silently select a winner.
function unique(rows, key) {
  const index = new Map();
  for (const row of rows) {
    const k = row?.[key];
    if (id(k)) index.set(k, index.has(k) ? null : row);
  }
  return index;
}

export function objectiveReview(report) {
  if (!id(report?.id) || !Array.isArray(report.attempts) || !Array.isArray(report.evidence)) return null;
  // Some attempts are retained after a void. The native correction path
  // removes their linked evidence. Never count from the attempt log alone.
  const attempts = unique(report.attempts, "question_id");
  const events = unique(report.evidence, "evidence_id");
  const questions = unique(report.evidence, "question_id");
  const rows = [];
  for (const event of questions.values()) {
    if (!event || event.knowledge_point_id !== report.id || event.source !== "mastery_path" ||
        !["quiz","review"].includes(event.assessment_type) ||
        !["correct","partial","incorrect"].includes(event.result) ||
        !time(event.timestamp) || event.voided || (id(event.evidence_id) && !events.get(event.evidence_id))) continue;
    const attempt = attempts.get(event.question_id);
    if (!attempt || attempt.voided || !time(attempt.at) ||
        attempt.is_correct !== (event.result === "correct")) continue;
    // attempt_count is cumulative for the objective, not hints on this item.
    const assisted = attempt.independent === false || event.hints_used > 0 || event.visual_context?.hints_used > 0;
    const independent = attempt.independent === true && event.hints_used === 0 &&
      (event.visual_context?.hints_used ?? 0) === 0;
    rows.push({ at: attempt.at, result: event.result,
      help: assisted ? "assisted" : independent ? "independent" : "unknown" });
  }
  rows.sort((a,b) => a.at-b.at);
  const counts = { independent:0, assisted:0, unknown:0, partial:0, revisit:0 };
  for (const row of rows) {
    if (row.result === "correct") counts[row.help]++;
    else if (row.result === "partial") counts.partial++;
    else counts.revisit++;
  }
  // Describe a sequence, never a diagnosis. No tie-breaking on equal times.
  const last = rows.at(-1);
  const recovery = last?.result === "correct" && last.help === "independent" &&
    rows.at(-2)?.at < last.at && rows.some(r => r.result !== "correct");
  return { counts, recovery: Boolean(recovery), matched: rows.length,
    incomplete: rows.length !== report.evidence.length || rows.length < report.attempts.length ||
      report.evidence_count > report.evidence.length };
}

export function classroomReview({questions, results, answers, attemptId, stageId, sceneId, phase} = {}) {
  if (phase !== "reviewing" || ![attemptId, stageId, sceneId].every(id) ||
      !Array.isArray(questions) || !questions.length || !Array.isArray(results)) return null;
  const questionsById = unique(questions,"id");
  const grades = unique(results,"questionId");
  const groups = { revisit:[], partial:[], skipped:[], ungraded:[] };
  questions.forEach((question, i) => {
    const key = question?.id, grade = grades.get(key);
    const points = question?.points ?? 1;
    // An unavailable grader returns correct=null, status=incorrect and
    // provisional points. Neither the status nor the points are a verdict.
    if (!questionsById.get(key) || !grade || typeof grade.correct !== "boolean" ||
        grade.status !== (grade.correct ? "correct" : "incorrect") ||
        !Number.isFinite(points) || points<=0 || !Number.isFinite(grade.earned) ||
        grade.earned<0 || grade.earned>points) {
      groups.ungraded.push(i+1);
      return;
    }
    const value = answers && Object.hasOwn(answers,key) ? answers[key] : undefined;
    if (!(Array.isArray(value) ? value.some(id) : id(value))) groups.skipped.push(i+1);
    else if (grade.earned>0 && grade.earned<points) groups.partial.push(i+1);
    else if (!grade.correct) groups.revisit.push(i+1);
  });
  // This native schema does not attest unaided work. Do not assign mastery.
  return groups;
}
