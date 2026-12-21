"use client";

import { useId, useState } from "react";
import { objectiveReview, classroomReview, linkedChecks } from "./learning-review.mjs";
import {PathPreferences} from "../components/learner-settings.jsx";
import SessionReview from "./session-review.jsx";
import TeachingSuggestion from "./teaching-suggestion.jsx";
import css from "./learning-review.module.css";

function Breakdown({ report, quiz, zh }) {
  const t = (en,cn) => zh ? cn : en;
  const labels = {
    independent:t("Correct independently","独立答对"),
    assisted:t("Correct with help","借助提示答对"),
    unknown:t("Correct · help unknown","答对 · 提示情况未知"),
    revisit:t("Try again","再试一次"),
    partial:t("Partial credit","部分得分"),
    skipped:t("No answer","未作答"),
    ungraded:t("No confirmed grade","暂无确认成绩"),
  };
  const questionList = values => (zh ? "题号 " : values.length === 1 ? "Question " : "Questions ") + values.join(zh ? "、" : ", ");
  const summary = report ? objectiveReview(report) : null;
  const questions = quiz ? classroomReview(quiz) : null;
  const values = summary?.counts ?? questions ?? {};
  const items = Object.entries(values).filter(([,n]) => Array.isArray(n) ? n.length : n);
  return <>
    {items.length > 0 ? <dl>
      {items.map(([name,value]) => <div key={name}>
        <dt>{labels[name]}</dt>
        <dd>{Array.isArray(value) ? questionList(value) : value}</dd>
      </div>)}
    </dl> : <p>{questions ? t("No questions flagged for another try.","暂无需要重试的题目。") :
      t("No verified attempts in this report.","此报告中暂无可验证的作答。")}</p>}
    {linkedChecks(report).map(({source,count,correct})=><p key={source}>
      {source==="book" ? t("Book checks","书籍自测") : t("Reading checks","阅读自测")}
      {t(` · ${correct} of ${count} correct in this report. Reviewed separately from independent practice.`,
        ` · 此报告共 ${count} 次，答对 ${correct} 次。与独立练习分开统计。`)}
    </p>)}
    {summary?.recovery && <p>{t("After an earlier miss or partial answer, your latest verified attempt was correct without help.",
      "之前有答错或部分答对的题目，最近一次经核实的作答已独立答对。")}</p>}
    {summary?.incomplete && <p>{t("Only attempts with matching evidence in this report are counted.","仅统计此报告中有对应记录的作答。")}</p>}
    {questions && <p>{t("This quiz doesn’t track whether you used help.","此测验未记录是否使用提示。")}</p>}
    <p>{t("This review is temporary and leaves your grades unchanged.","此分析不会保存，也不会更改成绩。")}</p>
  </>;
}

export default function LearningReview({ report, quiz, zh, pathId, workspace, readCurrent, readHistory }) {
  const [open, setOpen] = useState(false);
  const panel = useId();
  if (report && !report.attempts?.length && !report.evidence?.length) return null;
  if (quiz && quiz.phase !== "reviewing") return null;
  return <div className={css.review} data-camus-learning-review="">
    <button type="button" aria-expanded={open} aria-controls={panel} onClick={() => setOpen(!open)}
      onKeyDown={event => {
        // Keep native button activation without also toggling Classroom playback.
        if (quiz && (event.key === " " || event.key === "Spacebar")) event.stopPropagation();
      }}>
      <svg aria-hidden="true" viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <path d="m6 4 4 4-4 4"/>
      </svg>
      {zh ? "查看作答分析" : "Review attempts"}
    </button>
    <div id={panel} hidden={!open}>{open && <>
      <Breakdown report={report} quiz={quiz} zh={zh} />
      {pathId && <PathPreferences {...{pathId, workspace, zh}}/>}
      {(pathId || readHistory) && <SessionReview {...{report, quiz, zh, pathId, workspace, readCurrent, readHistory}}/>}
      {(pathId || quiz) && <TeachingSuggestion {...{report, quiz, zh, pathId, workspace, readCurrent}}/>}
    </>}</div>
  </div>;
}
