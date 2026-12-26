"use client";

import {useEffect, useLayoutEffect, useRef, useState} from "react";
import {gatewayPost} from "../lib/gateway.mjs";
import {channelName, fields, chinese, watchTeaching, watchEvidence} from "../lib/teaching-fields.mjs";
import {needsRecheck, observation, outcomeChoice, reviewFingerprint} from "./learning-review.mjs";
import css from "./learning-review.module.css";

const reasons = {
  recovery:["Your latest answer was independent after an earlier miss. Try a question first to check whether the idea carries over.",
    "最近一次独立答对，之前有失误。先尝试一个问题，检验能否迁移。"],
  mixed:["The attempts point in different directions. Try starting with a question to check which part needs attention.",
    "多次作答结果不一致。可先用问题找出需要关注的部分。"],
  independent:["You answered independently more than once. Try applying the idea in another setting.",
    "你有多次独立答对的记录。可以尝试在另一情境中应用。"],
  revisit:["Several attempts need another look. Try working through one step at a time.",
    "多次作答值得回顾。可尝试分步学习。"],
  assisted:["Several correct answers used help. Try a hint before the full explanation.",
    "你在帮助下多次答对。可以先看提示，再看完整解释。"],
  contrast:["Some answers were correct and others need review. Try opening with a question to compare them.",
    "部分答对，部分值得回顾。可先用一个问题来对比。"],
  practice:["Several questions need another try. Try one step at a time.",
    "多道题值得重试。可以尝试分步学习。"],
  recall:["These answers were correct. Try recalling the idea with a question before reading the explanation.",
    "这些题目已答对。可以先用问题回忆，再阅读解释。"],
};


function Evidence({facts,t}) {
  const {basis,total,missed,independent,assisted,unknown,sessions,unaided}=facts;
  if (basis==="quiz") return <p>{t(
    `One quiz · ${total-missed} of ${total} correct. This result alone can’t show how much you’ll remember later.`,
    `一次测验 · 共 ${total} 题，答对 ${total-missed} 题。仅凭这次成绩无法判断之后能记住多少。`)}</p>;
  return <p>
    {t(`${total} answers · ${independent} correct without help, ${missed} missed or partial.`,
      `共 ${total} 次作答，独立答对 ${independent} 次，未完全答对 ${missed} 次。`)}
    {assisted>0 && t(` Correct with help · ${assisted}.`,` 有帮助时答对 ${assisted} 次。`)}
    {unknown>0 && t(` Correct with help unrecorded · ${unknown}.`,` 答对但帮助情况不明 ${unknown} 次。`)}
    {" "}{basis==="unverified" ? t("Separate sessions couldn’t be verified.","无法确认是否跨多次学习。") :
      basis==="single" ? t("These answers came from one session.","这些作答来自同一次学习。") :
      t(`Fully correct without help in ${unaided} of ${sessions} sessions.`,`${sessions} 次学习中有 ${unaided} 次全部独立答对。`)}
  </p>;
}

export default function TeachingSuggestion(props) {
  const {report, quiz, zh} = props;
  const choice = outcomeChoice(report, quiz);
  if (!choice) return null;
  const identity=JSON.stringify([props.workspace,props.pathId,report?.id,quiz?.stageId,quiz?.sceneId,quiz?.attemptId,choice.reason]);
  return <Decision key={identity} {...{choice, props, zh}}/>;
}

function Decision({choice, props, zh}) {
  const t = (en,cn)=>zh ? cn : en;
  const {quiz, workspace} = props;
  const [preview, show] = useState(null);
  const [field, selectField] = useState(choice.field);
  const [value, choose] = useState(choice.value);
  const [busy, setBusy] = useState(false);
  const [message, status] = useState("");
  const request = useRef(null);
  const bus = useRef(null);
  const stale = t("The review changed. Reopen the result and check again.","记录已变更，请重新打开并核对。");
  useLayoutEffect(()=>{
    // Re-entering a retained engine must not revive an old decision proof.
    const channel = typeof BroadcastChannel !== "undefined" ? new BroadcastChannel(channelName) : null;
    bus.current = channel;
    const invalidate=()=>{
      request.current?.abort();
      request.current=null;
      setBusy(false);
      show(old=>old ? {stale:true} : null);
    };
    invalidate();
    const hide=()=>{if (document.hidden) invalidate();};
    document.addEventListener("visibilitychange",hide);
    if (channel) channel.onmessage=invalidate;
    window.addEventListener("pagehide",invalidate);
    window.addEventListener("offline",invalidate);
    window.addEventListener("online",invalidate);
    return ()=>{
      request.current?.abort();
      channel?.close();
      document.removeEventListener("visibilitychange",hide);
      window.removeEventListener("pagehide",invalidate);
      window.removeEventListener("offline",invalidate);
      window.removeEventListener("online",invalidate);
    };
  },[]);
  useEffect(()=>watchTeaching(preview?.changeId, ()=>{
    if (!request.current) show({stale:true});
  }), [preview?.changeId]);
  const [label, list] = fields[field];
  const format = id=>zh ? chinese[id] : list[id];
  const recipient = quiz ?
    {reference:{engine:"classroom",kind:"stage",id:quiz.stageId},workspace:null} :
    {reference:{engine:"tutor",kind:"workspace",id:workspace},workspace:null};

  useEffect(()=>{
    if (!preview?.proof) return;
    return watchEvidence(async signal=>{
      if (request.current) return true;
      const state=await gatewayPost("/study-context/teaching/state",
        {recipient,pathId:props.pathId,reviewObjective:props.report?.id,watchChanges:true},false,signal);
      if (!state.enabled || state.paused || state.reviewAllowed===false || state.changeId!==preview.changeId ||
          state.pathVersion!==preview.pathVersion) return false;
      signal.throwIfAborted();
      const saved=await props.readCurrent?.();
      signal.throwIfAborted();
      return needsRecheck(props.report,state.now,saved,state.reviewSince)===preview.recheck &&
        await reviewFingerprint({...props,readCurrent:()=>saved})===preview.fingerprint;
    },()=>{if (!request.current) show({stale:true});});
  },[preview]);

  async function run(action, subject) {
    if (request.current) return;
    const controller = new AbortController();
    request.current = controller;
    setBusy(true);
    status("");
    try {
      const scope={recipient,pathId:props.pathId};
      const state=await gatewayPost("/study-context/teaching/state",
        {...scope,reviewObjective:props.report?.id},false,controller.signal);
      if (controller.signal.aborted) return;
      if (!state.enabled || state.paused) {
        show(null);
        status(t("Personalization is off here. Your results remain available.","此处未启用个性化，仍可查看成绩。"));
        return;
      }
      if (state.reviewAllowed===false) {
        show(null);
        status(t("This result includes work outside the current review. Your grades are unchanged.",
          "此结果包含当前范围外的学习记录。成绩不变。"));
        return;
      }
      const facts = observation(props.report,quiz);
      const current = await props.readCurrent?.();
      if (controller.signal.aborted) return;
      const recheck = needsRecheck(props.report,state.now,current,state.reviewSince);
      const fingerprint = await reviewFingerprint({...props,readCurrent:()=>current});
      if (controller.signal.aborted) return;
      if (!facts || !fingerprint || (preview?.fingerprint && (
          preview.recheck!==recheck || preview.fingerprint!==fingerprint ||
          JSON.stringify(preview.facts)!==JSON.stringify(facts) ||
          state.revision!==preview.revision || state.accessRevision!==preview.accessRevision ||
          state.pathVersion!==preview.pathVersion))) {
        show(null);
        status(stale);
        return;
      }
      const payload = {recipient, fingerprint, subject, pathId:props.pathId};
      if (action === "review") payload.watchChanges = true;
      if (action !== "review") {
        const {revision, accessRevision, proof} = preview;
        Object.assign(payload, {revision, accessRevision, proof});
        if (action === "apply") Object.assign(payload, {field, value});
      }
      const result = await gatewayPost("/study-context/teaching/"+action,payload,false,controller.signal);
      if (controller.signal.aborted) return;
      if (action==="review" && result.enabled && !result.handled && !result.paused &&
          (state.accessRevision!==result.accessRevision || state.revision!==result.revision ||
           state.pathVersion!==result.pathVersion)) {
        show(null);status(stale);return;
      }
      if (action !== "review") {
        bus.current?.postMessage("refresh");
        show(null);
        status(action === "apply" ? t("Saved in your learner profile.","已保存到学习档案。") :
          t("Declined. These results won’t prompt this suggestion again.","已拒绝，不会根据相同结果再次建议。"));
      } else if (result.handled || !result.enabled || result.paused) {
        show(null);
        status(result.handled ? t("Already reviewed. Your choices are unchanged.","已处理，设置未改变。") :
          t("Personalization is off here. Your results remain available.","此处未启用个性化，仍可查看成绩。"));
      } else {
        show({...result, fingerprint, facts, recheck, pathVersion:state.pathVersion});
        if (!preview?.fingerprint) {
          selectField(choice.field);
          choose(recheck ? "" : choice.value);
        }
      }
    } catch (error) {
      if (!controller.signal.aborted) {
        show(null);
        status(error.status===409 ? stale : t("Couldn’t verify this result. Reopen it and try again.","暂时无法核对，请重新打开后重试。"));
      }
    } finally {
      if (!controller.signal.aborted) {
        request.current=null;
        setBusy(false);
      }
    }
  }

  return <div className={css.decision} onKeyDown={event=>{
    if (quiz && [" ","Spacebar","ArrowRight","ArrowLeft","ArrowUp","ArrowDown","Enter"].includes(event.key))
      event.stopPropagation();
  }}>
    {preview && !preview.stale ? <>
      <strong>{t("A practice idea","练习建议")}</strong>
      <p>{preview.recheck ? t("Take a fresh check before relying on these results. You can still choose a preference yourself.",
        "请先重新练习，再参考这些成绩。你仍可自行选择偏好。") : reasons[choice.reason][zh ? 1 : 0]}</p>
      <Evidence facts={preview.facts} t={t}/>
      <p>{t("Only your chosen preference is saved. Grades and subject assignments stay the same.",
        "这只是建议。仅保存你选择的偏好，成绩和科目设置保持不变。")}</p>
      {preview.conflict && <p>{t("This path has a different request. Saving here leaves that request unchanged.",
        "此路径另有要求。在此保存不会更改原路径。")}</p>}
      <div className={css.preferences}>
        <label>{t("Save preference for","偏好范围")}
          <select value={preview.subject} disabled={busy} onChange={event=>run("review",event.target.value)}>
            <option value="">{t("General","通用")}</option>
            {Object.entries(preview.subjects).map(([id,name])=><option key={id} value={id}>{name}</option>)}
          </select>
        </label>
        <label>{t("Preference to change","要修改的偏好")}
          <select value={field} disabled={busy} onChange={event=>{
            const next=event.target.value;
            selectField(next);
            choose(!preview.recheck && next===choice.field ? choice.value : "");
          }}>
            {Object.entries(fields).map(([id,[name]])=>
              <option key={id} value={id}>{zh ? chinese[id] : name}</option>)}
          </select>
        </label>
        <label>{t("New value","新设置")}
          <select aria-label={`${zh ? chinese[field] : label} · ${t("New value","新设置")}`} value={value} disabled={busy} onChange={event=>choose(event.target.value)}>
            {!value && <option value="">{t("Choose a preference","选择偏好")}</option>}
            {Object.keys(list).map(id=><option key={id} value={id}>{format(id)}</option>)}
          </select>
        </label>
      </div>
      <p>{t("Current choice","当前偏好")} · {format(preview.values[field]) || t("No preference","未指定")}</p>
      <div>
        <button type="button" disabled={busy || !value} onClick={()=>run("apply",preview.subject)}>
          {t("Save preference","保存偏好")}</button>
        <button type="button" disabled={busy} onClick={()=>run("decline",preview.subject)}>
          {t("Decline","拒绝")}</button>
        <button type="button" disabled={busy} onClick={()=>show(null)}>{t("Not now","暂不处理")}</button>
      </div>
    </> : <button type="button" disabled={busy} onClick={()=>run("review")}>
      {t("Review teaching suggestion","查看教学建议")}</button>}
    <p role="status">{busy ? t("Checking…","正在核对…") : preview?.stale ? stale : message}</p>
  </div>;
}
