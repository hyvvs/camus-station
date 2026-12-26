import {quizVersion, attemptVersion} from "./quiz-version.mjs";
import { REVIEW_AFTER, objectiveRows, objectiveReview, classroomReview } from "./learning-review.mjs";

// Learners choose these. Neither a score nor a subject label supplies a goal or topic.
function practiceFocus({goal, interest}, t) {
  const aim = {
    remember:t("Recall one key detail, then check it against the text.","回忆一个要点，然后对照原文核实。"),
    explain:t("Explain the connection in your own words.","用自己的话解释其中的联系。"),
    use:t("Point out where you would use this idea.","指出何时能用到这个概念。"),
    exam:t("What mistake could cost a mark, and how would you catch it?","哪一步容易丢分？你会怎样检查？")
  }[goal];
  const topic = {
    everyday:t("everyday life","日常生活"), music:t("music","音乐"), sport:t("sport","运动"),
    nature:t("nature","自然"), tech:t("technology","技术"), art:t("art or design","艺术或设计"),
    history:t("history","历史")
  }[interest];
  const example = topic && t(`Use an example from the material about ${topic} if one fits.`,
    `如果材料中有合适的${topic}例子，可用它练习。`);
  return {aim, example};
}

// A one-off choice changes the exercise itself. Keep pace, support and
// emphasis effective even when an opening approach is also specified.
export function practiceHelp({override, practice, assistance}) {
  return override || practice?.support || assistance;
}

export function exercise(view, t) {
  const {kind, practice={}, repeated, recent, reviewArea}=view;
  const {challenge, pace, approach}=practice;
  const support=practiceHelp(view);
  const start={
    question:t("What would you predict before looking at the explanation?","阅读解释前你会如何预测？"),
    principle:t("Read the rule, then restate it without looking.","先读规则，再合上书用自己的话复述。"),
    example:t("Study a concrete example and pick out the key step.","阅读具体例子并找出关键步骤。")
  }[approach];
  const help={
    try:t("Try one step on your own before checking it.","先独立完成一步，再核对。"),
    worked:t("Follow a worked example and predict the next line.","对照完整例题，预测下一行。"),
    hint:t("Try one hint first. Which part of the question tells you where to start?","先看一条提示。题目的哪一部分指出了从何入手？")
  }[support];
  const paceCue={
    step:t("Check one step at a time.","逐步核对。"),
    concise:t("Sum it up in one sentence.","用一句话概括。")
  }[pace];
  const fallback = {
    recovery:t("Try it once from memory. What changed between your earlier attempt and the last one?",
      "试着回忆解法。上次和之前的尝试有何不同？"),
    mixed:t("Compare one answer that worked with one that didn’t. Which step made the difference?",
      "比较一次答对和一次未答对的过程，哪一步造成了差异？"),
    retry:t("Break the problem into steps. Write the first step, then check it against the original.",
      "将问题分步，先写第一步，再对照原题检查。"),
    support:t("Try the first step without a hint. If you get stuck, uncover one cue and retry.",
      "先独立完成第一步，遇到困难再看一条提示并重试。"),
    transfer:t("Change one assumption. Predict the result and explain why it changes or stays the same.",
      "改变一个条件，预测结果并解释原因。"),
    recall:t("Explain the key idea from memory, then check your answer against the original.",
      "凭记忆解释核心概念，然后对照原题检查。")
  }[kind];
  // Keep the requested emphasis on a refresh, at the same difficulty.
  const emphasis={
    foundation:t("Explain the first step that uses the rule.","解释首次用到规则的步骤。"),
    transfer:t("Apply it to a new case at the same level.","用难度相同的新例子检验。")
  }[challenge];
  let task;
  if (kind==="refresh")
    task=emphasis || t("Try a fresh example before relying on older results.","先用新例子检验当前掌握情况。");
  else if (emphasis) task=emphasis;
  else if (recent && repeated && reviewArea)
    task={
      application:t("Try one new example. Which rule fits the first step?","换一个例子。第一步适用哪条规则？"),
      structural:t("Link two ideas in this step. How does one depend on the other?","联系这一步中的两个概念。一个如何依赖另一个？"),
      deviation:t("Restate the question. What would count as a counterexample?","用自己的话复述问题。什么情况能作为反例？"),
      metacognitive:t("Write the first step you can justify. What would you check next?","写下你能解释的第一步。接下来要核实什么？")
    }[reviewArea];
  else if (recent && (repeated || pace==="step" || support==="hint"))
    task=t("Retry the first uncertain step.","重试首个不确定的步骤。");
  else if (kind==="support" && help)
    task=t("Identify where you needed help last time.","找出上次需要帮助的步骤。");
  else if (start || (help && (!view.assistance || recent)))
    task=recent ? t("Find and correct one mistake.","找出并纠正一个错误。") :
      t("Explain why the answer works.","说明答案为何成立。");
  // Keep the hint or example available before a step that depends on it.
  const {aim,example}=practiceFocus(practice,t);
  const generic=!recent && !emphasis && !["refresh","support","transfer"].includes(kind);
  const prompt = aim && generic ? null : task || fallback;
  const before = support==="worked" || support==="try";
  return [start, before && help, prompt, !before && help, aim, example, paceCue]
    .filter(Boolean).join(" ");
}

const valid = v => typeof v === "string" && !!v.trim();
const present = (t, since, now) => Number.isFinite(t) && t > since && t <= now;
const stamp = value => typeof value === "string" && /(?:Z|[+-]\d\d:\d\d)$/.test(value) ? Date.parse(value) : NaN;

const DAY=86400000;

// Recompute from the authorized sessions, never from time spent or a previous
// suggestion. One verified session can move assistance only one level.
// A quiz without help data can indicate difficulty but cannot justify fading.
function practiceWindow(groups, quiz, now) {
  const current=groups.filter(g=>now-g.first<REVIEW_AFTER);
  let level=0, known=false, streak=0;
  for (const g of current) {
    const miss=g.rows.some(r=>!r.pass);
    const independent=!quiz && g.rows.every(r=>r.pass && r.help==="independent");
    const assisted=!quiz && g.rows.some(r=>r.help==="assisted");
    streak=independent ? streak+1 : 0;
    if (miss) {
      level=Math.min(2,level+1);
      known=true;
    } else if (independent) {
      level=Math.max(0,level-1);
      known=true;
    } else if (assisted) {
      // Repeated assisted success alone doesn't warrant a full solution.
      level=Math.max(1,level);
      known=true;
    }
  }
  return {current, assistance:known ? ["try","hint","worked"][level] : undefined, streak};
}

// Never order overlapping sessions by the last grade, or vote by number
// of questions. A single contrary grade blocks a claim of consistent success.
function summarize(groups, quiz, now, activeItem) {
  groups.sort((a,b)=>a.first-b.first);
  if (groups.length < 2) return {status:"few"};
  if (groups.some((g,i)=>i && groups[i-1].last >= g.first)) return {status:"unclear"};
  const wins = groups.filter(g=>g.rows.some(r=>r.pass)).length;
  const misses = groups.filter(g=>g.rows.some(r=>!r.pass)).length;
  const helped = groups.filter(g=>g.rows.some(r=>r.pass && r.help==="assisted")).length;
  const clean = g=>g.rows.every(r=>r.pass && (quiz || r.help==="independent"));
  const last = groups.at(-1);
  const recent = last.rows.some(r=>!r.pass);
  const {current,assistance,streak}=practiceWindow(groups,quiz,now);
  function errorCounts(period) {
    const counts=new Map();
    for (const g of period) {
      for (const key of new Set(g.rows.filter(r=>!r.pass && r.error).map(r=>r.error)))
        counts.set(key,(counts.get(key)||0)+1);
    }
    return counts;
  }
  const repeated=errorCounts(groups);
  const focusCounts=current.length===groups.length ? repeated : errorCounts(current);
  const recurring = [...repeated.keys()].filter(k=>repeated.get(k)>1);
  const independent = quiz ? undefined : groups.filter(clean).length;
  let independentRun = 0;
  if (!quiz && misses) {
    for (let i=groups.length-1;i>=0 && clean(groups[i]);i--) independentRun++;
  }
  // A time boundary must not retarget an answer the learner has already started.
  const target = (activeItem && last.rows.find(r=>r.item===activeItem)) ||
    last.rows.find(r=>!r.pass && focusCounts.get(r.error)>1) ||
    last.rows.find(r=>!r.pass) || current.flatMap(g=>g.rows).findLast(r=>!r.pass) || last.rows[0];
  const hasMiss=current.some(g=>g.rows.some(r=>!r.pass));
  const hasWin=current.some(g=>g.rows.some(r=>r.pass));
  const kind = current.length<2 ? "refresh" :
    hasMiss ? (clean(last) ? "recovery" : hasWin ? "mixed" : "retry") :
    streak>=2 ? "transfer" : assistance==="hint" ? "support" : "recall";
  // Elapsed days describe the observed spacing only. Do not adjust the
  // native scheduler, infer inactivity elsewhere, or turn a retry into transfer.
  const gapDays=Math.floor((last.first-groups.at(-2).last)/DAY);
  const ageDays=Math.floor((now-last.first)/DAY);
  const prior=groups.slice(0,-1).some(clean);
  const followup=recent ? (prior ? "setback" : "miss") :
    quiz ? "correct" : clean(last) ? "independent" : "uncertain";
  return {status:"ready", count:groups.length, wins, misses, helped, recent, independent,
    progress:!quiz && misses ? {independentRun,setback:followup==="setback",
      recurring:Object.fromEntries(recurring.map(k=>[k,repeated.get(k)]))} : undefined,
    kind, ageDays, gapDays, followup, assistance, currentCount:current.length,
    recheckIn:current.length ? current[0].first+REVIEW_AFTER-now : undefined,
    itemMisses:quiz ? repeated.get(target.item) || 0 : undefined,
    itemRecovered:quiz && repeated.has(target.item) &&
      last.rows.some(r=>r.item===target.item && r.pass),
    reviewArea:!quiz && recent && focusCounts.get(target.error)>1 ? target.error : undefined,
    repeated:focusCounts.get(target.error)>1, item:target.item};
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
      error:["application","structural","deviation","metacognitive"].includes(row.error) ? row.error : null});
    groups.set(row.session,g);
  }
  for (const k of missing) groups.delete(k);
  const result = summarize([...groups.values()],false,now);
  const due=report.review?.due_at;
  if (result.status==="ready" && Number.isFinite(due) && due*1000>since) {
    if (due*1000<=now) {
      result.due=true;
      if (result.kind==="transfer") result.kind="refresh";
    } else result.recheckIn=Math.min(result.recheckIn ?? Infinity,due*1000-now);
  }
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
        !(stamp(r.createdAt)>=stamp(i ? records[i-1].createdAt : s.createdAt)) ||
        !Number.isSafeInteger(r.seq) || (i && records[i-1].seq>=r.seq))) return null;
    const payload=decode(record);
    if (payload?.phase!=="reviewed") return null;
    history.push({first:stamp(s.createdAt), last:stamp(record.createdAt), id:s.id,
      version:attemptVersion(records,decode), results:payload.results, answers:payload.answers});
  }
  return history;
}

function quizGroups(quiz, history, latest, since, now) {
  const unknown=null;
  if (!Array.isArray(history) || !valid(latest) || !(since>0) || !Number.isFinite(since)) return unknown;
  const groups=[], seen=new Set();
  for (const h of history) {
    if (!valid(h?.id) || seen.has(h.id)) return unknown;
    seen.add(h.id);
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
  return groups;
}

export function sessionsForQuiz(quiz, history, latest, since, now, activeItem) {
  const groups=quizGroups(quiz,history,latest,since,now);
  const unknown={status:"incomplete"};
  if (!groups) return unknown;
  const result=summarize(groups,true,now,activeItem);
  return result.status==="ready" && groups.at(-1).id!==latest ? unknown : result;
}

// Classroom has no reliable assistance flag. A retry stays a retry, and
// the only thing sent to the server is the version of the quiz definition.
export async function laterQuiz(props, comparison, signal) {
  const {quiz,readCurrent,readHistory}=props;
  const {since,now,after}=comparison;
  const snapshot=r=>JSON.stringify(r?.results?.map(g=>[g.questionId,g.correct,g.earned,g.status]).sort());
  const version=await quizVersion(quiz.questions);
  const validAttempt=r=>version && r?.phase==="reviewed" && r.version===version && snapshot(r)===snapshot(quiz);
  const current=await readCurrent();
  if (!validAttempt(current)) return null;
  const attempts=await readHistory(since,signal);
  signal?.throwIfAborted();
  const history=attempts?.filter(h=>h.version===version);
  const groups=quizGroups(quiz,history,current.sessionId,since,now);
  if (!groups?.length || new Set(groups.map(g=>g.id)).size!==groups.length) return null;
  groups.sort((a,b)=>a.first-b.first);
  if (groups.at(-1).id!==current.sessionId || groups.some((g,i)=>i && groups[i-1].last>=g.first)
      || snapshot(history.find(h=>h.id===current.sessionId))!==snapshot(quiz)) return null;
  const latest=await readCurrent();
  signal?.throwIfAborted();
  if (!validAttempt(latest) || latest.sessionId!==current.sessionId) return null;
  const later=groups.filter(g=>g.first>after);
  if (!later.length) return null;
  const correct=g=>g.rows.every(r=>r.pass);
  // Only the same question on the exact same version is comparable.
  // Never send item numbers, answers or retry history to the path.
  const repeated=later.at(-1).rows.map(({item,pass},index)=>({
    item, resolved:pass, misses:later.filter(g=>!g.rows[index].pass).length
  })).filter(r=>r.misses>1).sort((a,b)=>a.resolved-b.resolved || b.misses-a.misses);
  return {checks:later.length,misses:later.filter(g=>!correct(g)).length,
    ...(repeated.length ? {recurringItem:repeated[0]} : {}),
    latest:correct(later.at(-1)),days:Math.floor((later.at(-1).first-after)/86400000)};
}

export async function digest(value) {
  const bytes=new TextEncoder().encode(JSON.stringify(value));
  return Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes)),
    n=>n.toString(16).padStart(2,"0")).join("");
}

// The native objective report carries all attempts but only 20 evidence
// records. Join an authorized, same-revision projection by position and time.
// The server never returns other objectives or native session identifiers.
export function extendedReport(report, history) {
  if (!history || history.count!==report.evidence_count || (history.attempts ?? history.count)!==report.attempts?.length ||
      !Array.isArray(history.entries)) return null;
  const attempts=[], evidence=[], seen=new Set();
  for (const row of history.entries) {
    const attempt=report.attempts[row.index];
    if (!Number.isSafeInteger(row.index) || seen.has(row.index) || !attempt || attempt.at!==row.at ||
        !Number.isSafeInteger(row.group) || row.group<0 ||
        attempt.is_correct!==(row.result==="correct")) return null;
    seen.add(row.index);
    attempts.push(row.disputed ? {...attempt,error_type:null} : attempt);
    // A linked result arriving in a short report must not change the
    // fingerprint of an otherwise identical set of dismissed grades.
    if (history.scoped && history.count<=20) {
      const match=report.evidence.filter(e=>e.source==="mastery_path" &&
        e.question_id===attempt.question_id && e.knowledge_point_id===report.id);
      if (match.length!==1 || match[0].timestamp!==row.assessed || match[0].result!==row.result) return null;
      evidence.push(match[0]);
      continue;
    }
    evidence.push({question_id:attempt.question_id, knowledge_point_id:report.id,source:"mastery_path",
      assessment_type:"review", session_id:"group-"+row.group, timestamp:row.assessed,
      result:row.result, hints_used:row.hints});
  }
  // The native due date can include other activities or a withheld grade.
  // Leave native scheduling intact and never use that date for this subset.
  return {...report,attempts,evidence,evidence_count:evidence.length,
    ...(history.scoped ? {review:undefined} : {})};
}

export function sameObjective(report, current, workspace) {
  const snapshot=r=>[r?.id,r?.gate,r?.name,r?.evidence_count,r?.review?.due_at,objectiveRows(r),
    r?.attempts?.map(x=>[x.question_id,x.at,x.is_correct,x.independent,x.error_type])];
  return current?.workspace===workspace && !!current?.report &&
    JSON.stringify(snapshot(report))===JSON.stringify(snapshot(current.report));
}

export async function compareSessions({quiz,report,pathId,workspace,readCurrent,readHistory}, since, now, signal, historyWindow, activeItem) {
  signal?.throwIfAborted();
  const current=await readCurrent();
  signal?.throwIfAborted();
  const changed={status:"changed"};
  if (!current) return changed;
  let result, lineage, facts;
  if (report) {
    if (!valid(pathId) || !sameObjective(report,current,workspace)) return changed;
    if (historyWindow===null) return {status:"incomplete"};
    const projected=historyWindow && !historyWindow.local;
    const source=projected ? extendedReport(current.report,historyWindow) : current.report;
    if (!source) return changed;
    result=sessionsForObjective(source,since,now);
    if (projected && result.status==="ready") {
      result.expanded=report.evidence_count>report.evidence.length;
      if (historyWindow.scoped) result.scoped=true;
    }
    lineage=["objective",workspace,pathId,report.id];
    facts=objectiveRows(source)?.filter(r=>r.at*1000>since && r.assessed*1000>since);
  } else {
    const snapshot=r=>r.results?.map(g=>[g.questionId,g.correct,g.earned,g.status]).sort();
    if (current.phase!=="reviewed" || !valid(current.sessionId) ||
        JSON.stringify(snapshot(current))!==JSON.stringify(snapshot(quiz))) return changed;
    const version=await quizVersion(quiz.questions);
    if (!version || current.version!==version) return {status:"revision"};
    const attempts=await readHistory(since,signal);
    const history=attempts?.filter(h=>h.version===version);
    signal?.throwIfAborted();
    const latest=await readCurrent();
    if (latest?.phase!=="reviewed" || latest.sessionId!==current.sessionId || latest.version!==version ||
        JSON.stringify(snapshot(latest))!==JSON.stringify(snapshot(current))) return changed;
    result=sessionsForQuiz(quiz,history,current.sessionId,since,now,activeItem);
    if (result.status==="ready" &&
        JSON.stringify(snapshot(history.find(h=>h.id===current.sessionId)))!==JSON.stringify(snapshot(quiz))) return changed;
    if (attempts && history.length<attempts.length) {
      if (result.status==="few") return {status:"revision"};
      result.filtered=true;
    }
    lineage=["quiz",quiz.stageId,quiz.sceneId,version];
    facts=history?.map(h=>[h.id,h.first,h.last,snapshot(h)]).sort();
  }
  if (result.status!=="ready") return result;
  return {...result, source:await digest(lineage), fingerprint:await digest([lineage,facts])};
}

// The gateway separates non-overlapping periods. Never pool subjects or
// turn a learner's reaction into another assessment.
export function compareMethods(rows, corrections={}) {
  const groups=new Map();
  for (const row of rows) {
    if (row.excluded) continue;
    const {method,report}={...row,...corrections[row.token]};
    if (!groups.has(method)) groups.set(method,{method,checks:0,independent:0,
      misses:0,delayed:0,delayedMisses:0,positive:false,negative:false});
    const group=groups.get(method);
    group.positive ||= report==="helped";
    group.negative ||= report==="not_helped";
    for (const key of ["checks","independent","misses","delayed","delayedMisses"])
      group[key]+=row[key];
    // Never join a streak or an error pattern across intervening reports.
    group.progress=row.progress;
    group.latest=row.latest;
    group.stale=row.stale;
    group.days=row.days;
  }
  for (const g of groups.values()) {
    g.uncertain=g.checks-g.independent-g.misses;
    g.mixedFeedback=g.positive && g.negative;
    g.mixedChecks=g.independent>0 && g.misses>0;
    g.disagrees=(g.positive && g.misses>0) || (g.negative && g.independent>0);
  }
  return [...groups.values()];
}

// Compact observations tied to one objective or one reported interval.
// No diagnosis, no durable learner label and no answer text.
export function progressText(progress,t,includeLatest=true) {
  if (!progress) return "";
  const areas={
    application:t("Applying the idea","运用概念"),
    structural:t("Connecting concepts","联系概念"),
    deviation:t("Interpreting the idea","理解概念"),
    metacognitive:t("Checking your reasoning","检查推理"),
  };
  const recurring=Object.entries(areas).filter(([key])=>progress.recurring[key]>=2)
    .sort(([a],[b])=>progress.recurring[b]-progress.recurring[a]);
  const parts=recurring.map(([key,title])=>{
    const n=progress.recurring[key];
    // Native first-pass tags are provisional, including blank answers.
    return t(`Flagged for review in ${n} sessions · ${title}.`,`有 ${n} 次学习标记了待复习内容「${title}」。`);
  });
  const n=progress.independentRun;
  if (n>1) parts.push(t(`You then completed the last ${n} sessions correctly without help.`,
    `之后最近 ${n} 次均独立答对。`));
  else if (includeLatest && n===1) parts.push(t("You completed the latest session correctly without help.","最近一次已独立答对。"));
  else if (progress.setback && includeLatest) parts.push(t("An error followed earlier independent success.","此前独立答对，之后又出现错误。"));
  return parts.join(" ");
}

export function priorReport(row,t) {
  const reaction={
    helped:t("You found it helpful","你认为有帮助"),
    not_helped:t("You didn’t find it helpful","你认为没有帮助"),
    unknown:t("You were unsure","你不确定")
  }[row.report];
  return [t("Reported before the path check","路径测验前的反馈"),methodLabels(t)[row.method],reaction]
    .filter(Boolean).join(" · ");
}

export function methodLabels(t) {
  return {
    example:t("Example","举例"),worked:t("Worked example","完整例题"),
    analogy:t("Analogy","类比"),question:t("Guiding question","引导式提问"),
    principle:t("Formal explanation","原理讲解"),hint:t("Hint","提示"),step:t("Step by step","分步讲解")
  };
}

export function subjectPairs(local, other) {
  const byMethod=new Map(compareMethods(other).map(g=>[g.method,g]));
  const pairs=[];
  for (const a of compareMethods(local)) {
    const b=byMethod.get(a.method);
    if (!b) continue;
    const mixed=a.mixedChecks || b.mixedChecks || a.mixedFeedback || b.mixedFeedback;
    const differing=(a.positive && b.negative) || (a.negative && b.positive)
      || (a.independent>0 && b.misses>0) || (b.independent>0 && a.misses>0);
    pairs.push({method:a.method,a,b,mixed,differing});
  }
  return pairs;
}
