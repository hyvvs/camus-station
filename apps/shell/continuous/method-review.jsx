"use client";

import {useState} from "react";
import TransferReview from "./transfer-review.jsx";
import {compareMethods, methodLabels, progressText} from "./session-review.mjs";
import css from "./learning-review.module.css";

export default function MethodReview({rows,t,change,busy,recent,comparison}) {
  const [edits,edit]=useState({});
  const labels=methodLabels(t);
  const feedback={helped:t("Helped","有帮助"),not_helped:t("Didn’t help","没有帮助"),unknown:t("Unsure","不确定")};
  if (!rows.length) return <p>{t("No matching feedback yet. In a guided session, tell your tutor which method helped or got in the way. Only reports saved for this objective while recommendations are on can appear here.",
    "暂无匹配的反馈。在引导学习中告诉导师哪种方法有用或造成困难。这里只显示开启推荐期间为本目标记录的反馈。")}</p>;
  const groups=compareMethods(rows,edits);
  const corrected=Object.keys(edits).length>0;
  return <>
    <strong>{t("Teaching methods","教学方式")}</strong>
    <p>{recent>0 ? t(`The summary above covers the latest ${recent} records. Here, each later session counts once, including earlier history.`,
      `上方汇总最近 ${recent} 条记录。这里包括更早的历史，反馈后每次学习只计一次。`) :
      t("Each session after feedback counts once for this objective.","反馈后本目标的每次学习只计一次。")}
      {" "}{t("Other factors can affect the results.","其他因素也会影响结果。")}</p>
    {groups.map(g=><section key={g.method} className={css.method}>
      <strong>{labels[g.method]} · {g.mixedFeedback ? t("Feedback varied","反馈不一") :
        feedback[g.positive?"helped":g.negative?"not_helped":"unknown"]}</strong>
      {g.checks>0 && <>
        <dl aria-label={t("Later sessions","后续学习")}>
          <div><dt>{t("Correct without help","独立完成的会话")}</dt><dd>{g.independent}</dd></div>
          <div><dt>{t("Missed or partial","错误或部分答对")}</dt><dd>{g.misses}</dd></div>
          {g.uncertain>0 && <div><dt>{t("Assisted or unclear","有帮助或不明确")}</dt><dd>{g.uncertain}</dd></div>}
        </dl>
        {(g.delayed+g.delayedMisses)>0 && <p>{t(`At least a day later · ${g.delayed} correct without help, ${g.delayedMisses} with errors.`,
          `至少一天后，独立答对 ${g.delayed} 次，有错误 ${g.delayedMisses} 次。`)}</p>}
      </>}
      {progressText(g.progress,t,false) && <p>{t("Since the latest report","最近一次反馈后")} · {progressText(g.progress,t,false)}</p>}
      {(g.mixedChecks || g.disagrees) && <p>{g.mixedChecks ?
        t("Later results were mixed. Which step still needs work?","后续表现不一。哪一步还需要练习？") :
        t("The results and your feedback differ. Try another problem before deciding.","后续成绩和反馈不一致。再做一道题后再判断。")}</p>}
      {(g.stale || !(g.progress?.independentRun>1)) && <p>{!g.latest ? t("No separate check since the latest report. Try a new problem without hints.",
        "最近一次反馈后暂无单独测验。请尝试独立完成新题。") :
        g.stale ? t("The last check is at least 30 days old. Check again.","上次测验已过去至少 30 天。请重新检查。") :
        g.latest==="miss" ? t("The latest check had an error.","最近一次测验仍有错误。") :
        g.latest==="uncertain" ? t("The latest check didn’t confirm independent recall.","最近一次测验未确认能独立回忆。") :
        g.days<1 ? t("Correct without help. Try again on another day.","已独立答对。请改天再试。") :
        t("Correct without help on the latest check.","最近一次测验独立答对。")}</p>}
    </section>)}
    {!corrected && !busy && groups.length>0 && <TransferReview {...comparison} labels={labels}/>}
    {corrected && <p role="status">{t("Preview only. Reset to exclude or restore a report.","仅预览。重置后可排除或恢复反馈。")}</p>}
    <details className={css.reports}>
      <summary>{t("Review feedback","查看反馈")} · {rows.length}</summary>
      <p>{t("Edits below preview this comparison only. To change the original, correct your tutor in this path. Excluding a report is saved until you restore it or the report changes.",
        "修改仅用于本次预览。如需更改原记录，请在本路径中向导师更正。排除设置会保留到手动恢复或原记录变更。")}</p>
      {rows.map((row,i)=>{
        const local=edits[row.token];
        const set=(key,value)=>edit(prev=>({...prev,[row.token]:{...prev[row.token],[key]:value}}));
        return <section key={row.token} className={css.method}>
          <strong>{t("Report ","反馈 ")}{i+1} · {row.excluded ? t("Excluded","已排除") :
            t(`${row.age===0?"Past 24 hours":row.age===1?"1 day ago":row.age+" days ago"} · Later sessions ${row.checks}`,
              `${row.age===0?"过去 24 小时":row.age+" 天前"} · 后续学习 ${row.checks} 次`)}</strong>
          {!row.excluded && row.checks>0 && rows.length>1 && <p>
            {t(`${row.independent} correct without help, ${row.misses} with errors.`,
              `独立答对 ${row.independent} 次，有错误 ${row.misses} 次。`)}
          </p>}
          {!row.excluded && <div>
            <label>{t("Method","方式")}<select disabled={busy} value={local?.method??row.method} onChange={e=>set("method",e.target.value)}>
              {Object.entries(labels).map(([v,name])=><option key={v} value={v}>{name}</option>)}
            </select></label>
            <label>{t("Feedback","反馈")}<select disabled={busy} value={local?.report??row.report} onChange={e=>set("report",e.target.value)}>
              {Object.entries(feedback).map(([v,name])=><option key={v} value={v}>{name}</option>)}
            </select></label>
          </div>}
          <button type="button" disabled={busy || corrected} onClick={()=>change(row)}>
            {row.excluded ? t("Restore report","恢复反馈") : t("Exclude report","排除反馈")}
          </button>
        </section>;
      })}
      {corrected && <button type="button" disabled={busy} onClick={()=>edit({})}>{t("Reset preview","重置预览")}</button>}
    </details>
  </>;
}
