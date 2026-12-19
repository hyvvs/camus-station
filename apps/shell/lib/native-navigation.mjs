import { TUTOR_DESTINATIONS, CLASSROOM_DESTINATIONS } from "./navigation.mjs";

// Only shared chrome calls this adapter. Native content keeps its original links,
// handlers and permission checks; another engine/origin uses the normal SSO link.
export function nativeNavigationHref(engine, href, origins, currentHref) {
  const destinations = engine === "tutor" ? TUTOR_DESTINATIONS : engine === "classroom" ? CLASSROOM_DESTINATIONS : null;
  if (!destinations || typeof href !== "string" || href.startsWith("#")) return null;
  const scoped = path => {
    if (engine !== "tutor") return path;
    const current = new URL(currentHref), target = new URL(path, current);
    const workspace = current.searchParams.get("dt_workspace") ?? current.searchParams.get("workspace");
    if (workspace !== null && !target.searchParams.has("dt_workspace") && !target.searchParams.has("workspace")) target.searchParams.set("dt_workspace", workspace);
    return target.pathname + target.search + target.hash;
  };
  let target;
  try { target = new URL(href, currentHref); } catch { return null; }
  if (target.username || target.password) return null;
  // The global Settings landing redirects back to this same native General page.
  if (engine === "tutor" && target.origin === origins.shell && target.pathname === "/settings" && !target.search && !target.hash) return scoped("/settings/general");
  if (target.origin !== origins[engine]) return null;
  if (target.pathname === "/gateway/auth/sso/start") {
    if (target.hash || [...target.searchParams.keys()].some(key => !["target", "dest"].includes(key)) ||
        target.searchParams.getAll("target").length !== 1 || target.searchParams.getAll("dest").length !== 1 ||
        target.searchParams.get("target") !== engine) return null;
    const destination = target.searchParams.get("dest");
    return Object.hasOwn(destinations, destination) ? scoped(destinations[destination]) : null;
  }
  const paths = new Set(Object.values(destinations).map(path => path.split("#")[0]));
  if (engine === "tutor") paths.add("/settings/general");
  return paths.has(target.pathname) ? scoped(target.pathname + target.search + target.hash) : null;
}

// Match path boundaries, so unknown routes never masquerade as Chat.
const tutorSections = [
  ["/settings", "settings", "Settings"], ["/chat", "chat", "Chat"],
  ["/learning/reading", "library", "Immersive reading"], ["/learning/books", "library", "Books"],
  ["/learning/practice", "library", "Practice"], ["/learning/mastery", "library", "Mastery"],
  ["/learning/watching", "library", "Video learning"], ["/learning/new", "library", "New course"],
  ["/learning", "library", "Library"], ["/co-writer", "library", "Learning notebook"],
  ["/knowledge-bases", "library", "Knowledge"], ["/space/skills", "skills", "Skills"],
  ["/space/chat-history", "chat", "Chat history"], ["/space/favorites", "library", "Favorites"],
  ["/space/journal", "library", "Learning journal"], ["/space", "library", "Learning space"],
  ["/memory", "library", "Memory"], ["/kanban", "library", "Study plan"],
  ["/calendar", "library", "Calendar"], ["/partners/groups", "chat", "Partner groups"], ["/partners", "chat", "Partners"],
  ["/notebooks", "library", "Notebooks"], ["/profile", "settings", "Profile"],
  ["/session-handoff", null, "Session handoff"], ["/handoff", null, "Device sign-in"],
  ["/login", null, "Sign in"], ["/register", null, "Registration"], ["/avatar-preview", null, "Avatar"],
  ["/agents", "chat", "Agents"], ["/personalization", "settings", "Personalization"],
  ["/admin", "settings", "Administration"], ["/whisper", "chat", "Whisper"],
];
export function nativeRoute(engine, pathname, classroomSettings = false) {
  if (engine === "classroom") return { active: classroomSettings ? "settings" : "classroom", title: classroomSettings ? "Settings" : "Classroom" };
  const row = tutorSections.find(([prefix]) => pathname === prefix || pathname.startsWith(prefix + "/"));
  return row ? { active: row[1], title: row[2] } : { active: null, title: "Workspace" };
}
