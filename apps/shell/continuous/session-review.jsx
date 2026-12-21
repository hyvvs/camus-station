"use client";

import {useEffect, useLayoutEffect, useRef, useState} from "react";
import {gatewayPost} from "../lib/gateway.mjs";
import {channelName, labelChoices, watchTeaching} from "../lib/teaching-fields.mjs";
import {priorReport, progressText, compareSessions, exercise, practiceHelp, sameObjective} from "./session-review.mjs";
import MethodReview from "./method-review.jsx";
import TransferReview, {BookHistory} from "./transfer-review.jsx";
import {addReviewTask} from "./review-plan.mjs";
import css from "./learning-review.module.css";

function RelatedChecks({rows, t}) {
  if (!rows.length) return <p>{t("This path has no direct prerequisite links for this objective.",
    "此目标暂无直接关联的前置或后续目标。")}</p>;
  return <>
    <strong>{t("Linked objectives","关联目标")}</strong>
    <p>{t("Compare your last unaided success on a prerequisite with later sessions on a new objective. Which step did you reuse?",
      "对照前置目标的独立答对记录和后续目标的表现。你在哪一步运用了以前的方法？")}</p>
    {rows.map((row,i)=><div key={i}>
      <strong>{row.prerequisite ? t("Builds on","前置目标") : t("Leads to","后续目标")} · {row.name}</strong>
      {row.method && <p>{priorReport(row,t)}</p>}
      {row.books && <p>{t("Different assigned books","不同的指定书籍")} · {row.books[0].join(" · ")} → {row.books[1].join(" · ")}</p>}
      <BookHistory period={row.bookHistory} t={t}/>
      {!row.latest ? <p>{t("No clear sequence yet. Check the prerequisite independently, then try the linked objective in a different session.",
        "证据尚不足。请先独立完成前置目标，再在另一次学习中尝试后续目标。")}</p> :
        <p>{t(`Later sessions · ${row.checks}. Correct without help · ${row.independent}. Missed or partial · ${row.misses}.`,
          `后续共 ${row.checks} 次，独立答对 ${row.independent} 次，有错误或部分答对 ${row.misses} 次。`)}
          {" "}{row.latest==="miss" ? t("Revisit the step connecting the two.","请复习两者的衔接步骤。") :
            row.latest==="uncertain" ? t("Independent use is still unconfirmed.","能否独立运用仍待确认。") :
            t("Try explaining the connection without a hint.","试着不用提示说明两者的联系。")}
        </p>}
      {progressText(row.progress,t) && <p>{progressText(row.progress,t)}</p>}
    </div>)}
  </>;
}

export default function SessionReview(props) {
  const {quiz,report,workspace,zh}=props;
  const t=(en,cn)=>zh ? cn : en;
  const [view,setView]=useState(null);
  const [busy,setBusy]=useState(false);
  const [notice,say]=useState("");
  const request=useRef(null), bus=useRef(null);
  const changed=t("The results or settings changed. Compare again.","记录或设置已变更，请重新比较。");
  const previous = useRef(null), resume = useRef(false);
  useLayoutEffect(()=>{
    const reset=()=>{
      request.current?.abort();
      request.current=null;
      setView(null); setBusy(false); say("");
    };
    // React Activity pauses these subscriptions when changing engines
    // without changing document.visibilityState. Do not revive a comparison.
    // Keep an unfinished exercise mounted, hidden until its consent is verified.
    const identity=[report,quiz?.results,quiz?.questions,workspace,props.pathId,quiz?.stageId,quiz?.attemptId];
    resume.current=!!view?.started && identity.every((item,i)=>item===previous.current?.[i]);
    previous.current=identity;
    if (resume.current) {setChecking(true);setBusy(false);say("");}
    else reset();
    const channel=typeof BroadcastChannel!=="undefined" ? new BroadcastChannel(channelName) : null;
    bus.current=channel;
    if (channel) channel.onmessage=reset;
    const interrupt=()=>{if (request.current) reset();};
    window.addEventListener("pagehide",reset);
    window.addEventListener("offline",interrupt);
    return ()=>{
      request.current?.abort(); request.current=null; channel?.close();
      window.removeEventListener("pagehide",reset);
      window.removeEventListener("offline",interrupt);
    };
  },[report,quiz?.results,quiz?.questions,workspace,props.pathId,quiz?.stageId,quiz?.attemptId]);
  const recipient=quiz ?
    {reference:{engine:"classroom",kind:"stage",id:quiz.stageId},workspace:null} :
    {reference:{engine:"tutor",kind:"workspace",id:workspace},workspace:null};
  // A sleeping tab can miss a cross-tab message. Hide the exercise on
  // return until the same owner, path and consent window are confirmed.
  const [checking,setChecking]=useState(false);
  const [disconnected,setDisconnected]=useState(false);
  const [retry,recheck]=useState(0);
  useEffect(()=>{
    if (!view) {setChecking(false);setDisconnected(false);return;}
    let probe, boundary;
    const schedule=delay=>{
      clearTimeout(boundary);
      // The gateway supplies the clock. A long-running view also rechecks
      // when a result ages out or the native review becomes due.
      if (Number.isFinite(delay) && delay>0)
        boundary=setTimeout(()=>verify("boundary"), Math.min(Math.ceil(delay), 2_000_000_000));
    };
    const verify=async(event)=>{
      const quiet=event==="poll";
      if (event==="boundary" && request.current) return schedule(1000);
      if (quiet && (document.hidden || request.current || probe)) return;
      probe?.abort();
      if (!quiet) {
        request.current?.abort();
        request.current=null;
        setBusy(false);
        setChecking(true);
        setDisconnected(false);
      }
      if (document.hidden) return;
      const task=new AbortController();
      probe=task;
      try {
        const verifyWindow=extra=>gatewayPost("/study-context/teaching/window",
          {recipient,pathId:props.pathId,...extra},false,task.signal);
        const consent=await verifyWindow(view.fingerprint && report ? {objective:report.id} : {});
        let current=consent.window===view.window;
        if (current && view.fingerprint && !task.signal.aborted) {
          // Native corrections can also arrive while a practice draft is
          // visible. Check both sides of the read without hiding a valid draft.
          const result=await compareSessions(props,consent.since,consent.now,task.signal,consent.history,
            view.started ? view.item : undefined);
          current=result.fingerprint===view.fingerprint && !task.signal.aborted &&
            (await verifyWindow()).window===view.window;
          if (current && !task.signal.aborted) {
            if (["ageDays","currentCount","due","assistance","kind"].some(k=>view[k]!==result[k])) {
              // Preserve any in-progress answer and explicit one-off help.
              setView(old=>old===view ? {...view,...result} : old);
            } else schedule(result.recheckIn);
          }
        }
        if (quiet && request.current) return;
        if (!task.signal.aborted && !current) {
          request.current?.abort(); setView(null); say(changed);
        } else if (!task.signal.aborted) setDisconnected(false);
      } catch (reason) {
        if (!task.signal.aborted) {
          if (!reason.status || reason.status>=500) setDisconnected(true);
          else {setView(null);say(changed);}
        }
      } finally {if (probe===task) {probe=null; setChecking(false);}}
    };
    const stop=watchTeaching(view.changeId, available=>{
      if (request.current) return;
      if (!available) setDisconnected(true);
      else {probe?.abort(); setView(null); say(changed);}
    });
    const timer=setInterval(()=>verify("poll"),30000);
    document.addEventListener("visibilitychange",verify);
    window.addEventListener("offline",verify);
    window.addEventListener("online",verify);
    schedule(view.recheckIn);
    if (resume.current || document.hidden || disconnected || navigator.onLine===false) void verify();
    else setChecking(false);
    resume.current=false;
    return ()=>{
      probe?.abort();
      stop?.();
      clearInterval(timer);
      clearTimeout(boundary);
      document.removeEventListener("visibilitychange",verify);
      window.removeEventListener("offline",verify);
      window.removeEventListener("online",verify);
    };
  },[view,retry]);
  const item=view?.item;
  const choosing=view?.conflict && !view.choice;
  const topic=quiz ? t("quiz question ","测验题 ")+item : report?.name || t("This objective","本学习目标");
  const task=(t("Revisit ","复习 ")+topic).slice(0,180);
  const statuses={
    revision:t("Compare two completed attempts on this version. Earlier or unverified versions stay in your quiz history.",
      "需要当前版本的两次完整作答。旧版或无法核实版本的作答仍保留在测验历史中。"),
    few:t("Complete two new graded sessions on this objective or quiz after turning recommendations on or resuming.",
      "开启或恢复推荐后，请在同一目标或测验中完成两次评分。"),
    incomplete:t("Some grades, session details or dates are unavailable. A comparison would be unreliable.",
      "部分评分、会话或时间记录不完整，暂时无法可靠比较。"),
    unclear:t("These sessions overlap. Their order is unclear.","会话时间重叠，无法确定先后顺序。"),
    changed,
    full:t("Your plan is full.","计划已满。"),
    blocked:t("Couldn’t update your plan. Check it in Home.","无法更新计划，请在首页检查。"),
    added:t("Added to your plan.","已添加到计划。"),
    exists:t("Already in your plan.","已在计划中。")
  };
  async function run(action,row) {
    if (request.current) return;
    const job=new AbortController();
    request.current=job;
    setBusy(true); say("");
    const post=(path,data={})=>gatewayPost("/study-context/teaching/"+path,
      {recipient,pathId:props.pathId,...data,...(path==="window" ? {watchChanges:true} : {})},false,job.signal);
    const stop=message=>{if (!job.signal.aborted) {setView(null); say(message);}};
    try {
      const check=async()=>{
        const comparePath=report && action!=="transfer";
        const extra=action==="linked" || action==="methods";
        if (row) {
          const saved=await post("method-choice",{objective:report.id,window:view.window,
            token:row.token,excluded:!row.excluded});
          if (job.signal.aborted) return;
          if (!saved.changed) return stop(changed);
          bus.current?.postMessage("refresh");
          setView(null);
        }
        const consent=await post("window",extra ? {objective:report.id,[action]:true} :
          comparePath ? {objective:report.id} : {});
        if (job.signal.aborted) return;
        if (!consent.available) return stop(t("Enable guided study and Study recommendations in your learner profile, and resume this lesson if paused.",
          "请在学习档案中启用个性化学习和学习推荐，并恢复已暂停的课程。"));
        if (action==="transfer") {
          setView({transfer:true,window:consent.window,changeId:consent.changeId});
          return;
        }
        if (extra) {
          if (!Array.isArray(consent[action])) return stop(statuses.incomplete);
          if (!sameObjective(report,await props.readCurrent(),workspace) || job.signal.aborted)
            return stop(changed);
          const latest=await post("window");
          if (job.signal.aborted) return;
          if (latest.window!==consent.window) return stop(changed);
          setView({[action]:consent[action],window:consent.window,changeId:consent.changeId});
          if (row) say(row.excluded ? t("Report restored.","已恢复反馈。") : t("Report excluded.","已排除反馈。"));
          return;
        }
        if (action!=="compare" && view?.window!==consent.window) return stop(changed);
        const result=await compareSessions(props,consent.since,consent.now,job.signal,consent.history,
          view?.started && action!=="compare" ? view.item : undefined);
        if (job.signal.aborted) return;
        if (result.status!=="ready") return stop(statuses[result.status]);
        if (action!=="compare" && (view?.fingerprint!==result.fingerprint || view?.item!==result.item))
          return stop(changed);
        const hide=action==="snooze" || action==="dismiss";
        const decision=await post(hide ? action : "recommend",
          {window:consent.window,fingerprint:result.fingerprint});
        if (job.signal.aborted) return;
        if (!decision.available) {
          if (hide) bus.current?.postMessage("refresh");
          return stop(decision.snoozed ? t("Snoozed for one day.","已推迟一天。") :
            t("Dismissed for these results.","已忽略本次结果的建议。"));
        }
        if (action==="plan") {
          let saved;
          try {
            saved=addReviewTask(localStorage,decision.ownerId,result.source,task);
            if (saved==="added") window.dispatchEvent(new StorageEvent("storage",
              {key:"merge-kit.home-plan.v1:"+decision.ownerId}));
          } catch { saved="blocked"; }
          say(statuses[saved]);
        } else {
          const choice=action==="path" || action==="profile" ? action :
            action==="start" ? view.choice : null;
          const practice=choice==="profile" ? decision.practice : decision.pathPractice ?? decision.practice;
          setView({...result,choice,practice,conflict:decision.conflict,unresolved:decision.unresolved,
            path:decision.pathPractice,profile:decision.practice,window:consent.window,changeId:consent.changeId,started:action==="start"});
        }
      };
      if (action==="plan" && navigator.locks)
        await navigator.locks.request("camus-add-review",{signal:job.signal},check);
      else await check();
    } catch (reason) {stop(reason.status===409 ? changed : t("Couldn’t verify this review. Reopen the result and try again.","无法核实记录，请重新打开并重试。"));}
    finally {if (request.current===job) {request.current=null;setBusy(false);}}
  }

  return <section className={css.decision} aria-busy={busy}
    onKeyDown={e=>{if (quiz && (e.target.tagName==="SELECT" || [" ","Spacebar"].includes(e.key))) e.stopPropagation();}}>
    {!view && <div>
      <button type="button" disabled={busy} onClick={()=>run("compare")}>
        {quiz ? t("Compare attempts","比较作答") : t("Compare sessions","比较会话")}
      </button>
      {quiz && <button type="button" disabled={busy} onClick={()=>run("transfer")}>
        {t("Compare with a path","对照学习路径")}
      </button>}
      {report && <button type="button" disabled={busy} onClick={()=>run("methods")}>
        {t("Compare methods","比较教学方式")}
      </button>}
      {report && <button type="button" disabled={busy} onClick={()=>run("linked")}>
        {t("Check linked objectives","查看关联目标")}
      </button>}
    </div>}
    {disconnected && <div role="status">
      {view?.methods ? t("Feedback is hidden until Camus reconnects.","重新连接前，反馈已隐藏。") :
        t("Practice is hidden until Camus reconnects.","重新连接前，练习内容已隐藏。")}
      <button type="button" onClick={()=>recheck(n=>n+1)}>{t("Check again","重新检查")}</button>
    </div>}
    {(view?.linked || view?.methods || view?.transfer) && <div hidden={checking || disconnected} className={css.practice}>
      {view.transfer ? <TransferReview {...{recipient,view,t,props}}/> :
        view.methods ? <MethodReview rows={view.methods} t={t} busy={busy} change={row=>run("methods",row)}
        comparison={{recipient,view,t,props}}
        recent={report?.evidence_count>report?.evidence?.length ? report.evidence.length : null}/> :
        <RelatedChecks rows={view.linked} t={t}/>}
      <div><button type="button" disabled={busy} onClick={()=>{setView(null);say("");}}>{t("Back to review","返回分析")}</button></div>
    </div>}
    {view && !view.linked && !view.methods && !view.transfer && <div hidden={checking || disconnected} className={css.practice}>
      <strong>{task}</strong>
      <p>{quiz ? <>
        {t(`Across ${view.count} attempts on this quiz, question ${item} was missed or partial ${view.itemMisses} ${view.itemMisses===1?"time":"times"}.`,
          `本测验共 ${view.count} 次作答，第 ${item} 题有 ${view.itemMisses} 次未完全答对。`)}
        {view.itemRecovered ? t(" You got it right on your latest try."," 最近一次已答对。") :
          view.repeated && t(" This item needed another look on your latest try."," 最近一次仍需复习此题。")}
      </> : <>
        {t(`Across ${view.count} sessions on this objective, ${view.independent} were fully correct without help and ${view.misses} included errors or partial answers.`,
          `本目标共 ${view.count} 次学习，${view.independent} 次全部独立答对，${view.misses} 次有错误或未完全答对。`)}
        {view.count>view.independent+view.misses && t(` In the other ${view.count-view.independent-view.misses}, support was used or unclear.`,
          ` 另有 ${view.count-view.independent-view.misses} 次获得帮助或帮助情况不明。`)}
        {view.helped>0 && t(` Correct answers with help appeared in ${view.helped} ${view.helped===1?"session":"sessions"}.`,` 有 ${view.helped} 次学习在帮助下答对。`)}
        {" "}{progressText(view.progress,t,!view.gapDays)}
        {view.recent && !view.gapDays && !view.progress?.setback && t(" The latest still had a gap."," 最近一次仍有未掌握的内容。")}
      </>}</p>
      {view.filtered && <p>{t("Only attempts matching this version are included.","仅比较当前版本的作答。")}</p>}
      {view.scoped && <p>{t("Only eligible practice sessions are compared. Your full history stays in the original review.",
        "仅比较符合条件的练习会话。完整历史仍保留在原始记录中。")}</p>}
      {view.expanded && <p>{t("Includes earlier graded sessions beyond the latest 20 records.",
        "包括最近二十条记录之前的已评分会话。")}</p>}
      {view.gapDays>0 && <p>
        {t(`Latest check after ${view.gapDays} ${view.gapDays===1?"day":"days"} · `,
          `最近两次间隔 ${view.gapDays} 天 · `)}
        {{setback:t("A miss after earlier success. Recheck the difficult step.","此前成功，本次有误。请复查难点。"),
          miss:t("There was still a missed or partial answer.","仍有错题或未完全答对。"),
          independent:t("Correct without help on that check.","此次独立答对。"),
          uncertain:t("Independent recall is still unconfirmed.","能否独立回忆仍待确认。"),
          correct:t("Correct on this attempt. Help was not tracked.","此次答对。未记录是否使用提示。")}[view.followup]}
      </p>}
      {view.currentCount===0 ? <p>{t(`Last attempt started ${view.ageDays} days ago. Try a fresh check at the same level.`,
        `距最近一次开始作答已有 ${view.ageDays} 天。请先做一次同等难度的练习。`)}</p> :
        view.currentCount<view.count && <p>{t(
          `Only the last 30 days guide this exercise (${view.currentCount} of ${view.count}). Earlier results stay in your history.`,
          `仅根据最近 30 天的 ${view.currentCount} 次记录调整本次练习，共 ${view.count} 次。早期记录仍保留。`)}</p>}
      {view.due && <p>{t("Your learning path has a review due.","此路径有一项到期复习。")}</p>}
      {view.started && quiz && <strong>{quiz.questions[item-1]?.question}</strong>}
      {view.unresolved && <p>{t("Unrecognized path requests stay in the path. Only matched choices are used here.",
        "未识别的要求保留在原路径中，此处仅使用已匹配的选项。")}</p>}
      {choosing ? <>
        <p>{t("Which approach should this exercise use? Your saved choices will stay the same.",
          "本次练习使用哪种方式？不会改变已保存的偏好。")}</p>
        <div>
          <button type="button" disabled={busy} onClick={()=>run("path")}>
            {t("Path","路径")} · {labelChoices(view.path,zh)}</button>
          <button type="button" disabled={busy} onClick={()=>run("profile")}>
            {t("Profile","档案")} · {labelChoices(view.profile,zh)}</button>
        </div>
      </> : <>
        {view.choice && !view.started && <p>{view.choice==="path" ? t("Path","路径") : t("Profile","档案")} · {labelChoices(view.practice,zh)}</p>}
        <p>{exercise(view,t)}</p>
      </>}
      {view.started && <label>
        {t("Help for this exercise","仅本次练习的帮助")}
        <select value={view.override || ""} disabled={busy}
          onChange={event=>setView({...view,override:event.target.value})}>
          <option value="">{t("Default","默认")} · {({
            try:t("Try on my own","先独立尝试"),hint:t("A hint first","先看提示"),
            worked:t("A worked example","完整示例")
          })[practiceHelp({...view,override:null})] || t("Follow the lesson","跟随课程")}</option>
          <option value="try">{t("Try on my own","先独立尝试")}</option>
          <option value="hint">{t("A hint first","先看提示")}</option>
          <option value="worked">{t("A worked example","完整示例")}</option>
        </select>
      </label>}
      {view.started && quiz && practiceHelp(view)==="worked" &&
        typeof quiz.questions[item-1]?.analysis==="string" && quiz.questions[item-1].analysis.trim() &&
        <details key={item} className={css.reports}>
          <summary>{t("Review the explanation for this question","查看本题解析")}</summary>
          <p>{quiz.questions[item-1].analysis}</p>
        </details>}
      {view.started && <label>
        {t("Practice here. Your draft clears when you leave this review.","在此练习，离开分析时清除草稿。")}
        <textarea rows={3} autoComplete="off" spellCheck={false} onKeyDown={e=>e.stopPropagation()}/>
      </label>}
      <div>
        {!choosing && <button type="button" disabled={busy} onClick={()=>run(view.started?"compare":"start")}>
          {view.started ? t("Back to review","返回分析") : t("Start practice","开始练习")}</button>}
        {view.choice && !view.started && <button type="button" disabled={busy} onClick={()=>run("compare")}>
          {t("Change approach","更改方式")}</button>}
        <button type="button" disabled={busy} onClick={()=>run("plan")}>{t("Add to plan","加入计划")}</button>
        <button type="button" disabled={busy} onClick={()=>run("snooze")}>{t("Snooze a day","推迟一天")}</button>
        <button type="button" disabled={busy} onClick={()=>run("dismiss")}>{t("Dismiss","忽略")}</button>
      </div>
    </div>}
    <p role="status">{checking ? t("Checking…","正在核对…") : notice}</p>
  </section>;
}
