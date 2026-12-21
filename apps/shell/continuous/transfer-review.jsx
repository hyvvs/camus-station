"use client";

import {useEffect, useRef, useState} from "react";
import {gatewayPost} from "../lib/gateway.mjs";
import {quizVersion} from "./quiz-version.mjs";
import {priorReport, laterQuiz, sameObjective, subjectPairs, progressText} from "./session-review.mjs";
import css from "./learning-review.module.css";

function Subjects({rows,other,paths,labels,t}) {
  const match=subjectPairs(rows,other);
  if (!match.length) return <p>{t("No shared method with feedback on these two objectives yet.",
    "这两个目标暂时没有相同方法的反馈。")}</p>;
  return <>
    <p>{t("Results belong to each path. The current subject may have changed since these checks.",
      "成绩归于各自的路径。当前科目可能与作答时不同。")}</p>
    {match.map(({a,b,method,mixed,differing})=>
    <section key={method} className={css.method}>
      <strong>{labels[method]}</strong>
      {[a,b].map((g,i)=><section key={i}>
        <strong>{paths[i].name || t("This path","当前路径")} · {g.mixedFeedback ? t("Feedback varied","反馈不一") :
          g.positive ? t("Helped","有帮助") : g.negative ? t("Didn’t help","没有帮助") : t("Unsure","不确定")}</strong>
        {paths[i].subject!==paths[i].name && <p>{t("Current subject","当前科目")} · {paths[i].subject}</p>}
        <p>{t(`${g.independent} correct without help, ${g.misses} with errors, ${g.uncertain} assisted or unclear.`,
          `独立答对 ${g.independent} 次，有错误 ${g.misses} 次，有帮助或不明确 ${g.uncertain} 次。`)}</p>
        {g.delayed+g.delayedMisses>0 && <p>{t(
          `At least a day later · ${g.delayed} correct without help, ${g.delayedMisses} with errors.`,
          `至少一天后，独立答对 ${g.delayed} 次，有错误 ${g.delayedMisses} 次。`)}</p>}
        {progressText(g.progress,t,false) && <p>{t("Since the latest report","最近一次反馈后")} · {progressText(g.progress,t,false)}</p>}
        {(g.stale || !(g.progress?.independentRun>1)) && <p>{!g.latest ? t("No check since the latest report.","最近反馈后暂无测验。") :
          g.stale ? t("Last checked at least 30 days ago.","上次测验在至少 30 天前。") :
          g.latest==="miss" ? t("Most recent check had an error.","最近一次有错误。") :
          g.latest==="uncertain" ? t("Independent recall is unclear.","独立回忆情况不明。") :
          g.days>0 ? t("Correct without help after a day or more.","至少一天后独立答对。") :
          t("Correct without help on the same day.","当天独立答对。")}</p>}
      </section>)}
      {(mixed || differing || a.disagrees || b.disagrees) && <p>{mixed ?
        t("Evidence varies within a subject. Try a fresh problem in each.","同一科目的结果不一致。请分别试做新题。") :
        differing ? t("These paths differ. What would you change for each one?","两条路径表现不同。你会如何分别调整？") :
        t("Feedback and later checks differ. Revisit the difficult step.","反馈与后续表现不一致。请重试难点。")}</p>}
    </section>)}
    <p>{t("The tasks may differ in difficulty. Your subject settings stay separate.",
      "任务难度可能不同。两个科目的设置仍保持独立。")}</p>
  </>;
}

export function BookHistory({period,t}) {
  if (!period) return null;
  return <p>{period==="older" ? t(
    "Some checks predate the current book or its assignment. They describe the objective only.",
    "部分测验早于当前书籍更新或指定时间，仅反映目标的学习情况。") :
    period==="unknown" ? t(
    "These are the current assignments. The edition used for earlier checks is unknown.",
    "这里只显示当前指定的书籍。早期测验所用版本不明。") :
    t("The dates fit the current assignment. They don’t show which edition you used.",
      "时间与当前指定的书籍相符，但无法证明作答时使用了哪个版本。")}</p>;
}

function AcrossBooks({result,t}) {
  const {quiz,books,additional,after}=result;
  return <section className={css.method}>
    <strong>{books.length>1 ? t("Shared books","共同书籍") : t("Shared book","共同书籍")} · {books.join(" · ")}</strong>
    <BookHistory period={result.bookHistory} t={t}/>
    {result.method && <p>{priorReport(result,t)}</p>}
    {progressText(result.progress,t) && <p>{t("On the learning path","在学习路径中")} · {progressText(result.progress,t)}</p>}
    {additional && <p>{t("This quiz also draws on another book.","这次测验还涉及其他书籍。")}</p>}
    {result.bookHistory==="older" ? <p>{t(
      "Try a new independent check on this objective before comparing quiz attempts.",
      "请先对这个目标重新独立测验，再比较答题记录。")}</p> :
      !after ? <p>{t("First complete an independent check on the path objective.","请先在路径目标中独立完成测验。")}</p> :
      !quiz ? <p>{t("No verified attempt on this quiz version after the independent check.",
        "独立测验后，此版本暂无可核实的作答。")}</p> :
      <>
        <p>{t(`After an unaided path success, ${quiz.checks} quiz attempts included ${quiz.misses} with errors.`,
          `路径独立答对后，共 ${quiz.checks} 次测验，其中 ${quiz.misses} 次有误。`)}</p>
        {quiz.recurringItem && <p>{t(
          `Question ${quiz.recurringItem.item} was missed or partial on ${quiz.recurringItem.misses} attempts.`,
          `第 ${quiz.recurringItem.item} 题有 ${quiz.recurringItem.misses} 次未完全答对。`)}
          {" "}{quiz.recurringItem.resolved ? t("You answered it correctly on the latest try.","最近一次已答对。") :
            t("Try that step again with the book open.","请对照书本重试这一步。")}</p>}
        <p>{quiz.latest ? t("The latest attempt was correct.","最近一次作答正确。") :
          t("The latest attempt still had an error.","最近一次仍有错误。")}
          {" "}{quiz.days>0 && t("You tried again at least a day later. ","至少隔一天后再次尝试。")}{t("Help isn’t tracked here. Which step from the book did you reuse?",
            "此处未记录是否获得帮助。你运用了书中的哪一步？")}</p>
      </>}
  </section>;
}

export default function TransferReview({recipient,view,t,props,labels}) {
  const [data,setData]=useState(null);
  const [notice,setNotice]=useState("");
  const [busy,setBusy]=useState(false);
  const task=useRef(null), expiry=useRef(null);
  const {quiz,pathId,report,workspace,readCurrent}=props;
  const refresh=t("Reopen the comparison to verify current access and results.","请重新打开比较以核实权限和成绩。");

  function clear(){
    clearTimeout(expiry.current);
    task.current?.abort();
    task.current=null;
    setBusy(false); setData(null); setNotice("");
  }
  async function load(peer="",point=""){
    const scope=data?.scope;
    clear();
    const job=task.current=new AbortController();
    setBusy(true);
    try {
      const body={recipient,pathId,window:view.window};
      if (quiz) {
        body.scene=quiz.sceneId;
        body.version=await quizVersion(quiz.questions);
        const saved=await readCurrent();
        if (!body.version || saved?.version!==body.version || saved.phase!=="reviewed")
          throw Error("changed");
      } else if (!sameObjective(report,await readCurrent(),workspace)) throw Error("changed");
      if (peer) body.peer=peer;
      if (point) Object.assign(body,{point,scope});
      job.signal.throwIfAborted();
      // Finish the potentially slow local scan before the gateway rechecks the
      // selected books and permissions. Never send quiz answers or retry history.
      let history;
      if (quiz && point) {
        if (!Number.isFinite(data.since) || data.since<=0) throw Error("changed");
        history=await props.readHistory(data.since,job.signal);
        job.signal.throwIfAborted();
      }
      const result=await gatewayPost("/study-context/teaching/compare",body,false,job.signal);
      if (quiz && point && result.after) {
        if (result.since!==data.since) throw Error("changed");
        result.quiz=await laterQuiz({...props,readHistory:async()=>history},result,job.signal);
      }
      if (!quiz && !sameObjective(report,await readCurrent(),workspace)) throw Error("changed");
      job.signal.throwIfAborted();
      if (document.hidden || !navigator.onLine) return;
      setData({...result,peer,point});
      // This is a private snapshot. Expire it rather than repeatedly opening
      // source files while the user is reading a different part of a lesson.
      expiry.current=setTimeout(()=>{clear();setNotice(refresh);},120000);
    } catch {
      if (!job.signal.aborted) setNotice(refresh);
    } finally {if (task.current===job) setBusy(false);}
  }
  useEffect(()=>{
    const interrupt=()=>{if (task.current) {clear();setNotice(refresh);}};
    const hide=()=>{if (document.hidden) interrupt();};
    document.addEventListener("visibilitychange",hide);
    window.addEventListener("offline",interrupt);
    if (quiz) void load();
    return ()=>{
      clearTimeout(expiry.current);
      task.current?.abort();
      document.removeEventListener("visibilitychange",hide);
      window.removeEventListener("offline",interrupt);
    };
  },[view]);
  const peer=data?.paths?.find(p=>p.id===data.peer);
  return <section className={css.transfer} aria-busy={busy}>
    {busy && <p role="status">{t("Checking results…","正在核对成绩…")}</p>}
    {notice && <p role="status">{notice}</p>}
    {!data && !busy && <button type="button" onClick={()=>load()}>
      {quiz ? t("Check again","重新检查") : t("Compare subjects","比较科目")}
    </button>}
    {data && <>
      {!data.paths.length ? <p>{quiz ? t("Choose a saved lesson with verified book citations and an available learning path.",
        "请选择包含已核实书籍引用的课程和可用学习路径。") :
        t("Assign this path and another path to different subjects in Path preferences.",
          "请在路径偏好中将本路径和另一路径分配给不同科目。")}</p> :
        <label>{quiz ? t("Learning path","学习路径") : t("Compare with","选择对照科目")}
          <select value={data.peer} onChange={e=>load(e.target.value)}>
            <option value="">{t("Choose a path","选择路径")}</option>
            {data.paths.map(p=><option key={p.id} value={p.id}>{p.subject && p.subject!==p.name ? p.subject+" · " : ""}{p.name}</option>)}
          </select>
        </label>}
      {data.goals && (!data.goals.length ? <p>{quiz ? t("No objective on this path cites the same book.",
        "此路径中没有引用同一本书的目标。") : t("No objectives available.","暂无可用目标。")}</p> :
        <label>{t("Objective","学习目标")}
          <select value={data.point} onChange={e=>load(data.peer,e.target.value)}>
            <option value="">{t("Choose an objective","选择目标")}</option>
            {data.goals.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        </label>)}
      {data.point && (quiz ? <AcrossBooks result={data} t={t}/> :
        <Subjects rows={view.methods} other={data.methods} paths={[{name:data.sourcePath,subject:data.subject},peer]} labels={labels} t={t}/>)}
      {!quiz && <button type="button" onClick={clear}>{t("Close comparison","关闭比较")}</button>}
    </>}
  </section>;
}
