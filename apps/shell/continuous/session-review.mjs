import { objectiveRows, objectiveReview, classroomReview } from "./learning-review.mjs";

const valid = v => typeof v === "string" && !!v.trim();
const present = (t, since, now) => Number.isFinite(t) && t > since && t <= now;
const stamp = value => typeof value === "string" && /(?:Z|[+-]\d\d:\d\d)$/.test(value) ? Date.parse(value) : NaN;

// Never order overlapping sessions by the last grade, or vote by number
// of questions. A single contrary grade blocks a claim of consistent success.
function summarize(groups, quiz) {
  groups.sort((a,b)=>a.first-b.first);
  if (groups.length < 2) return {status:"few"};
  if (groups.some((g,i)=>i && groups[i-1].last >= g.first)) return {status:"unclear"};
  const wins = groups.filter(g=>g.rows.some(r=>r.pass)).length;
  const misses = groups.filter(g=>g.rows.some(r=>!r.pass)).length;
  const helped = groups.filter(g=>g.rows.some(r=>r.pass && r.help==="assisted")).length;
  const clean = g=>g.rows.every(r=>r.pass && (quiz || r.help==="independent"));
  const last = groups.at(-1);
  const recent = last.rows.some(r=>!r.pass);
  const repeated = new Map();
  for (const g of groups) {
    for (const key of new Set(g.rows.filter(r=>!r.pass && r.error).map(r=>r.error)))
      repeated.set(key, (repeated.get(key) || 0)+1);
  }
  const recurring = [...repeated.keys()].filter(k=>repeated.get(k)>1);
  const target = last.rows.find(r=>!r.pass && recurring.includes(r.error)) ||
    last.rows.find(r=>!r.pass) || groups.flatMap(g=>g.rows).findLast(r=>!r.pass) || last.rows[0];
  const kind = misses ? (clean(last) ? "recovery" : wins ? "mixed" : "retry")
    : !quiz && groups.every(clean) ? "transfer" : helped > 1 ? "support" : "recall";
  return {status:"ready", count:groups.length, wins, misses, helped, recent, kind,
    itemMisses:quiz ? repeated.get(target.item) || 0 : undefined,
    itemRecovered:quiz && repeated.has(target.item) &&
      last.rows.some(r=>r.item===target.item && r.pass),
    repeated:recurring.includes(target.error), item:target.item};
}

export function sessionsForObjective(report, since, now) {
  if (!Number.isFinite(since) || since<=0 || objectiveReview(report)?.incomplete !== false)
    return {status:"incomplete"};
  const groups = new Map(), missing = new Set();
  for (const row of objectiveRows(report)) {
    const at = row.at*1000, assessed = row.assessed*1000;
    if (at<=since && assessed<=since) { missing.add(row.session); continue; }
    if (!valid(row.session) || !present(at,since,now) || !present(assessed,since,now))
      return {status:"incomplete"};
    const g = groups.get(row.session) || {first:at, last:at, rows:[]};
    g.first = Math.min(g.first, at, assessed);
    g.last = Math.max(g.last, at, assessed);
    g.rows.push({pass:row.result==="correct", help:row.help,
      error:["application","structural","deviation"].includes(row.error) ? row.error : null});
    groups.set(row.session,g);
  }
  for (const k of missing) groups.delete(k);
  const result = summarize([...groups.values()],false);
  if (result.kind==="transfer" && report.gate==="qualitative") result.kind="recall";
  return result;
}

// Called only on explicit request, within the learner's current quiz.
// Read only the terminal record of each completed retry. Never call a
// repairing import, submit a grade, or turn a skipped item into a failure.
export async function quizHistory(store, decode, stageId, sceneId, learnerKey, root, since, signal) {
  signal?.throwIfAborted();
  if (![stageId,sceneId,learnerKey,root].every(valid) || !Number.isFinite(since) || since<=0) return null;
  const sessions = (await store.listSessions(stageId,learnerKey)).filter(s=>
    s.kind==="quizAttempt" && s.stageId===stageId && s.learnerKey===learnerKey &&
    valid(s.id) && s.id.startsWith(root) && /^(?::retry:[1-9]\d*)*$/.test(s.id.slice(root.length)) &&
    s.status==="completed" && stamp(s.createdAt)>since);
  if (sessions.length>32 || new Set(sessions.map(s=>s.id)).size!==sessions.length) return null;
  const history=[];
  for (const s of sessions) {
    signal?.throwIfAborted();
    const records=await store.listRecords(s.id,{sceneId});
    signal?.throwIfAborted();
    const record=records.at(-1);
    if (!records.length || records.some((r,i)=>r.sceneId!==sceneId || r.sessionId!==s.id ||
        !Number.isSafeInteger(r.seq) || (i && records[i-1].seq>=r.seq))) return null;
    const payload=decode(record);
    if (payload?.phase!=="reviewed") return null;
    history.push({first:stamp(s.createdAt), last:stamp(record.createdAt), id:s.id,
      results:payload.results, answers:payload.answers});
  }
  return history;
}

export function sessionsForQuiz(quiz, history, latest, since, now) {
  const unknown={status:"incomplete"};
  if (!Array.isArray(history) || !valid(latest) || !(since>0) || !Number.isFinite(since)) return unknown;
  const groups=[];
  for (const h of history) {
    const score=classroomReview({...quiz,results:h.results,answers:h.answers});
    if (!present(h.first,since,now) || !present(h.last,since,now) || h.first>h.last ||
        !score || score.skipped.length || score.ungraded.length || h.results.length!==quiz.questions.length)
      return unknown;
    const grades=new Map(h.results.map(g=>[g.questionId,g]));
    const rows=[];
    for (let i=0;i<quiz.questions.length;i++) {
      const q=quiz.questions[i], grade=grades.get(q.id);
      if (grade.correct !== (grade.earned===(q.points??1))) return unknown;
      rows.push({item:i+1, pass:grade.correct, error:i+1});
    }
    groups.push({first:h.first,last:h.last,id:h.id,rows});
  }
  const result=summarize(groups,true);
  return result.status==="ready" && groups.at(-1).id!==latest ? unknown : result;
}

export async function digest(value) {
  const bytes=new TextEncoder().encode(JSON.stringify(value));
  return Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes)),
    n=>n.toString(16).padStart(2,"0")).join("");
}

export async function compareSessions({quiz,report,pathId,workspace,readCurrent,readHistory}, since, now, signal) {
  signal?.throwIfAborted();
  const current=await readCurrent();
  signal?.throwIfAborted();
  const changed={status:"changed"};
  if (!current) return changed;
  let result, lineage, facts;
  if (report) {
    const snapshot=r=>[r?.id,r?.gate,r?.name,objectiveRows(r)];
    if (!valid(pathId) || current.workspace!==workspace ||
        JSON.stringify(snapshot(report))!==JSON.stringify(snapshot(current.report))) return changed;
    result=sessionsForObjective(current.report,since,now);
    lineage=["objective",workspace,pathId,report.id];
    facts=objectiveRows(current.report)?.filter(r=>r.at*1000>since && r.assessed*1000>since);
  } else {
    const snapshot=r=>r.results?.map(g=>[g.questionId,g.correct,g.earned,g.status]).sort();
    if (current.phase!=="reviewed" || !valid(current.sessionId) ||
        JSON.stringify(snapshot(current))!==JSON.stringify(snapshot(quiz))) return changed;
    const history=await readHistory(since,signal);
    signal?.throwIfAborted();
    const latest=await readCurrent();
    if (latest?.phase!=="reviewed" || latest.sessionId!==current.sessionId ||
        JSON.stringify(snapshot(latest))!==JSON.stringify(snapshot(current))) return changed;
    result=sessionsForQuiz(quiz,history,current.sessionId,since,now);
    if (result.status==="ready" &&
        JSON.stringify(snapshot(history.find(h=>h.id===current.sessionId)))!==JSON.stringify(snapshot(quiz))) return changed;
    lineage=["quiz",quiz.stageId,quiz.sceneId];
    facts=history?.map(h=>[h.id,h.first,h.last,snapshot(h)]).sort();
  }
  if (result.status!=="ready") return result;
  return {...result, source:await digest(lineage), fingerprint:await digest([lineage,facts])};
}
