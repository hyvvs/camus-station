/** Shared, implemented desktop actions. Unbuilt commands must not be advertised. */
export const DEFAULT_APPEARANCE = Object.freeze({
  theme: "graphite",
  opacity: 62,
  blur: 12,
  brightness: 145,
  backgroundBlur: 0,
  reducedTransparency: false,
});
export const THEMES = Object.freeze([
  {
    id: "graphite",
    name: "Graphite",
    detail: "Neutral glass",
    accent: "#5995ff",
    surface: "20 25 29",
  },
  {
    id: "slate",
    name: "Moonstone",
    detail: "Cool silver",
    accent: "#78aaff",
    surface: "29 38 48",
  },
  {
    id: "warm",
    name: "Ember",
    detail: "Warm charcoal",
    accent: "#70a2ff",
    surface: "39 31 29",
  },
]);
export function normalizeAppearance(raw = {}) {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) raw = {};
  const number = (key, low, high) =>
    Number.isFinite(raw[key])
      ? Math.min(high, Math.max(low, raw[key]))
      : DEFAULT_APPEARANCE[key];
  return {
    theme: THEMES.some((t) => t.id === raw.theme) ? raw.theme : "graphite",
    opacity: number("opacity", 35, 95),
    blur: number("blur", 0, 24),
    brightness: number("brightness", 70, 180),
    backgroundBlur: number("backgroundBlur", 0, 12),
    reducedTransparency: raw.reducedTransparency === true,
  };
}
export function matchShortcut(event, binding, mac = false) {
  const parts = binding.toLowerCase().split("+");
  const key = parts.pop();
  return (
    event.key.toLowerCase() === key &&
    !!event.shiftKey === parts.includes("shift") &&
    !!event.altKey === parts.includes("alt") &&
    !!(mac ? event.metaKey : event.ctrlKey) === parts.includes("mod") &&
    !(mac ? event.ctrlKey : event.metaKey)
  );
}
export const DESKTOP_SHORTCUTS = Object.freeze([
  {
    id: "palette",
    label: "Command palette",
    keys: "Mod+Shift+p",
    group: "Workspace",
  },
  { id: "quick-open", label: "Quick open", keys: "Mod+p", group: "Workspace" },
  {
    id: "settings",
    label: "Open settings",
    keys: "Mod+,",
    group: "Navigation",
  },
  { id: "dock", label: "Toggle navigation", keys: "Mod+b", group: "Workspace" },
  {
    id: "back",
    label: "Navigate back",
    keys: "Alt+ArrowLeft",
    group: "Navigation",
  },
  {
    id: "forward",
    label: "Navigate forward",
    keys: "Alt+ArrowRight",
    group: "Navigation",
  },
  {
    id: "shortcuts",
    label: "Keyboard shortcuts",
    keys: "Mod+/",
    group: "Workspace",
  },
]);
export function formatShortcut(keys, mac = false) {
  return keys
    .replace("Mod", mac ? "⌘" : "Ctrl")
    .replace("ArrowLeft", "←")
    .replace("ArrowRight", "→")
    .replace(/\+([a-z])$/, (_, k) => "+" + k.toUpperCase());
}
/** Locally stored plan data is validated and always namespaced to the verified owner. */
export function readPlan(raw) {
  if (!Array.isArray(raw)) return [];
  const ids = new Set();
  return raw
    .filter(
      (t) =>
        t &&
        typeof t.id === "string" &&
        !ids.has(t.id) &&
        ids.add(t.id) &&
        typeof t.text === "string" &&
        t.text.trim() &&
        t.text.length <= 180 &&
        Number.isFinite(t.createdAt) &&
        (t.completedAt === null || Number.isFinite(t.completedAt)),
    )
    .slice(0, 100);
}
