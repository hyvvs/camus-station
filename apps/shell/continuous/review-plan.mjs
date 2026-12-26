import { readPlan } from "../lib/desktop.mjs";

// Use the exact Home plan contract. A failed parse, filtered row or
// conflicting write must not become an opportunity to "repair" the plan.
export function addReviewTask(storage, owner, source, text, now=Date.now()) {
  if (!owner || !/^[a-f0-9]{64}$/.test(source) || !text?.trim() || text.length>180) return "blocked";
  const key="merge-kit.home-plan.v1:"+owner;
  const snapshot=storage.getItem(key);
  const raw=snapshot===null ? [] : JSON.parse(snapshot);
  const tasks=readPlan(raw);
  if (!Array.isArray(raw) || tasks.length!==raw.length) return "blocked";
  const prefix="review-"+source+"-";
  if (tasks.some(row=>row.completedAt===null && (row.id.startsWith(prefix) ||
      (!row.id.startsWith("review-") && row.text.trim().toLowerCase()===text.trim().toLowerCase())))) return "exists";
  if (tasks.length>=100) return "full";
  const next=JSON.stringify([...tasks,{id:prefix+crypto.randomUUID(),text,createdAt:now,completedAt:null}]);
  if (storage.getItem(key)!==snapshot) return "blocked";
  storage.setItem(key,next);
  return "added";
}
