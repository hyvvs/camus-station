import {gatewayPost} from "../lib/gateway.mjs";

// Called only at the native send site. Ordinary sessions still use the
// upstream request and its original stream, settings, uploads and callbacks.
export function courseDiscussion(input, signal, post=gatewayPost) {
  const {stage,scenes}=input.storeState || {};
  const guarded = id=>id==="camus-guide" || id==="camus-reader";
  if (!stage?.agentIds?.some(guarded) && !stage?.generatedAgentConfigs?.some(a=>guarded(a.id)) &&
      !scenes?.some(scene=>scene.id?.startsWith("scene-camus-passage-"))) return null;
  const requested=input.config?.agentIds || [];
  // New Q&A sessions can still carry the stock teacher placeholder.
  const agents=requested.length && requested.every(id=>id==="default-1") ?
    stage?.agentIds?.filter(guarded) : requested;
  const last=input.messages?.at(-1);
  const topic=input.messages?.length===0 && input.config?.sessionType==="discussion" &&
    typeof input.config.discussionTopic==="string" ? input.config.discussionTopic : "";
  if (!stage?.id || !agents?.length || !agents.every(guarded) || input.elementReference ||
      (!topic && (last?.role!=="user" || !last.parts?.length || last.parts.some(p=>p.type!=="text"))))
    throw Error("Ask the Guide or Reader a text question about this passage.");
  const question=(topic || last.parts.map(part=>part.text).join("\n")).trim();
  if (!question || Array.from(question).length>1000)
    throw Error("Use a question of 1 to 1,000 characters for this passage.");
  return post("/study-context/materials/course/discuss",{stage:stage.id,agents,question},true,signal);
}
