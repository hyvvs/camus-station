// Insert one optional disclosure in each existing review, preserving the
// native attempt controls, history, scores, retry, and grading lifecycle.
module.exports = function learningReview(source) {
  const tutor = this.resourcePath.endsWith("ObjectiveDetail.tsx");
  const anchor = tutor ? "<GateBar report={report} />" :
    "<ScoreBanner score={earnedScore} total={totalPoints} results={results} />";
  const start = /^["']use client["'];/;
  if (!start.test(source) || source.split(anchor).length !== 2)
    throw Error("Review native learning evidence placement");
  const component = tutor
    ? '<LearningReview key={report.id} report={report} zh={zh} />'
    : '{attemptId && <LearningReview key={JSON.stringify([stageId,sceneId,attemptId])} quiz={{stageId,sceneId,attemptId,questions,results,answers,phase}} zh={locale.startsWith("zh")} />}';
  return source.replace(start,'$&\nimport LearningReview from "@camus/continuous/learning-review.jsx";')
    .replace(anchor,anchor+"\n"+component);
};
