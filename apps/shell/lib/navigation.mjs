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

export const TUTOR_DESTINATIONS = Object.freeze( { home: '/', chat: '/chat', settings: '/settings', learning: '/learning',
    reading: '/learning/reading', books: '/learning/books', practice: '/learning/practice',
    knowledge: '/knowledge-bases', notebook: '/co-writer', memory: '/memory', tasks: '/kanban', providers: '/settings/connections', tools: '/settings/tools', 'workspace-settings': '/settings/workspace', 'auth-settings': '/settings/network' });

export const CLASSROOM_DESTINATIONS = Object.freeze( { home: '/', workspace: '/workspace', models: '/#models' });

export function tutorLink(config, destination = 'home') {
  const paths = TUTOR_DESTINATIONS;
  if (!Object.hasOwn(paths, destination)) throw new Error('Unknown tutor destination');
  if (config.continuousFrontend) return destination === "settings" ? "/settings/general" : paths[destination];
  return config.skillsGatewayEndpoint ?
    linkFor(config.deeptutor, '/gateway/auth/sso/start?target=tutor&dest=' + destination) :
    linkFor(config.deeptutor, paths[destination]);
}

export function classroomLink(config, destination = 'home') {
  const paths = CLASSROOM_DESTINATIONS;
  if (!Object.hasOwn(paths, destination)) throw new Error('Unknown classroom destination');
  if (config.continuousFrontend) return destination === "home" ? "/classroom" : destination === "models" ? "/classroom#models" : paths[destination];
  return config.skillsGatewayEndpoint ?
    linkFor(config.openmaic, '/gateway/auth/sso/start?target=classroom&dest=' + destination) :
    linkFor(config.openmaic, paths[destination]);
}

/** One desktop route map for the shell and both native host adapters. */
export function desktopNavigation(config, shell = "") {
  const links = {
    home: shell + "/", chat: tutorLink(config, "chat"), skills: shell + "/skills",
    classroom: classroomLink(config), library: tutorLink(config, "learning"),
    settings: shell + (config.continuousFrontend ? "/settings/general" : "/settings"), socratic: shell + "/skill-chat?start=socratic",
  };
  const destinations = { "/chat": "chat", "/learning": "learning", "/learning/reading": "reading",
    "/learning/books": "books", "/learning/practice": "practice", "/knowledge-bases": "knowledge",
    "/co-writer": "notebook", "/memory": "memory", "/kanban": "tasks", "/settings": "settings" };
  const tools = navigation.flatMap(section => section.entries.map(entry => ({ label: entry.label,
    href: section.app === "openmaic" ? classroomLink(config, entry.path === "/workspace" ? "workspace" : "home")
      : tutorLink(config, destinations[entry.path]) })));
  return { links, tools };
}
