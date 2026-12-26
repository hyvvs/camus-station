import type { LoadedSkill } from './server/agent-runtime/skills';

type CourseReference = { stageId: string };
type ReferencedMessage = {
  courseRefs?: readonly CourseReference[];
  elementRefs?: readonly CourseReference[];
};

// A replacement worker restores the reference history from the native log.
// A queued steer cannot change the permissions of an earlier model call.
export function guardSessionSources(
  owner: string,
  stageId: string | null | undefined,
  restricted: (owner: string, ids: string[]) => Promise<boolean>,
) {
  const firstUse = new Map<string, number>();
  if (stageId) firstUse.set(stageId, 0);
  function remember(seq: number, message: ReferencedMessage) {
    for (const {stageId: id} of [...(message.courseRefs ?? []), ...(message.elementRefs ?? [])]) {
      if (id) firstUse.set(id, Math.min(seq, firstUse.get(id) ?? seq));
    }
  }
  async function check(through: number) {
    const ids = [...firstUse].filter(([, seq]) => seq <= through).map(([id]) => id);
    if (!ids.length) return;
    let blocked: boolean;
    try {
      blocked = await restricted(owner, ids);
    } catch {
      throw new Error('Camus could not verify the course. Try again shortly.');
    }
    if (blocked) throw new Error('Open this passage in Camus Station and ask the Guide or Reader.');
  }
  return {remember, check};
}

// One lease, one owner. Only track the personal instructions this run
// actually consumed. A new copy with the same handle is a different skill.
export function guardPersonalSkills(
  read: () => Promise<LoadedSkill[]>,
  record?: (skills: LoadedSkill[]) => Promise<void>,
) {
  const pinned = new Map<string, LoadedSkill>();
  function track(skill?: LoadedSkill | null) {
    if (skill?.source === 'user' && !pinned.has(skill.id)) pinned.set(skill.id, { ...skill });
  }
  async function check() {
    if (!pinned.size) return;
    const live = await read();
    for (const [id, skill] of pinned) {
      const match = live.filter(row => row.id === id && row.source === 'user');
      if (match.length !== 1 || match[0].name !== skill.name ||
          match[0].description !== skill.description || match[0].title !== skill.title ||
          match[0].content !== skill.content || match[0].filePath !== skill.filePath ||
          match[0].virtualFileContent !== skill.virtualFileContent) {
        throw new Error('A personal skill changed. Review it in Skills before continuing.');
      }
    }
    await record?.([...pinned.values()]);
  }
  return { track, check };
}
