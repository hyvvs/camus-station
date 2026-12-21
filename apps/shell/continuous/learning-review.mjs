import {quizVersion} from "./quiz-version.mjs";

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

export function objectiveRows(report) {
  if (!id(report?.id) || !Array.isArray(report.attempts) || !Array.isArray(report.evidence)) return null;
  // Some attempts are retained after a void. The native correction path
  // removes their linked evidence. Never count from the attempt log alone.
  const attempts = unique(report.attempts, "question_id");
  const events = unique(report.evidence, "evidence_id");
  // Foreign ledgers use their own question IDs. A book question with the
  // same local ID must not erase the native attempt or impersonate its grade.
  const questions = unique(report.evidence.filter(e=>e?.source==="mastery_path"), "question_id");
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
    const hints = [event.hints_used, event.visual_context?.hints_used ?? 0, attempt.visual_context?.hints_used ?? 0];
    if (attempt.result!=null && attempt.result!==event.result) continue;
    const assisted = attempt.independent === false || hints.some(n=>Number.isSafeInteger(n) && n>0);
    const independent = attempt.independent === true && hints.every(n=>n===0);
    const error=event.error_type!=null && event.error_type!=="" && event.error_type!==attempt.error_type
      ? null : attempt.error_type;
    // Keep this order for existing snoozes and dismissals. Derived review
    // patterns stay outside the identity of the learner's original results.
    rows.push({ event:event.evidence_id, question:event.question_id, at: attempt.at,
      session:event.session_id, assessed:event.timestamp, error, result:event.result,
      help: assisted ? "assisted" : independent ? "independent" : "unknown" });
  }
  return rows.sort((a,b) => a.at-b.at);
}

// Separate ledger for the explicit native review only. A linked check
// can have a result without proving independence or a separate session.
export function linkedChecks(report) {
  if (!id(report?.id) || !Array.isArray(report.evidence)) return [];
  const events=unique(report.evidence,"evidence_id");
  const groups=[];
  for (const source of ["book","immersive_reading"]) {
    const rows=[...events.values()].filter(r=>r?.source===source && r.knowledge_point_id===report.id &&
      r.assessment_type==="quiz" && id(r.question_id) && time(r.timestamp) && !r.voided &&
      ["correct","incorrect","partial"].includes(r.result));
    if (rows.length) groups.push({source,count:rows.length,correct:rows.filter(r=>r.result==="correct").length});
  }
  return groups;
}

export function objectiveReview(report) {
  const rows = objectiveRows(report);
  if (!rows) return null;
  const counts = { independent:0, assisted:0, unknown:0, partial:0, revisit:0 };
  for (const row of rows) {
    if (row.result === "correct") counts[row.help]++;
    else if (row.result === "partial") counts.partial++;
    else counts.revisit++;
  }
  // Describe a sequence, never a diagnosis. No tie-breaking on equal times.
  const last = rows.at(-1);
  const recovery = last?.result === "correct" && last.help === "independent" &&
    rows.some(r => r.result !== "correct") && rows.slice(0,-1).every(row =>
      Math.max(row.at,row.assessed) < Math.min(last.at,last.assessed));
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

// Offer a practice choice only. A grade never writes a diagnosis or overrides
// a learner's preference. Contradictions take priority over a majority vote.
export function outcomeChoice(report, quiz) {
  if (report) {
    const summary = objectiveReview(report);
    if (!summary?.matched || summary.incomplete) return null;
    const rows = objectiveRows(report);
    // Native quiz events often leave evidence_id empty, even when the
    // objective has a qualitative gate. Require a unique current question
    // matched to an attempt in this path. Never use a qualitative verdict.
    if (rows.length < 2 || new Set(rows.map(r=>r.at)).size !== rows.length) return null;
    const wins = summary.counts.independent;
    const misses = summary.counts.revisit + summary.counts.partial;
    if (misses && misses < rows.length) return {
      reason:summary.recovery ? "recovery" : "mixed", field:"approach", value:"question"
    };
    if (wins === rows.length) return report.gate === "qualitative"
      ? {reason:"recall", field:"approach", value:"question"}
      : {reason:"independent", field:"challenge", value:"transfer"};
    if (misses === rows.length) return {reason:"revisit", field:"pace", value:"step"};
    if (summary.counts.assisted >= 2 && !wins && !summary.counts.unknown)
      return {reason:"assisted", field:"support", value:"hint"};
    return null;
  }
  const scores = classroomReview(quiz);
  if (!scores || scores.skipped.length || scores.ungraded.length || quiz.questions.length < 2 ||
      quiz.results.length !== quiz.questions.length) return null;
  const grades = unique(quiz.results, "questionId");
  if (quiz.questions.some(q=>{
    const result = grades.get(q.id);
    return result.correct ? result.earned !== (q.points ?? 1) : result.earned === (q.points ?? 1);
  })) return null;
  const misses = scores.revisit.length + scores.partial.length;
  if (misses === quiz.questions.length) return {reason:"practice", field:"pace", value:"step"};
  if (misses) return {reason:"contrast", field:"approach", value:"question"};
  return {reason:"recall", field:"approach", value:"question"};
}

export const REVIEW_AFTER=30*86400000;

// A historical result can still be inspected and declined. It shouldn't
// preselect a new preference. Date the attempt, not a later grading edit.
export function needsRecheck(report, now, quizState, since=0) {
  if (!report) {
    const stamp=value=>typeof value==="string" && /(?:Z|[+-]\d\d:\d\d)$/.test(value) ? Date.parse(value) : NaN;
    const start=stamp(quizState?.submittedAt), end=stamp(quizState?.reviewedAt);
    return !(Number.isFinite(now) && start>since && start<=end && end<=now && now-start<REVIEW_AFTER);
  }
  const rows=objectiveRows(report);
  const due=report.review?.due_at;
  return !Number.isFinite(now) || !rows?.length || (Number.isFinite(due) && due>0 && due*1000<=now) ||
    rows.some(r=>Math.min(r.at,r.assessed)*1000<=since || Math.max(r.at,r.assessed)*1000>now ||
      now-Math.min(r.at,r.assessed)*1000>=REVIEW_AFTER);
}

// Session boundaries and grading times affect what we may say, but must
// never re-key an earlier decline of the same grades.
export function observation(report, quiz) {
  if (!outcomeChoice(report,quiz)) return null;
  if (!report) {
    const {partial,revisit}=classroomReview(quiz);
    return {basis:"quiz", total:quiz.questions.length, missed:partial.length+revisit.length};
  }
  const rows=objectiveRows(report);
  const groups=new Map();
  for (const row of rows) {
    const group=groups.get(row.session) || {first:Infinity,last:0,independent:true};
    group.first=Math.min(group.first,row.at,row.assessed);
    group.last=Math.max(group.last,row.at,row.assessed);
    group.independent &&= row.result==="correct" && row.help==="independent";
    groups.set(row.session,group);
  }
  const ordered=[...groups.values()].sort((a,b)=>a.first-b.first);
  const unclear=rows.some(r=>!id(r.session)) || ordered.some((g,i)=>i && ordered[i-1].last>=g.first);
  const {independent,assisted,unknown,revisit,partial}=objectiveReview(report).counts;
  return {basis:unclear ? "unverified" : groups.size===1 ? "single" : "sessions",
    total:rows.length, independent, assisted, unknown, missed:revisit+partial,
    ...(unclear ? {} : {sessions:groups.size,unaided:ordered.filter(g=>g.independent).length})};
}

// Only an opaque fingerprint leaves the browser. Do not copy prompts,
// answers, commentary, topic names or the local learner key into a request.
function revision(report, quiz) {
  if (!outcomeChoice(report, quiz)) return null;
  if (report) return JSON.stringify([report.id, objectiveRows(report).map(
    ({event, question, result, help, at})=>[event, question, result, help, at])]);
  const grades = unique(quiz.results, "questionId");
  return JSON.stringify([quiz.stageId, quiz.sceneId, quiz.questions.map(q=>{
    const grade = grades.get(q.id);
    return [q.id, q.points ?? 1, grade.correct, grade.earned];
  }).sort((a,b)=>a[0]<b[0]?-1:a[0]>b[0]?1:0)]);
}

export async function reviewFingerprint({report, quiz, pathId, workspace, readCurrent}) {
  const snapshot = revision(report, quiz);
  if (!snapshot || !readCurrent) return null;
  const current = await readCurrent();
  if (!current) return null;
  let lineage;
  if (report) {
    if (!id(pathId) || typeof workspace !== "string" ||
        current.report?.review?.due_at!==report.review?.due_at ||
        current.workspace !== workspace || revision(current.report) !== snapshot ||
        outcomeChoice(current.report)?.reason !== outcomeChoice(report).reason ||
        JSON.stringify(observation(current.report))!==JSON.stringify(observation(report))) return null;
    lineage = ["objective", pathId];
  } else {
    if (current.phase !== "reviewed" || !id(current.sessionId) ||
        revision(null, {...quiz, answers:current.answers, results:current.results}) !== snapshot) return null;
    const version=await quizVersion(quiz.questions);
    if (!version || version!==current.version) return null;
    lineage = ["quiz", current.sessionId,version];
  }
  const bytes = new TextEncoder().encode(JSON.stringify([lineage, snapshot]));
  return Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)),
    n=>n.toString(16).padStart(2,"0")).join("");
}
