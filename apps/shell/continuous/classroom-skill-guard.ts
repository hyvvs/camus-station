import type { LoadedSkill } from './server/agent-runtime/skills';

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
