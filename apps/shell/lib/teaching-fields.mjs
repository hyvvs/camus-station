import {gatewayPost} from "./gateway.mjs";

// A single metadata check for all visible teaching surfaces in this document.
// BroadcastChannel covers the same browser. Other devices have their own sessions.
const observers = new Set();
let timer, pending;

async function checkChanges() {
  if (document.hidden || pending || !observers.size) return;
  const snapshot = [...observers];
  const task = new AbortController();
  pending = task;
  const timeout = setTimeout(()=>task.abort(), 8000);
  let current;
  try {
    const result = await gatewayPost("/study-context/teaching/changes", {}, false, task.signal);
    current = result.changeId;
  } catch {
    // No answer is not proof of consent. The surface owns its recovery UI.
  } finally {
    clearTimeout(timeout);
    if (pending === task) pending = null;
  }
  for (const entry of snapshot) {
    if (observers.has(entry) && current !== entry.changeId) entry.invalidate(!!current);
  }
}

export function watchTeaching(changeId, invalidate) {
  if (!changeId) return;
  const entry = {changeId, invalidate};
  observers.add(entry);
  if (observers.size === 1) {
    timer = setInterval(checkChanges, 12000);
    window.addEventListener("focus", checkChanges);
    document.addEventListener("visibilitychange", checkChanges);
  }
  return ()=>{
    observers.delete(entry);
    if (!observers.size) {
      clearInterval(timer);
      pending?.abort();
      pending = null;
      window.removeEventListener("focus", checkChanges);
      document.removeEventListener("visibilitychange", checkChanges);
    }
  };
}

// Native grades and learning-path preferences have their own revision.
// Check only while their private controls are open. Never replay a write.
export function watchEvidence(read, invalidate) {
  let job;
  const timer = setInterval(async ()=>{
    if (document.hidden || job) return;
    const task = job = new AbortController();
    const timeout = setTimeout(()=>task.abort(), 12000);
    try {
      if (!(await read(task.signal)) && job===task) invalidate();
    } catch {
      if (job===task) invalidate();
    } finally {
      clearTimeout(timeout);
      if (job===task) job=null;
    }
  },30000);
  return ()=>{
    clearInterval(timer);
    job?.abort();
    job=null;
  };
}

export const fields = {
  approach: ["Start with", {example:"An example", principle:"A principle", question:"A question"}],
  pace: ["Pace", {step:"One step at a time", concise:"A concise overview"}],
  support: ["Help", {hint:"A hint first", worked:"A worked example"}],
  challenge: ["Emphasis", {foundation:"Build foundations", transfer:"Apply in a new case"}],
  goal: ["Learning goal", {remember:"Remember key ideas", explain:"Explain in my own words",
    use:"Put ideas to use", exam:"Prepare for a test", lesson:"Follow the lesson"}],
  interest: ["Examples about", {everyday:"Everyday life", music:"Music", sport:"Sport", nature:"Nature",
    tech:"Technology", art:"Art and design", history:"History", material:"Any topic in the material"}],
};
export const chinese = {
  goal:"学习目标", remember:"记住要点", explain:"自己讲清楚", use:"实际运用", exam:"准备考试", lesson:"跟随课程",
  interest:"示例主题", everyday:"日常生活", music:"音乐", sport:"运动", nature:"自然", tech:"技术",
  art:"艺术和设计", history:"历史", material:"材料中的任意主题",
  approach:"开始方式", example:"例子", principle:"原理", question:"问题",
  pace:"节奏", step:"分步学习", concise:"简明概述", challenge:"侧重",
  foundation:"打好基础", transfer:"迁移应用", support:"帮助", hint:"先看提示", worked:"完整示例",
};
export function labelChoices(values,zh) {
  return options.map(([key,[,list]])=>zh ? chinese[values[key]] : list[values[key]]).filter(Boolean).join(" · ");
}
export const options = Object.entries(fields);
export const channelName = "camus-teaching-change";
