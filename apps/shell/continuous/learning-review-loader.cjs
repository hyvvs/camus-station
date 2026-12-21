// Expose the native read path without invoking legacy imports, repair or grading.
module.exports = function learningReview(source) {
  function once(anchor, replacement) {
    if (source.split(anchor).length !== 2) throw Error("Review native learning evidence placement");
    source = source.replace(anchor, replacement);
  }
  if (this.resourcePath.endsWith("runtime.ts")) {
    if (!source.includes("async function readLatestQuizAttemptState("))
      throw Error("Review native quiz storage placement");
    // Only the native writer sees the transient definition. Persist the
    // opaque item anchor through the existing optional storage contract.
    once("export interface QuizAttemptRecordInput {",
      "export interface QuizAttemptRecordInput {\n  camusQuestions?: readonly unknown[];");
    once("const payload: QuizAttemptPayload = {",
      `const anchor = input.camusQuestions && await quizVersion(input.camusQuestions);
      const payload: QuizAttemptPayload = {`);
    once("id: mintRecordId(),", "id: mintRecordId(),\n                ...(anchor ? {subAnchor:anchor} : {}),");
    return source + `
import {quizVersion,attemptVersion} from "@camus/continuous/quiz-version.mjs";
export async function camusQuizSnapshot(stageId: string, sceneId: string) {
  const store=getRuntimeStore(), key=await getLearnerKey();
  const current=await readLatestQuizAttemptState({stageId,sceneId}, store, key);
  if (!current) return;
  const records=await store.listRecords(current.sessionId,{sceneId});
  if (key !== await getLearnerKey()) return;
  // Use the original submission time. A regrade cannot make an old attempt recent.
  const submitted=records.find(record=>asQuizPayload(record)?.phase==="submitted");
  return {...current,version:attemptVersion(records,asQuizPayload),
    submittedAt:submitted?.createdAt,reviewedAt:records.at(-1)?.createdAt};
}
// Use the new native draft id. Reusing the completed parent id would
// coalesce an identical submission with the previous immutable grade.
export async function camusRetryTarget(stageId: string, sceneId: string) {
  const saved=await camusQuizSnapshot(stageId,sceneId);
  if (!saved || saved.status!=="active" || saved.phase!=="draft" || Object.keys(saved.answers).length)
    throw new QuizRetryProgressedError(saved?.sessionId || sceneId);
  return saved.sessionId;
}
export async function camusQuizHistory(stageId: string, sceneId: string, since: number, signal?: AbortSignal) {
  const { quizHistory } = await import("@camus/continuous/session-review.mjs");
  const key = await getLearnerKey();
  const result = await quizHistory(getRuntimeStore(), asQuizPayload, stageId, sceneId, key,
    quizAttemptId(stageId,sceneId,key), since, signal);
  return key === await getLearnerKey() ? result : null;
}
`;
  }
  if (/(?:LearningBoard|ModuleOutline)\.tsx$/.test(this.resourcePath)) {
    once("<ObjectiveDetail report={report}", "<ObjectiveDetail pathId={pathId} report={report}");
    return source;
  }
  const tutor = this.resourcePath.endsWith("ObjectiveDetail.tsx");
  const anchor = tutor ? "<GateBar report={report} />" :
    "<ScoreBanner score={earnedScore} total={totalPoints} results={results} />";
  const start = /^["']use client["'];/;
  if (!start.test(source)) throw Error("Review native learning evidence placement");
  const imports = tutor ?
    'import {fetchObjectiveReport as latestObjective} from "@/lib/learning-api";\nimport {activeWorkspaceId} from "@/lib/workspace-scope";' :
    'import {camusQuizSnapshot,camusQuizHistory,camusRetryTarget} from "@/lib/quiz/runtime";';
  if (tutor) {
    once("function ObjectiveDetail({","function ObjectiveDetail({ pathId,");
    once("report: ObjectiveReport;","pathId?: string; report: ObjectiveReport;");
    once("const evidence = report.evidence", "const workspace = activeWorkspaceId();\n  const evidence = report.evidence");
  }
  if (!tutor) {
    once("runtimeWriter.cancelDraft();", "runtimeWriter.cancelDraft();\n    let nextId=attemptId;");
    once("() => persistQuizRetry({ stageId, sceneId, attemptId }, runtimeWriter),",
      `async () => {
        await persistQuizRetry({ stageId, sceneId, attemptId }, runtimeWriter);
        nextId=await camusRetryTarget(stageId,sceneId);
      },`);
    once("setPhase('not_started');", "setRuntimeGate({status:'ready',attemptId:nextId});\n        setPhase('not_started');");
    once("answers: next,", "answers: next, camusQuestions:questions,");
    once("persistQuizSubmission({ stageId, sceneId, attemptId, answers }",
      "persistQuizSubmission({ stageId, sceneId, attemptId, answers, camusQuestions:questions }");
    once("attemptId, answers, results: ordered", "attemptId, answers, results: ordered, camusQuestions:questions");
    once("[attemptId, runtimeWriter, sceneId, stageId]", "[attemptId, runtimeWriter, sceneId, stageId, questions]");
    once("[attemptId, answers, runtimeWriter, sceneId, stageId, viewLifetime]",
      "[attemptId, answers, runtimeWriter, sceneId, stageId, viewLifetime, questions]");
  }
  const component = tutor
    ? '<LearningReview key={JSON.stringify([workspace,pathId,report.id])} report={report} pathId={pathId} workspace={workspace} readCurrent={async()=>pathId && workspace===activeWorkspaceId() ? {report:await latestObjective(pathId,report.id),workspace:activeWorkspaceId()} : null} zh={zh} />'
    : '{attemptId && <LearningReview key={JSON.stringify([stageId,sceneId,attemptId])} quiz={{stageId,sceneId,attemptId,questions,results,answers,phase}} readCurrent={()=>camusQuizSnapshot(stageId,sceneId)} readHistory={(since:number,signal:AbortSignal)=>camusQuizHistory(stageId,sceneId,since,signal)} zh={locale.startsWith("zh")} />}';
  once(anchor,anchor+"\n"+component);
  return source.replace(start,'$&\nimport LearningReview from "@camus/continuous/learning-review.jsx";\n'+imports);
};
