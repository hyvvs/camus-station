// Version a quiz definition, never a learner. Use the existing per-record
// subAnchor, leaving phase payloads, record and retry identifiers untouched.
export async function quizVersion(questions) {
  if (!Array.isArray(questions) || !questions.length ||
      new Set(questions.map(q=>q?.id)).size!==questions.length ||
      questions.some(q=>!q?.id || typeof q.question!=="string" || !q.question.trim())) return null;
  try {
    const definition=questions.map(q=>[q.id,q.type,q.question,
      q.options?.map(o=>[o.value,o.label]) ?? null,q.answer,q.hasAnswer,q.points??1,
      q.analysis,q.commentPrompt]);
    const bytes=new TextEncoder().encode(JSON.stringify(definition));
    const hash=await crypto.subtle.digest("SHA-256",bytes);
    return "quiz-v1-"+Array.from(new Uint8Array(hash),n=>n.toString(16).padStart(2,"0")).join("");
  } catch {
    // A browser without a secure context can still record and review its grades.
    return null;
  }
}

// A reload between submission and grading can mix definitions. A blank
// retry marker has no question content. Every actual phase must agree.
export function attemptVersion(records, decode) {
  const version=records.at(-1)?.subAnchor;
  if (!/^quiz-v1-[0-9a-f]{64}$/.test(version)) return null;
  let submitted=false;
  for (const record of records) {
    const payload=decode(record);
    if (!payload) return null;
    if (payload.phase==="draft" && !Object.keys(payload.answers).length) continue;
    if (record.subAnchor!==version) return null;
    if (payload.phase==="submitted") submitted=true;
  }
  return submitted && decode(records.at(-1))?.phase==="reviewed" ? version : null;
}
