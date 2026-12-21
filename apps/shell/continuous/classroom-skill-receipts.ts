import { createHash } from 'node:crypto';
import { mkdir, readFile, readdir, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import type { LoadedSkill } from './server/agent-runtime/skills';

function hash(...values: unknown[]) {
  return createHash('sha256').update(JSON.stringify(values)).digest('hex');
}

function fingerprint(skill: LoadedSkill) {
  return hash(skill.id, skill.name, skill.title, skill.description, skill.content,
    skill.filePath, skill.virtualFileContent);
}

const changed = 'A personal skill changed. Review it in Skills before continuing.';

// Attempts change on takeover. The durable user message stays the same.
// Only opaque hashes live in the private Classroom volume, outside public/.
export function skillReceipts(owner: string, session: string, sequence: () => number) {
  const directory = () => join(process.cwd(), 'data', '.camus-skill-jobs', hash(owner, session, sequence()));
  return {
    async restore(available: LoadedSkill[]) {
      const dir = directory();
      let keys: string[];
      try {
        keys = await readdir(dir);
      } catch (error) {
        if ((error as NodeJS.ErrnoException).code === 'ENOENT') return [];
        throw error;
      }
      const restored: LoadedSkill[] = [];
      for (const key of keys) {
        const matches = available.filter(skill => skill.source === 'user' && hash(skill.id) === key);
        if (matches.length !== 1 || await readFile(join(dir, key), 'utf8') !== fingerprint(matches[0])) {
          throw new Error(changed);
        }
        restored.push(matches[0]);
      }
      return restored;
    },
    async record(skills: LoadedSkill[]) {
      if (!skills.length) return;
      const dir = directory();
      await mkdir(dir, {recursive: true, mode: 0o700});
      for (const skill of skills) {
        const path = join(dir, hash(skill.id));
        const digest = fingerprint(skill);
        try {
          await writeFile(path, digest, {flag: 'wx', mode: 0o600});
        } catch (error) {
          if ((error as NodeJS.ErrnoException).code !== 'EEXIST') throw error;
          if (await readFile(path, 'utf8') !== digest) throw new Error(changed);
        }
      }
    },
  };
}
