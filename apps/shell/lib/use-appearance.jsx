"use client";
import { useEffect, useSyncExternalStore } from "react";
import { DEFAULT_APPEARANCE, normalizeAppearance } from "./desktop.mjs";
import { THEMES, resolveTheme, themeVariables, validateTheme } from "./themes.mjs";
import { gatewayGet, gatewayPost } from "./gateway.mjs";
const ANON = "merge-kit.desktop-anonymous.v2", CACHE = "merge-kit.desktop-paint.v2";
const initial = { appearance: DEFAULT_APPEARANCE, themes: [], backgrounds: [], backgroundLimits: null, ready: false, owner: null, status: "", previewTheme: null, previewBackground: null };
let snapshot = initial, loading = null, timer = null, pending = null, writing = null, revision = 0, started = false, failed = false, generation = 0;
const listeners = new Set();
const emit = patch => { if (Object.hasOwn(patch, "appearance")) generation++; snapshot = { ...snapshot, ...patch }; apply(); for (const fn of listeners) fn(); };
// Classic uses the original background by default. In Research an explicit
// request for the bundled image is remembered per device like the layout.
let builtIn;
export function requestBuiltin(value) {
  builtIn=value;
  try {localStorage.setItem("camus.builtin.v1",String(value));}catch{}
  apply();
}
function apply() {
  if (typeof document === "undefined") return;
  const result = themeVariables(snapshot.appearance, snapshot.themes, matchMedia("(prefers-color-scheme: dark)").matches, snapshot.previewTheme);
  const root = document.documentElement;
  for (const [name,value] of Object.entries(result.vars)) root.style.setProperty(name,value);
  if (snapshot.previewBackground) root.style.setProperty("--desktop-background", `url("${snapshot.previewBackground}")`);
  if(builtIn===undefined)try{builtIn=localStorage.getItem("camus.builtin.v1")==="true";}catch{}
  const background=snapshot.appearance.background;
  root.dataset.wallpaper = snapshot.previewBackground || (background==="default" ? builtIn : background!=="none") ? "image" : background;
  root.dataset.palette = snapshot.previewTheme ? "preview" : result.theme.id;
  root.dataset.themeMode = result.mode; root.dataset.desktopTheme = snapshot.appearance.theme;
  root.dataset.transparency = snapshot.appearance.reducedTransparency ? "reduced" : "full";
  root.style.colorScheme = "only " + result.mode;
  let scheme = document.querySelector('meta[name="color-scheme"]');
  if (!scheme) { scheme = document.createElement("meta"); scheme.name = "color-scheme"; document.head.prepend(scheme); }
  scheme.content = "only " + result.mode;
  root.classList.remove("theme-snow", "theme-glass"); root.classList.toggle("dark", result.mode === "dark");
  const editor = snapshot.appearance.editorTheme === "auto" ? (result.mode === "dark" ? "oneDark" : "oneLight") : snapshot.appearance.editorTheme;
  root.dataset.editorTheme = editor;
  window.dispatchEvent(new CustomEvent("merge-desktop:theme-applied", { detail: { theme: snapshot.appearance.theme, mode: result.mode, editorTheme: editor } }));
  try { localStorage.setItem(CACHE, JSON.stringify({ appearance: snapshot.appearance, theme: { ...result.theme, name: "Custom theme" } })); } catch {}
}
async function load(force = false) {
  if ((pending || writing) && !force) return;
  const observed = generation;
  try {
    const data = await gatewayGet("/desktop");
    if (generation !== observed || pending || writing || (snapshot.owner === data.ownerId && data.revision < revision)) return;
    revision = data.revision;
    emit({ appearance: normalizeAppearance(data.appearance || {}), themes: data.themes || [], backgrounds: data.backgrounds || [], backgroundLimits: data.backgroundLimits || null, owner: data.ownerId, ready: true, status: "Saved to your workspace" });
  } catch {
    if (!snapshot.ready) {
      let local = {};
      try { local = JSON.parse(localStorage.getItem(ANON) || "null") || { appearance: JSON.parse(localStorage.getItem("merge-kit.appearance.v1") || "{}") }; } catch {}
      emit({ appearance: normalizeAppearance(local.appearance || {}), themes: (local.themes || []).filter(t => { try { validateTheme(t); return /^custom-[a-f0-9]{32}$/.test(t.id); } catch { return false; } }), owner: null, ready: true, status: "Saved on this device. Sign in to sync." });
    } else emit({ status: "Workspace sync is unavailable. Your current appearance is still applied." });
  }
}
function start() {
  if (started) return loading;
  started = true; loading = load();
  window.addEventListener("focus", () => load());
  window.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") load(); });
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { apply(); for (const fn of listeners) fn(); });
  window.addEventListener("merge-desktop:theme-request", e => {
    const maps = e.detail?.source === "classroom" ? { light: "snow", dark: "graphite", system: "system" } : { snow: "snow", light: "cream", dark: "graphite", glass: "violet", system: "system" };
    if (maps[e.detail?.theme]) selectTheme(maps[e.detail.theme]);
  });
  // Shared navigation must not discard a debounced/in-flight appearance save.
  // Replay the click so the native unsaved-draft guard still owns leaving.
  let navigation = 0;
  document.addEventListener("click", async event => {
    if ((!pending && !writing) || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    const anchor = event.target.closest?.(".desktop a[href], [data-camus-settings-nav] a[href]");
    if (!anchor || anchor.target || anchor.hasAttribute("download") || !/^https?:/.test(anchor.href)) return;
    event.preventDefault(); event.stopImmediatePropagation();
    const request = ++navigation;
    if (await flush() && request === navigation && anchor.isConnected) anchor.click();
  }, true);
  window.addEventListener("beforeunload", event => {
    if (pending || writing) { event.preventDefault(); event.returnValue = ""; }
  });
  // Reconcile other open app windows without persisting a competing native theme.
  setInterval(() => { if (document.visibilityState === "visible") load(); }, 5000);
  return loading;
}
async function flush() {
  clearTimeout(timer);
  if (writing) { await writing; return failed ? false : flush(); }
  if (!pending) return true;
  const value = pending; pending = null; failed = false;
  writing = (async () => {
    try {
      const saved = await gatewayPost("/desktop/appearance", { revision, appearance: value }); revision = saved.revision;
      emit({ status: pending ? "Saving…" : "Saved to your workspace" });
    } catch (error) { pending = pending || value; failed = true; emit({ status: error.message + " Changes apply here but were not saved." }); }
  })();
  await writing; writing = null;
  return failed ? false : pending ? flush() : true;
}
function localSave() {
  try { localStorage.setItem(ANON, JSON.stringify({ appearance: snapshot.appearance, themes: snapshot.themes })); emit({ status: "Saved on this device. Sign in to sync." }); }
  catch { emit({ status: "Changes apply here but were not saved. This browser's storage is full." }); }
}
async function change(next) {
  if (!snapshot.ready) await (start() || loading);
  const value = normalizeAppearance({ ...snapshot.appearance, ...next });
  emit({ appearance: value });
  if (!snapshot.owner) { localSave(); return; }
  pending = value; emit({ status: "Saving…" }); clearTimeout(timer); timer = setTimeout(flush, 180);
}
async function selectTheme(id) {
  if (!snapshot.ready) await (start() || loading);
  const dark = matchMedia("(prefers-color-scheme: dark)").matches;
  const before = resolveTheme(snapshot.appearance.theme, snapshot.themes, dark), after = resolveTheme(id, snapshot.themes, dark);
  emit({ previewTheme: null });
  return change({ theme: id, tintColor: "", ...(before.mode !== after.mode ? { opacity: after.mode === "light" ? 88 : 58 } : {}) });
}
async function saveTheme(value, existing = null) {
  value = validateTheme(value); await flush();
  const record = snapshot.owner ? await gatewayPost("/desktop/themes", { theme: value, ...(existing ? { id: existing.id, revision: existing.revision } : {}) })
    : { ...value, id: existing?.id || "custom-" + crypto.randomUUID().replaceAll("-", ""), revision: (existing?.revision || 0)+1 };
  emit({ themes: [...snapshot.themes.filter(t => t.id !== record.id), record], previewTheme: null });
  await selectTheme(record.id); await flush(); if (!snapshot.owner) localSave(); return record;
}
async function deleteTheme(theme) {
  await flush();
  if (snapshot.owner) { const data = await gatewayPost("/desktop/themes/delete", { id: theme.id, revision: theme.revision }); revision = data.revision; emit({ ...data, appearance: normalizeAppearance(data.appearance || {}) }); }
  else { emit({ themes: snapshot.themes.filter(t => t.id !== theme.id) }); if (snapshot.appearance.theme === theme.id) await selectTheme("graphite"); localSave(); }
}
async function uploadBackground(file) {
  if (!snapshot.owner) throw new Error("Sign in to save a background to your workspace.");
  if (!await flush()) throw new Error(snapshot.status);
  const { csrfToken } = await gatewayGet("/auth/csrf");
  const response = await fetch("/gateway/desktop/backgrounds", { method: "POST", credentials: "same-origin", headers: { "X-CSRF-Token": csrfToken, "X-File-Name": encodeURIComponent(file.name), "Content-Type": file.type }, body: file });
  if (!response.ok) { const error = await response.json(); throw new Error(error.detail || "Could not save the background."); }
  const asset = await response.json(); emit({ backgrounds: [asset, ...snapshot.backgrounds], previewBackground: null });
  await change({ background: asset.id }); if (!await flush()) throw new Error(snapshot.status); return asset;
}
async function deleteBackground(id) {
  await flush(); const data = await gatewayPost("/desktop/backgrounds/delete", { id }); revision = data.revision; emit({ ...data, appearance: normalizeAppearance(data.appearance || {}) });
}
async function reload() { await writing; pending = null; failed = false; await load(true); }
const actions = { change, selectTheme, retry: flush, reload, saveTheme, deleteTheme, uploadBackground, deleteBackground,
  previewTheme: (theme, owner) => emit({ previewTheme: theme, previewOwner: owner }), previewBackground: (url, owner) => emit({ previewBackground: url, previewOwner: owner }),
  clearPreview: owner => { if (!owner || snapshot.previewOwner === owner) emit({ previewTheme: null, previewBackground: null, previewOwner: null }); }, reset: async () => { emit({ previewTheme: null, previewBackground: null }); await change(DEFAULT_APPEARANCE); await flush(); } };
export function useAppearance() {
  const state = useSyncExternalStore(fn => { listeners.add(fn); return () => listeners.delete(fn); }, () => snapshot, () => initial);
  useEffect(() => { start(); }, []);
  return { ...state, ...actions, allThemes: [...THEMES, ...state.themes] };
}
