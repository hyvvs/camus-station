// Classroom's host extension points. Keep the original runner, leases,
// checkpoint store and scene validation. Only reviewed runs select this host.
import { AsyncLocalStorage } from 'node:async_hooks';
import { buildNativeSpotlightTool } from '@/lib/chat/pi/tools/native-spotlight';
import type { RunStepServices } from '@/lib/server/generation/run/services';
import type { GenerationRunHooks } from '@/lib/server/generation-run-hooks';
import type { Scene } from '@/lib/types/stage';
import type { SceneOutline } from '@/lib/types/generation';

type Lease = { ticket: string; owner: string; run: string };
type Chapter = { outline: SceneOutline; content: Scene['content'] };
type Plan = { title: string; chapters: Chapter[] };
type Read = (lease: Lease, step: string) => Promise<Plan>;

class SourceChanged extends Error {
  constructor() { super('Review the selected passage again in Camus.'); }
}

async function gateway(lease: Lease, step: string): Promise<Plan> {
  const response = await fetch('http://gateway:8000/internal/study/course', {
    method: 'POST', redirect: 'error', cache: 'no-store',
    headers: {'Content-Type':'application/json'},
    body: JSON.stringify({...lease, step}), signal: AbortSignal.timeout(30000),
  });
  if (!response.ok) throw new SourceChanged();
  return await response.json() as Plan;
}

export function sourceHost(stock: RunStepServices, read: Read = gateway) {
  const current = new AsyncLocalStorage<Lease | undefined>();
  const stop = (): never => { throw new SourceChanged(); };
  async function check(lease: Lease, step: string) {
    try { return await read(lease, step); } catch { return stop(); }
  }
  async function plan(owner: string, step: string) {
    const lease = current.getStore();
    if (!lease || lease.owner !== owner) return stop();
    return check(lease, step);
  }
  async function chapter(owner: string, item: SceneOutline, step: string) {
    const { chapters } = await plan(owner, step);
    const match = chapters[item.order - 1];
    if (!match || match.outline.id !== item.id || match.outline.type !== item.type ||
        match.outline.title !== item.title) return stop();
    return match;
  }
  const bounded: Partial<RunStepServices> = {
    parallelSceneConcurrency: () => 1,
    async mediaConnections() { return {image:{status:'off'},video:{status:'off'}}; },
    async research(owner) { await plan(owner, 'research'); return null; },
    async outline(owner, _input, ctx) {
      const { title, chapters } = await plan(owner, 'outline');
      const outlines = chapters.map(c => c.outline);
      outlines.forEach((data,index) => ctx.emit?.({type:'outline',data,index}));
      return {outlines,courseTitle:title,languageDirective:'Preserve the original text.',taskEngineMode:false};
    },
    async agentProfiles(owner) {
      await plan(owner, 'agents');
      return [
        {id:'camus-guide',name:'Guide',role:'teacher',priority:10,color:'#3157a1',
          avatar:'/avatars/teacher.png',persona:'Ask for the missing words in the selected passage.'},
        {id:'camus-reader',name:'Reader',role:'student',priority:5,color:'#287361',
          avatar:'/avatars/curious.png',persona:'Locate the exact wording in the selected passage.'},
      ];
    },
    async sceneContent(owner, input) {
      const item = await chapter(owner,input.outline,'content');
      // These are already native, sanitized content objects. Do not feed
      // checkpointed text, speeches, names or revised outline data to an LLM.
      return {content:item.content as never, effectiveOutline:item.outline};
    },
    async sceneActions(owner, input, ctx) {
      ctx.signal?.throwIfAborted();
      const {outline,content} = await chapter(owner,input.outline,'actions');
      ctx.signal?.throwIfAborted();
      const id = 'scene-' + outline.id;
      const base = {id,outlineId:outline.id,stageId:input.stageId,order:outline.order,
        title:outline.title,createdAt:Date.now(),updatedAt:Date.now()};
      if (content.type === 'slide') {
        const elementId = 'passage-' + outline.order;
        if (!content.canvas.elements.some(e => e.id === elementId)) return stop();
        const guide = input.agents?.find(agent => agent.id === 'camus-guide');
        if (!guide || guide.role !== 'teacher' || !guide.persona) return stop();
        const actions: {id:string;type:'spotlight';elementId:string}[] = [];
        const tool = buildNativeSpotlightTool({
          agent:{...guide,persona:guide.persona,role:'teacher',avatar:'/avatars/teacher.png',color:'#3157a1',priority:10,
            allowedActions:['spotlight'],isDefault:false,createdAt:new Date(),updatedAt:new Date()},
          messageId:id,authorizedElementIds:new Set([elementId]),
          async send(event) {
            if (ctx.signal?.aborted || event.type!=='action' || event.data.actionName!=='spotlight' ||
                event.data.agentId!==guide.id || event.data.params.elementId!==elementId) return stop();
            actions.push({id:'focus-'+outline.id,type:'spotlight',elementId});
          },
        });
        await tool.execute(id,{elementId},ctx.signal);
        if (actions.length!==1) return stop();
        return {scene:{...base,type:content.type,content,actions},previousSpeeches:[]};
      }
      if (content.type !== 'quiz') return stop();
      return {scene:{...base,type:content.type,content,actions:[]},previousSpeeches:[]};
    },
    async narrationTarget(owner) { await plan(owner,'narration'); return null; },
  };

  const hooks: GenerationRunHooks = {
    name: 'camus-source-course',
    async authorizeStart({ownerId, request, runId, input}) {
      const ticket = request.headers.get('x-camus-course');
      if (ticket === null) return {allow:true};
      const refused = {allow:false as const,status:409,code:'SOURCE_CHANGED',message:'Review this course again.'};
      if (!/^[a-f0-9]{64}$/.test(ticket) || input.materialIds.length || input.learnerProfile ||
          input.requirement !== 'Camus passage study' || input.interactive || input.voice ||
          input.taskEngine || input.outlineReview !== 'auto' || input.agents.mode !== 'auto') return refused;
      try {
        await check({ticket,owner:ownerId,run:runId},'start');
        return {allow:true,attributes:{camusSource:ticket}};
      } catch { return refused; }
    },
    async wrapExecution(context, execute) {
      if (context.kind !== 'generation-run' || context.attributes.camusSource === undefined)
        return current.run(undefined, execute);
      if (context.currentOwnerId !== context.ownerId) return stop();
      const lease = {ticket:context.attributes.camusSource,owner:context.ownerId,run:context.runId};
      await check(lease,'claim');
      return current.run(lease, execute);
    },
    classifyFailure(error) {
      if (error instanceof SourceChanged) return {errorCode:'SOURCE_CHANGED',retryable:false,statusCode:409};
    },
  };
  // No global mutation of service functions. An added native service defaults
  // to denied within a restricted run, even after an engine upgrade.
  const services = new Proxy(stock, {
    get(target,key: keyof RunStepServices) {
      if (!current.getStore()) return target[key];
      return Object.hasOwn(bounded,key) ? bounded[key] : stop;
    },
  });
  return {services, hooks};
}
