"use client";

import {useEffect, useRef, useState} from "react";
import {gatewayPost} from "../lib/gateway.mjs";
import {channelName} from "../lib/teaching-fields.mjs";
import {compareSessions} from "./session-review.mjs";
import {addReviewTask} from "./review-plan.mjs";
import css from "./learning-review.module.css";

function exercise({kind, practice={}, repeated, recent}, t) {
  // Explicit choices win over a possible next challenge inferred from a grade.
  const {challenge, pace, support, approach}=practice;
  if (kind==="transfer" && (challenge==="foundation" || pace==="step"))
    return t("Name the rule you used. Show the first step where it matters.",
      "说出所用规则，并指出用到它的第一步。");
  if (support==="worked" && (recent || kind==="support"))
    return t("Follow a worked example. Cover the next line, predict it and check your reasoning.",
      "对照例题，遮住下一行并预测，再检查推理。");
  if (recent && (repeated || pace==="step" || support==="hint"))
    return t("Try just the first uncertain step. Check one clue, then explain the step in your own words.",
      "从第一个不确定的步骤开始。查看一条提示，再用自己的话解释。");
  if (approach==="example" && kind!=="transfer")
    return t("Choose a concrete example. Explain which steps work and check the tricky one against the original.",
      "选择一个具体例子，说明有效步骤，再对照原题检查难点。");
  if (approach==="principle" && kind!=="transfer")
    return t("State the rule from memory. Which part explains your latest result?",
      "凭记忆说出规则，其中哪部分能解释最近的结果？");
  return {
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
}

export default function SessionReview(props) {
  const {quiz,report,workspace,zh}=props;
  const t=(en,cn)=>zh ? cn : en;
  const [view,setView]=useState(null);
  const [busy,setBusy]=useState(false);
  const [notice,say]=useState("");
  const request=useRef(null), bus=useRef(null);
  const changed=t("The results or settings changed. Compare again.","记录或设置已变更，请重新比较。");
  useEffect(()=>{
    const reset=()=>{
      request.current?.abort();
      request.current=null;
      setView(null); setBusy(false); say("");
    };
    reset();
    const channel=typeof BroadcastChannel!=="undefined" ? new BroadcastChannel(channelName) : null;
    bus.current=channel;
    if (channel) channel.onmessage=reset;
    window.addEventListener("pagehide",reset);
    return ()=>{request.current?.abort(); channel?.close(); window.removeEventListener("pagehide",reset);};
  },[report,quiz?.results,quiz?.questions,workspace]);
  const recipient=quiz ?
    {reference:{engine:"classroom",kind:"stage",id:quiz.stageId},workspace:null} :
    {reference:{engine:"tutor",kind:"workspace",id:workspace},workspace:null};
  const item=view?.item;
  const topic=quiz ? t("quiz question ","测验题 ")+item : report?.name || t("This objective","本学习目标");
  const task=(t("Revisit ","复习 ")+topic).slice(0,180);
  const statuses={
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
  async function run(action) {
    if (request.current) return;
    const job=new AbortController();
    request.current=job;
    setBusy(true); say("");
    const post=(path,data={})=>gatewayPost("/study-context/teaching/"+path,{recipient,...data},false,job.signal);
    const stop=message=>{if (!job.signal.aborted) {setView(null); say(message);}};
    try {
      const check=async()=>{
        const consent=await post("window");
        if (job.signal.aborted) return;
        if (!consent.available) return stop(t("Enable guided study and Study recommendations in your learner profile, and resume this lesson if paused.",
          "请在学习档案中启用个性化学习和学习推荐，并恢复已暂停的课程。"));
        if (action!=="compare" && view?.window!==consent.window) return stop(changed);
        const result=await compareSessions(props, consent.since, consent.now, job.signal);
        if (job.signal.aborted) return;
        if (result.status!=="ready") return stop(statuses[result.status]);
        if (action!=="compare" && view?.fingerprint!==result.fingerprint) return stop(changed);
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
        } else setView({...result,practice:decision.practice,window:consent.window,started:action==="start"});
      };
      if (action==="plan" && navigator.locks)
        await navigator.locks.request("camus-add-review",{signal:job.signal},check);
      else await check();
    } catch {stop(t("Couldn’t verify this review. Reopen the result and try again.","无法核实记录，请重新打开并重试。"));}
    finally {if (request.current===job) {request.current=null;setBusy(false);}}
  }

  return <section className={css.decision} aria-busy={busy}
    onKeyDown={e=>{if (quiz && [" ","Spacebar"].includes(e.key)) e.stopPropagation();}}>
    {!view && <button type="button" disabled={busy} onClick={()=>run("compare")}>
      {quiz ? t("Compare attempts","比较作答") : t("Compare sessions","比较会话")}
    </button>}
    {view && <>
      <strong>{task}</strong>
      <p>{quiz ? <>
        {t(`Across ${view.count} attempts on this quiz, question ${item} was missed or partial ${view.itemMisses} ${view.itemMisses===1?"time":"times"}.`,
          `本测验共 ${view.count} 次作答，第 ${item} 题有 ${view.itemMisses} 次未完全答对。`)}
        {view.itemRecovered ? t(" You got it right on your latest try."," 最近一次已答对。") :
          view.repeated && t(" This item needed another look on your latest try."," 最近一次仍需复习此题。")}
      </> : <>
        {t(`Across ${view.count} sessions on this objective, ${view.wins} included a correct answer and ${view.misses} included a missed or partial answer.`,
          `本目标共 ${view.count} 次学习，其中 ${view.wins} 次有答对，${view.misses} 次有未答对或部分答对。`)}
        {view.repeated && t(" An error category recurred."," 同类错误出现多次。")}
        {view.helped>0 && t(` Support was used in ${view.helped} sessions.`,` 有 ${view.helped} 次在帮助下答对。`)}
        {view.kind==="recovery" && t(" The latest was correct."," 最近一次已答对。")}
        {view.recent && t(" The latest still had a gap."," 最近一次仍有未掌握的内容。")}
      </>}</p>
      {view.started && quiz && <strong>{quiz.questions[item-1]?.question}</strong>}
      <p>{exercise(view,t)}</p>
      {view.started && <label>
        {t("Practice here. Your draft clears when you leave this review.","在此练习，离开分析时清除草稿。")}
        <textarea rows={3} autoComplete="off" spellCheck={false} onKeyDown={e=>e.stopPropagation()}/>
      </label>}
      <div>
        <button type="button" disabled={busy} onClick={()=>run(view.started?"compare":"start")}>
          {view.started ? t("Back to review","返回分析") : t("Start practice","开始练习")}</button>
        <button type="button" disabled={busy} onClick={()=>run("plan")}>{t("Add to plan","加入计划")}</button>
        <button type="button" disabled={busy} onClick={()=>run("snooze")}>{t("Snooze a day","推迟一天")}</button>
        <button type="button" disabled={busy} onClick={()=>run("dismiss")}>{t("Dismiss","忽略")}</button>
      </div>
    </>}
    <p role="status">{notice}</p>
  </section>;
}
