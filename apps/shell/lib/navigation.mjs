/**
 * Concrete pages inspected at the pinned source tags. A classroom deep link
 * requires a real classroom id, so this shell must never synthesize one.
 */
export const navigation = Object.freeze([
  {
    id: 'tutor',
    heading: 'Tutor workspace',
    app: 'deeptutor',
    description: 'DeepTutor v1.7.4 • separate upstream session',
    entries: [
      { label: 'Chat', path: '/chat', summary: 'Start or resume tutor conversations' },
      { label: 'Learning', path: '/learning', summary: 'Learning hub and courses' },
      { label: 'Immersive Reading', path: '/learning/reading', summary: 'Read and annotate materials' },
      { label: 'Books', path: '/learning/books', summary: 'Living books and authoring' },
      { label: 'Practice', path: '/learning/practice', summary: 'Questions and review' },
      { label: 'Knowledge', path: '/knowledge-bases', summary: 'Knowledge sources and indexes' },
      { label: 'Learning notebook', path: '/co-writer', summary: 'Notes and writing' },
      { label: 'Memory', path: '/memory', summary: 'Memory and learning history' },
      { label: 'Task board', path: '/kanban', summary: 'Study tasks' },
      { label: 'Settings', path: '/settings', summary: 'Configure DeepTutor in its own app' },
    ],
  },
  {
    id: 'classroom',
    heading: 'Classroom workspace',
    app: 'openmaic',
    description: 'OpenMAIC v1.5.0 • separate upstream session',
    entries: [
      { label: 'Classroom home', path: '/', summary: 'Open the real lesson and course entry' },
      {
        label: 'Workspace',
        path: '/workspace',
        summary: 'Optional workbench; may redirect to home unless both flags are enabled',
      },
    ],
  },
]);

export function linkFor(origin, path) {
  if (!path.startsWith('/') || path.startsWith('//') || path.includes('\\')) {
    throw new Error('Navigation paths must be root-relative and trusted');
  }
  return new URL(path, origin + '/').href;
}

export function tutorLink(config, destination = 'home') {
  const paths = { home: '/', chat: '/chat', settings: '/settings', learning: '/learning',
    reading: '/learning/reading', books: '/learning/books', practice: '/learning/practice',
    knowledge: '/knowledge-bases', notebook: '/co-writer', memory: '/memory', tasks: '/kanban' };
  if (!(destination in paths)) throw new Error('Unknown tutor destination');
  return config.skillsGatewayEndpoint ?
    linkFor(config.deeptutor, '/gateway/auth/sso/start?target=tutor&dest=' + destination) :
    linkFor(config.deeptutor, paths[destination]);
}

export function classroomLink(config, destination = 'home') {
  const paths = { home: '/', workspace: '/workspace' };
  if (!(destination in paths)) throw new Error('Unknown classroom destination');
  return config.skillsGatewayEndpoint ?
    linkFor(config.openmaic, '/gateway/auth/sso/start?target=classroom&dest=' + destination) :
    linkFor(config.openmaic, paths[destination]);
}
