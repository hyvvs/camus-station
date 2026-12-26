// Home is a projection of native list results. Do not copy document bodies,
// message previews, model data or credentials into the dashboard or storage.
const text = value => typeof value === "string" ? value.trim() : "";
const count = value => Number.isSafeInteger(value) && value >= 0 ? value : null;
const unit = (n, name) => count(n) === null ? "" : n + " " + name + (n === 1 ? "" : "s");
function stamp(value) {
  const n = typeof value === "number" ? value : Date.parse(value);
  return Number.isFinite(n) && n > 0 && n < 8.64e15 ? (n < 1e11 ? n * 1000 : n) : 0;
}
function segment(id) {
  return typeof id === "string" && id.length <= 512 && id.trim() && !/[\\/\u0000-\u001f]/.test(id) &&
    id !== "." && id !== ".." ? encodeURIComponent(id) : null;
}

export const catalogs = {
  books: ["Books", "/books", "books"],
  reading: ["Reading", "/reading/workspaces", "workspaces"],
  notes: ["Notebooks", "/notebooks", "notebooks"],
  knowledge: ["Knowledge", "/knowledge-bases", null],
  chats: ["Chat", "/sessions?limit=32", "sessions"],
  lessons: ["Classroom", "/api/stages", "stages"],
  skills: ["Skill chats", "/gateway/skill-chats", "chats"],
};

export function catalogUrl(key, scope) {
  const path = catalogs[key][1];
  if (key === "skills" || key === "lessons") return path;
  if (typeof scope !== "string") throw new Error("Missing workspace");
  return "/native/tutor/api" + path + (path.includes("?") ? "&" : "?") +
    "dt_workspace=" + encodeURIComponent(scope);
}

// Match the native knowledgeBaseRef route. A private legacy catalogue may
// list user:kb: or admin:kb: IDs while creation returns an account:kb: ID.
function knowledgeRef(source) {
  const id = text(source.id);
  if (source.assigned || id.startsWith("account:kb:") || id.startsWith("workspace:")) return id;
  return text(source.name);
}

export function projectCatalog(key, body, scope) {
  const field = catalogs[key][2];
  const items = field ? body?.[field] : body;
  if (!Array.isArray(items)) throw new Error("Incomplete list");
  const inScope = href => href + "?dt_workspace=" + encodeURIComponent(scope);
  const rows = [];
  for (const source of items) {
    if (!source || typeof source !== "object") continue;
    const id = segment(key === "reading" ? source.workspace_id :
      key === "skills" ? source.chatId : key === "knowledge" ? knowledgeRef(source) :
      source.id ?? source.session_id);
    if (!id) continue;
    const rawTitle = text(source.title) || text(source.name);
    // Title of the shipped guide only. Preserve user titles and original files.
    const title = key === "lessons" && /^stage-guide-[0-9a-f]{16}$/.test(id) &&
      rawTitle === "OpenMAIC in 5 Minutes" ? "Classroom in 5 minutes" : rawTitle;
    const updated = stamp(source.updated_at ?? source.updatedAt ?? source.created_at ?? source.createdAt);
    const add = (kind, href, detail, attrs = {}) => rows.push({
      key: key + "/" + id, group:key, id, kind, href, title: title || kind, updated, detail, ...attrs,
    });
    if (key === "books") {
      const reading = source.reading || {};
      const page = segment(reading.current_page_id);
      const total = count(reading.total_pages ?? source.page_count);
      const visited = count(reading.visited_pages);
      const progress = total && visited !== null ? Math.min(100, Math.round(100 * visited / total)) : null;
      const href = "/learning/books/" + id + (page ? "/pages/" + page : "");
      add("Book", inScope(href), total && visited ? Math.min(total,visited) + " of " + total + " pages visited" :
        total ? unit(total, "page") : "", {progress, resume:!!page});
    } else if (key === "reading") {
      add("Reading collection", inScope("/learning/reading/" + id),
        unit(source.tabs?.length,"file"), {resume:!!source.active_material_id});
    } else if (key === "notes") {
      add("Notebook", inScope("/notebooks/" + id), source.unreadable ? "Needs attention" : source.record_count ? unit(source.record_count,"note") : "");
    } else if (key === "knowledge") {
      add("Knowledge base", inScope("/knowledge-bases/" + id), source.available === false ? "Check sources" : "Browse sources");
    } else if (key === "lessons") {
      add("Classroom", "/classroom/" + id, source.sceneCount === 0 ? "Draft lesson" : unit(source.sceneCount, "scene"));
    } else if (key === "chats") {
      const own = source.content_workspace_id ?? source.preferences?.workspace_id;
      if (typeof own === "string" && own !== scope) continue;
      const live = ["running","waiting_input","queued"].includes(source.status);
      if (!live && (source.message_count === 0 || (!title && !source.message_count))) continue;
      add("Chat", inScope("/chat/" + id), live ? (source.status === "waiting_input" ? "Waiting for you" :
        source.status === "queued" ? "Queued" : "In progress") : unit(source.message_count,"message"), {title:title || "Untitled chat"});
    } else if (key === "skills") {
      add("Skill chat", "/skill-chat?id=" + id, "Open conversation",
        {session:segment(source.nativeSessionId),title:title || "Socratic tutor"});
    }
  }
  return rows;
}

// The last visit only changes ordering. Authorization and links always come
// from this workspace's fresh lists, even after a Back navigation or deletion.
export function studyLists(data, lastPath, hosted) {
  const materials = ["books","reading","notes","knowledge"].flatMap(key => data[key] || []);
  const sessions = [...(data.chats || []), ...(data.lessons || [])];
  const linked = new Set((data.skills || []).map(x => x.session).filter(Boolean));
  const skillChats = (data.skills || []).map(item => {
    const native = sessions.find(row=>row.group==="chats" && row.id===item.session);
    return native ? {...native,kind:"Skill chat"} : item;
  });
  // Account-wide legacy bindings lack reliable workspace information. Their
  // full list is still available via Skill chats, including unstarted ones.
  if (!hosted) sessions.push(...(data.skills || []));
  const recent = (a,b) => b.updated - a.updated;
  const visited = item => {
    const path = item.href.split("?")[0];
    return !!lastPath && (lastPath === path ||
      (item.group === "books" && lastPath.startsWith("/learning/books/" + item.id + "/pages/")) ||
      (item.group === "reading" && lastPath.startsWith(path + "/sessions/")));
  };
  const lastFirst = (a,b) => Number(visited(b)) - Number(visited(a));
  materials.sort((a,b) => lastFirst(a,b) || Number(!!b.resume) - Number(!!a.resume) || recent(a,b));
  sessions.sort((a,b) => lastFirst(a,b) || recent(a,b));
  return {materials, skillChats, sessions:sessions.map(row => row.group === "chats" && linked.has(row.id)
    ? {...row,kind:"Skill chat"} : row)};
}
