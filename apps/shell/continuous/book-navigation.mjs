// The native reader renders every chapter in one client component. The
// supported Next history integration updates usePathname and the scoped route
// snapshot without re-fetching unrelated parallel routes on each page turn.
const chapter = /^\/learning\/books\/([a-zA-Z0-9_-]+)\/pages\/([a-zA-Z0-9_-]+)$/;

export function moveWithinBook(href, target = window) {
  const from = new URL(target.location.href);
  const to = new URL(href, from);
  const before = chapter.exec(from.pathname), after = chapter.exec(to.pathname);
  if (!before || !after || before[1] !== after[1] || before[2] === after[2]) return false;
  if (to.origin !== from.origin || to.username || to.password || from.hash || to.hash) return false;
  if (from.search !== to.search || [...to.searchParams.keys()].some(k => k !== 'dt_workspace')
      || to.searchParams.getAll('dt_workspace').length > 1) return false;
  target.history.pushState(null, '', to.pathname + to.search);
  return true;
}
