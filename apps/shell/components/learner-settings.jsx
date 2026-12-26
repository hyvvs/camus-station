"use client";

import {useEffect, useLayoutEffect, useRef, useState} from "react";
import Link from "next/link";
import {ChevronDown, SlidersHorizontal} from "lucide-react";
import {gatewayPost} from "../lib/gateway.mjs";
import css from "./learner-settings.module.css";

import {fields, options, channelName, labelChoices, watchTeaching, watchEvidence} from "../lib/teaching-fields.mjs";

function useTeaching(recipient, dirty=false, pathId, resetDraft) {
  const viewId=useRef(null);
  const [locked,lock]=useState(false);
  const [record, setRecord] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const controller = useRef(null);
  const channel = useRef(null);
  const pending = useRef(false);
  const scope = JSON.stringify([recipient || null,pathId]);
  const stale = "Teaching settings changed elsewhere. Reload to review your saved choices.";
  async function run(action, data={}, message="", retainDraft=false) {
    const reading=action==="state" || action==="inspect";
    if (controller.current || (!reading && (locked || !viewId.current))) return;
    const task = new AbortController();
    controller.current = task;
    pending.current = false;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const post = (name, body) => gatewayPost("/study-context/teaching/"+name, {
        ...body, ...(recipient ? {recipient, pathId} : {}),
        ...(["state","inspect"].includes(name) ? {watchChanges:true} : {})
      }, false, task.signal);
      let result = await post(action, reading ? data : {...data,viewId:viewId.current});
      if (task.signal.aborted) return;
      if (reading) {
        const previous=viewId.current;
        viewId.current=result.viewId;
        if (previous && previous!==result.viewId) resetDraft?.();
        else if (retainDraft && dirty && record) {
          // Keep the edit and its original write versions. Reflect a remote
          // opt-out immediately without silently rebasing the unsaved work.
          setRecord({...record, enabled:result.enabled, recommendations:result.recommendations,
            changeId:result.changeId});
          lock(false);
          if (record.revision!==result.revision || record.accessRevision!==result.accessRevision ||
              record.reviewRevision!==result.reviewRevision) setError(stale);
          return;
        }
        lock(false);
      } else {
        channel.current?.postMessage("refresh");
        if (action === "pause" && !result.paused && result.enabled) result = await post("state", {});
      }
      if (task.signal.aborted) return;
      setRecord(prev => action === "enable" || action === "recommendations" ? {...prev, ...result} :
        {changeId:prev?.changeId, ...result});
      setNotice(message);
      return result;
    } catch (reason) {
      if (!task.signal.aborted) {
        if (reading || !reason.status || [401,403].includes(reason.status)) lock(true);
        setError(reason.message || "Unable to update teaching preferences.");
      }
    } finally {
      if (controller.current === task) {
        controller.current = null;
        setBusy(false);
        if (pending.current && recipient) {setRecord(null);void load();}
        else if (pending.current) setError(stale);
      }
    }
  }
  function load(retainDraft=false) { return run(recipient ? "state" : "inspect",{},"",retainDraft===true); }
  // React Activity can retain the draft while suspending subscriptions.
  // Hide old guidance before the first paint. Keep the original write
  // versions until the gateway confirms this is still the same session.
  const previousScope = useRef(null);
  useLayoutEffect(() => {
    const returning = previousScope.current === scope;
    previousScope.current = scope;
    if (!returning) {
      viewId.current=null;
      setRecord(null);
    }
    lock(true);
    void load(returning);
    return () => {
      controller.current?.abort();
      controller.current = null;
    };
  }, [scope]);
  useEffect(() => {
    const bus = typeof BroadcastChannel !== "undefined" ? new BroadcastChannel(channelName) : null;
    channel.current = bus;
    function invalidate() {
      if (controller.current) pending.current = true;
      else if (dirty) { setNotice(""); setError(stale); }
      else void load();
    }
    function refresh() { if (!document.hidden && (!dirty || locked) && !controller.current) void load(true); }
    function reconnect() {
      // The app can still reach a local gateway without internet. Check it
      // directly. Never queue a private write or replay an interrupted one.
      controller.current?.abort();
      controller.current=null;
      lock(true);
      if (!document.hidden) void load(true);
    }
    const stop = watchTeaching(record?.changeId, available=>{
      if (controller.current || document.hidden) return;
      if (!available) {
        lock(true);
        setError("Unable to verify teaching settings. Reload to try again.");
      } else void load(true);
    });
    const stopPath = pathId && record?.pathVersion && !locked ? watchEvidence(async signal=>{
      if (controller.current) return true;
      const state=await gatewayPost("/study-context/teaching/state",
        {recipient,pathId,viewId:viewId.current},false,signal);
      return state.pathVersion===record.pathVersion;
    },refresh) : null;
    if (bus) bus.onmessage = invalidate;
    window.addEventListener("focus", refresh);
    window.addEventListener("offline", reconnect);
    window.addEventListener("online", reconnect);
    window.addEventListener("pagehide", reconnect);
    document.addEventListener("visibilitychange", reconnect);
    return () => {
      window.removeEventListener("focus", refresh);
      window.removeEventListener("offline", reconnect);
      window.removeEventListener("online", reconnect);
      window.removeEventListener("pagehide", reconnect);
      document.removeEventListener("visibilitychange", reconnect);
      stop?.();
      stopPath?.();
      bus?.close();
      channel.current = null;
    };
  }, [scope, dirty, locked, record]);
  return {record:locked ? null : record, busy, error, notice, run, load, setNotice};
}

function Messages({api, reload, dirty}) {
  if (api.error) return <div role="alert" className={css.line}>
    {api.error} <button type="button" disabled={api.busy} onClick={reload}>
      {dirty ? "Discard edits and reload" : "Reload"}
    </button>
  </div>;
  return <p role="status">{api.busy ? "Updating…" : api.notice}</p>;
}

function Disclosure({title, children}) {
  const [open, setOpen] = useState(false);
  return <details className={css.box} onToggle={event=>setOpen(event.currentTarget.open)}>
    <summary><SlidersHorizontal size={16} aria-hidden />{title}<ChevronDown size={16} aria-hidden /></summary>
    {children && (open ? children : null)}
  </details>;
}

export function LearnerSettings() {
  return <Disclosure title="Learner profile"><Editor/></Disclosure>;
}

function Editor() {
  const [focus, setFocus] = useState("");
  const [draft, setDraft] = useState(null);
  const [confirm, setConfirm] = useState("");
  const api = useTeaching(null, !!draft || !!confirm, undefined, ()=>reset());
  const {record, busy, run} = api;
  function reset(next="") {
    setDraft(null);
    setFocus(next);
    setConfirm("");
    api.setNotice("");
  }
  function cancelEdit(next) {
    reset(next);
    if (api.error) void api.load();
  }
  const feedback = <Messages api={api} dirty={!!draft} reload={()=>{reset(); void api.load();}}/>;
  if (!record) return feedback;
  const {general, subjects, enabled, revision, accessRevision} = record;
  const key = focus === null || subjects[focus] ? focus : "";
  const saved = key === null ? {name:"", values:{}} :
    key ? subjects[key] : {name:"", values:general, updated:record.updated};
  const {name, values} = draft || saved;
  const ids = Object.keys(subjects);
  const label = id => id ? subjects[id].name : "General";
  async function edit(action, payload, message) {
    const result = await run(action, {revision, accessRevision, ...payload}, message);
    if (result) {
      setFocus(result.focus);
      setDraft(null);
      setConfirm("");
    }
  }
  function change(field, value) {
    const next = {...values};
    if (value) next[field] = value;
    else delete next[field];
    setDraft({name, values:next});
  }
  const movable = Object.keys(values).flatMap(field => ["", ...ids].filter(id => id !== key &&
    !(id ? subjects[id].values : general)[field]).map(target => ({field, target})));
  return <div className={css.body}>
    <div className={css.line}>
      <strong>Personalize guided study</strong>
      <button type="button" role="switch" aria-label="Personalize guided study" aria-checked={enabled}
        disabled={busy} onClick={()=>run("enable", {accessRevision, enabled:!enabled},
          enabled ? "Paused everywhere. Your choices are saved." : "On for guided study unless paused there.")}>
        {enabled ? "On" : "Off"}
      </button>
    </div>
    <p>These choices guide passage and practice selection in Chat and Classroom.
      When on, the model receives teaching instructions. Subject names stay here.
      Regular chats, Memory and grades are separate.</p>
    <div className={css.line}>
      <strong>Study recommendations</strong>
      <button type="button" role="switch" aria-label="Study recommendations" aria-checked={!!record.recommendations}
        disabled={busy} onClick={()=>run("recommendations", {accessRevision, reviewRevision:record.reviewRevision,
          recommendations:!record.recommendations}, record.recommendations ? "Review suggestions off." :
          "On for new results when guided study is enabled.")}>
        {record.recommendations ? "On" : "Off"}
      </button>
    </div>
    <p>Use Compare sessions in Review attempts after two new graded sessions on one objective or quiz.
      Comparisons run here when you ask. Pauses exclude earlier results on resume.
      {record.recommendations && !enabled && " Paused with guided study."}</p>
    <div className={css.line}>
      <label>Guidance for
        <select value={key ?? "new"} disabled={busy || !!draft || !!confirm} onChange={event=>reset(event.target.value)}>
          {["", ...ids].map(id=><option key={id} value={id}>{label(id)}</option>)}
          {key === null && <option value="new">New subject</option>}
        </select>
      </label>
      {key !== null && <button type="button" disabled={busy || !!draft || !!confirm || ids.length >= 100}
        onClick={()=>{reset(null); setDraft({name:"", values:{}});}}>Add subject</button>}
    </div>
    {key !== "" && <label>Subject name
      <input maxLength={64} value={name} disabled={busy || !!confirm}
        onChange={event=>setDraft({name:event.target.value, values})}/>
    </label>}
    <p>{key === "" ? "General choices apply unless you choose a subject with different guidance." :
      "Choose this subject under Study a passage. Leave a field on General to inherit changes."}</p>
    <div className={css.grid}>
      {options.map(([field, [title, list]])=><label key={field}>{title}
        <select value={values[field] || ""} disabled={busy || !!confirm} onChange={event=>change(field, event.target.value)}>
          <option value="">{key === "" ? "No preference" : "General · "+(list[general[field]] || "No preference")}</option>
          {Object.entries(list).map(([id, value])=><option value={id} key={id}>{value}</option>)}
        </select>
      </label>)}
    </div>
    <p>Your goal guides review. Camus favors examples that fit your interests when the material supports them.</p>
    {draft ? <div className={css.actions}>
      <button type="button" className={css.save} disabled={busy || (key !== "" && !name.trim())}
        onClick={()=>edit("save", {subject:key, name, values}, enabled ? "Guidance saved." : "Saved. Personalization is off.")}>
        Save guidance
      </button>
      <button type="button" disabled={busy} onClick={()=>cancelEdit(key || "")}>Cancel</button>
    </div> : saved.updated ? <p>Set by you · {new Date(saved.updated*1000).toLocaleString()}</p> : null}
    {!draft && !confirm && movable.length > 0 && <MoveChoice key={key+":"+revision} {...{movable, busy, label}}
      move={item=>edit("move", {...item, source:key}, "Moved to "+label(item.target)+".")}/>}
    {!draft && (ids.length > 0 || Object.keys(general).length > 0) && (confirm ?
      <div className={css.confirm}>
        <p>{confirm === "forget" ? "Remove "+label(key)+"? Linked chats and lessons will use General." :
          "Clear choices, subjects, assignments and correction history? Pauses and reminders to hide reviewed suggestions stay in place. Your grades, chats and lessons are unchanged."}</p>
        <div className={css.actions}>
          <button type="button" disabled={busy} onClick={()=>edit(confirm, confirm === "forget"
            ? {subject:key} : {confirm:"clear teaching preferences"}, "Teaching choices updated.")}>
            {confirm === "forget" ? "Confirm removal" : "Confirm clear"}
          </button>
          <button type="button" disabled={busy} onClick={()=>cancelEdit(key || "")}>Cancel</button>
        </div>
      </div> : <div className={css.actions}>
        {key && <button type="button" disabled={busy} onClick={()=>setConfirm("forget")}>Remove subject</button>}
        <button type="button" disabled={busy} onClick={()=>setConfirm("clear")}>Clear teaching choices</button>
      </div>)}
    {!draft && !confirm && record.history?.length > 0 &&
      <CorrectionHistory record={record} busy={busy} label={label}
        undo={()=>edit("undo", {}, "Previous choices restored.")}/>}
    {feedback}
  </div>;
}

function CorrectionHistory({record, busy, label, undo}) {
  const title = {create:"Subject added", rename:"Subject renamed", edit:"Choices edited",
    apply:"Suggestion saved", decline:"Suggestion declined", move:"Preference moved", undo:"Edit undone"};
  return <details>
    <summary>Correction history</summary>
    <p>Up to 32 recent decisions. A declined suggestion stays hidden for the same results.</p>
    <ol className={css.history}>
      {record.history.map((entry, index)=><li key={entry.revision}>
        <strong>{title[entry.action]}{entry.subject !== undefined && " · "+(label(entry.subject)||"Removed subject")}</strong>
        <p>{new Date(entry.at*1000).toLocaleString()}</p>
        {entry.action==="move" && <p>{fields[entry.field][0]} · {label(entry.source)} → {label(entry.subject)}</p>}
        {Object.entries(entry.changes || {}).map(([key,[before,after]])=>{
          const [name, values]=fields[key];
          const fallback=entry.subject ? "General" : "No preference";
          return <p key={key}>{name} · {values[before]||fallback} → {values[after]||fallback}</p>;
        })}
        {index===0 && record.canUndo && <button type="button" disabled={busy} onClick={undo}>Undo last edit</button>}
      </li>)}
    </ol>
  </details>;
}

function MoveChoice({movable, busy, label, move}) {
  const [index, setIndex] = useState(0);
  return <details>
    <summary>Move a preference</summary>
    <p>Move a saved choice to another scope. Existing choices there are protected.</p>
    <div className={css.line}>
      <select aria-label="Preference and destination" disabled={busy} value={index}
        onChange={event=>setIndex(Number(event.target.value))}>
        {movable.map(({field, target}, i)=><option key={i} value={i}>
          {fields[field][0]} → {label(target)}
        </option>)}
      </select>
      <button type="button" disabled={busy} onClick={()=>move(movable[index])}>Move</button>
    </div>
  </details>;
}

export function Personalization({recipient}) {
  if (!["conversation","stage"].includes(recipient?.reference?.kind)) return null;
  return <Disclosure title="Personalization"><Scope recipient={recipient}/></Disclosure>;
}

export function PathPreferences({workspace,pathId,zh}) {
  const recipient = {reference:{engine:"tutor",kind:"workspace",id:workspace},workspace:null};
  return <Disclosure title={zh ? "路径偏好" : "Path preferences"}>
    <PathScope {...{recipient,pathId,zh}}/>
  </Disclosure>;
}

function PathScope({recipient,pathId,zh}) {
  const api = useTeaching(recipient,false,pathId);
  const {record,busy,run} = api;
  const t=(en,cn)=>zh ? cn : en;
  if (!record) return <Messages api={api} reload={api.load}/>;
  const {enabled,paused,subjects,subject,values,accessRevision,revision,pathVersion}=record;
  return <div className={css.body}>
    {enabled && !paused && subjects && <>
      <label>{t("Subject for this path","此路径的科目")}
        <select value={subject} disabled={busy} onChange={event=>run("select",
          {subject:event.target.value,revision,accessRevision,pathVersion},t("Saved for this path.","此路径已保存。"))}>
          <option value="">{t("General","通用")}</option>
          {Object.entries(subjects).map(([id,name])=><option key={id} value={id}>{name}</option>)}
        </select>
      </label>
      <p>{labelChoices(values,zh) ||
        t("No saved choices for this subject.","此科目未设置偏好。")}</p>
      {record.conflict && <p>{t("Some path and profile choices differ. Choose which to use when you practice.",
        "路径与档案的偏好不同，请在练习时选择。")}</p>}
      {record.unresolved && <p>{t("Some path requests need interpretation. They stay in the original path.",
        "部分路径要求需要解释，仍保留在原路径中。")}</p>}
    </>}
    {!enabled && <p>{t("Personalization is off everywhere.","个性化已全局关闭。")}</p>}
    {paused && <p>{t("Paused for this path.","此路径已暂停。")}</p>}
    <div className={css.actions}>
      {enabled && <button type="button" disabled={busy} onClick={()=>run("pause",
        {paused:!paused,accessRevision})}>{paused ? t("Resume for this path","恢复此路径") :
          t("Pause for this path","暂停此路径")}</button>}
      <Link href="/settings/progress">{t("Learner profile","学习档案")}</Link>
    </div>
    <Messages api={api} reload={api.load}/>
  </div>;
}

function Scope({recipient}) {
  const api = useTeaching(recipient);
  const {record, busy, run} = api;
  const place = recipient.reference.kind === "stage" ? "lesson" : "chat";
  const feedback = <Messages api={api} reload={api.load}/>;
  if (!record) return feedback;
  const {enabled, paused, accessRevision, revision, subject, subjects, values} = record;
  return <div className={css.body}>
    {enabled && !paused && subjects && <>
      <label>Subject for this {place}
        <select value={subject} disabled={busy} onChange={event=>run("select",
          {subject:event.target.value, revision, accessRevision}, "Saved for this "+place+".")}>
          <option value="">General</option>
          {Object.entries(subjects).map(([id, name])=><option key={id} value={id}>{name}</option>)}
        </select>
      </label>
      <p>{options.map(([key, [, list]])=>list[values[key]]).filter(Boolean).join(" · ") || "No teaching preferences set."}</p>
    </>}
    {!enabled && <p>Personalization is off everywhere.</p>}
    {paused && <p>Paused for this {place}.</p>}
    <div className={css.actions}>
      {enabled && <button type="button" disabled={busy} onClick={()=>run("pause",
        {paused:!paused, accessRevision})}>{paused ? "Resume" : "Pause"} for this {place}</button>}
      <Link href="/settings/progress">Learner profile</Link>
    </div>
    {feedback}
  </div>;
}
