// Private paired Classroom server. The browser's roster is only a hint.
// Check every referenced saved course before starting an unrestricted agent.
import { getServerPersistenceProvider } from '@/lib/persistence/server-provider';
import { apiError } from '@/lib/server/api-response';
import type { StatelessChatRequest } from '@/lib/types/chat';

const guided = (id: unknown) => id === 'camus-guide' || id === 'camus-reader';
const passageScene = (id: unknown) => typeof id === 'string' && id.startsWith('scene-camus-passage-');

export function hasPassageContext(input: StatelessChatRequest) {
  const {stage, scenes, currentSceneId, outlines} = input.storeState;
  return !!(stage?.agentIds?.some(guided) || stage?.generatedAgentConfigs?.some(a=>guided(a.id)) ||
    input.config.agentIds?.some(guided) || input.config.agentConfigs?.some(a=>guided(a.id)) ||
    guided(input.config.triggerAgentId) || passageScene(currentSceneId) ||
    input.storeState.quizResults && passageScene(input.storeState.quizResults.sceneId) ||
    scenes?.some(scene=>passageScene(scene?.id)) ||
    outlines?.some(o=>o?.id?.startsWith('camus-passage-')));
}

export async function savedPassage(owner: string, ids: (string|undefined|null)[]) {
  const stages = [...new Set(ids.filter((id): id is string=>typeof id === 'string' && !!id))];
  if (!stages.length || !process.env.DATABASE_URL?.trim()) return false;
  const {pool} = await getServerPersistenceProvider(process.env.DATABASE_URL);
  // A deployment may have ordinary stages before the first planner starts.
  // Read only a boolean. Neither the grant nor scene data goes to a client.
  const provisioned = await pool.query("SELECT to_regclass('generation_runs')::text AS present");
  const history = provisioned.rows[0]?.present ? `OR EXISTS (
     SELECT 1 FROM generation_runs r WHERE r.stage_id=m.stage_id
       AND r.host_attributes ? 'camusSource')` : '';
  const result = await pool.query(`
    SELECT 1 FROM stage_meta m JOIN document_stages s ON s.id=m.stage_id
     WHERE m.owner_id=$1 AND m.stage_id=ANY($2::text[]) AND m.deleted_at IS NULL
       AND ((s.data->'agentIds') ?| array['camus-guide','camus-reader']
         OR EXISTS (SELECT 1 FROM document_scenes c WHERE c.stage_id=m.stage_id
                      AND c.id LIKE 'scene-camus-passage-%')
         ${history})
     LIMIT 1`, [owner, stages]);
  return result.rows.length > 0;
}

export async function passageAdmission(owner: string, ids: (string|undefined|null)[],
                                       input?: StatelessChatRequest) {
  try {
    if ((input && hasPassageContext(input)) || await savedPassage(owner, ids)) {
      return apiError('INVALID_REQUEST', 409,
        'Open this passage in Camus Station and ask the Guide or Reader.');
    }
    return null;
  } catch {
    return apiError('INVALID_REQUEST', 503, 'Camus could not check this course. Try again shortly.');
  }
}
