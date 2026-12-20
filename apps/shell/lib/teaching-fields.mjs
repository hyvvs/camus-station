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

export const fields = {
  approach: ["Start with", {example:"An example", principle:"A principle", question:"A question"}],
  pace: ["Pace", {step:"One step at a time", concise:"A concise overview"}],
  support: ["Help", {hint:"A hint first", worked:"A worked example"}],
  challenge: ["Emphasis", {foundation:"Build foundations", transfer:"Apply in a new case"}],
};
export const chinese = {
  approach:"开始方式", example:"例子", principle:"原理", question:"问题",
  pace:"节奏", step:"分步学习", concise:"简明概述", challenge:"侧重",
  foundation:"打好基础", transfer:"迁移应用", support:"帮助", hint:"先看提示", worked:"完整示例",
};
export function labelChoices(values,zh) {
  return options.map(([key,[,list]])=>zh ? chinese[values[key]] : list[values[key]]).filter(Boolean).join(" · ");
}
export const options = Object.entries(fields);
export const channelName = "camus-teaching-change";
