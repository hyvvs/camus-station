// Expose the native read path without invoking legacy imports, repair or grading.
module.exports = function learningReview(source) {
  function once(anchor, replacement) {
    if (source.split(anchor).length !== 2) throw Error("Review native learning evidence placement");
    source = source.replace(anchor, replacement);
  }
  if (this.resourcePath.endsWith("runtime.ts")) {
    if (!source.includes("async function readLatestQuizAttemptState("))
      throw Error("Review native quiz storage placement");
    return source + `
export async function camusQuizSnapshot(stageId: string, sceneId: string) {
  return readLatestQuizAttemptState({stageId,sceneId}, getRuntimeStore(), await getLearnerKey());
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
    'import {camusQuizSnapshot,camusQuizHistory} from "@/lib/quiz/runtime";';
  if (tutor) {
    once("function ObjectiveDetail({","function ObjectiveDetail({ pathId,");
    once("report: ObjectiveReport;","pathId?: string; report: ObjectiveReport;");
    once("const evidence = report.evidence", "const workspace = activeWorkspaceId();\n  const evidence = report.evidence");
  }
  const component = tutor
    ? '<LearningReview key={JSON.stringify([workspace,pathId,report.id])} report={report} pathId={pathId} workspace={workspace} readCurrent={async()=>pathId && workspace===activeWorkspaceId() ? {report:await latestObjective(pathId,report.id),workspace:activeWorkspaceId()} : null} zh={zh} />'
    : '{attemptId && <LearningReview key={JSON.stringify([stageId,sceneId,attemptId])} quiz={{stageId,sceneId,attemptId,questions,results,answers,phase}} readCurrent={()=>camusQuizSnapshot(stageId,sceneId)} readHistory={(since:number,signal:AbortSignal)=>camusQuizHistory(stageId,sceneId,since,signal)} zh={locale.startsWith("zh")} />}';
  once(anchor,anchor+"\n"+component);
  return source.replace(start,'$&\nimport LearningReview from "@camus/continuous/learning-review.jsx";\n'+imports);
};
