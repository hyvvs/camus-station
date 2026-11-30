"use client";
import { useEffect, useRef, useState } from "react";
import { DEFAULT_APPEARANCE, normalizeAppearance, THEMES } from "./desktop.mjs";
import { gatewayGet, gatewayPost } from "./gateway.mjs";
const LEGACY_KEY = "merge-kit.appearance.v1";

export function useAppearance() {
  const [appearance, setAppearance] = useState(DEFAULT_APPEARANCE);
  const [status, setStatus] = useState("");
  const [ready, setReady] = useState(false);
  const state = useRef({ revision: 0, owner: null, dirty: false, writing: false, pending: null, timer: null });
  async function load() {
    if (state.current.dirty || state.current.writing) return;
    try {
      const saved = await gatewayGet("/desktop");
      state.current.owner = saved.ownerId;
      state.current.revision = saved.revision;
      // A previous device-only selection is read only when no canonical selection exists.
      // It is not written to the account until the owner makes an explicit change.
      let fallback = DEFAULT_APPEARANCE;
      try { fallback = JSON.parse(localStorage.getItem(LEGACY_KEY) || "null") || fallback; } catch {}
      setAppearance(normalizeAppearance(saved.appearance || fallback));
      setStatus(saved.appearance ? "Saved to your workspace" : "Changes follow you across your workspace");
    } catch {
      try { setAppearance(normalizeAppearance(JSON.parse(localStorage.getItem(LEGACY_KEY) || "{}"))); } catch {}
      setStatus("Sign in to sync appearance across your workspace");
    } finally { setReady(true); }
  }
  useEffect(() => {
    load();
    const focus = () => load();
    window.addEventListener("focus", focus);
    return () => { window.removeEventListener("focus", focus); clearTimeout(state.current.timer); };
  }, []);
  useEffect(() => {
    const theme = THEMES.find(t => t.id === appearance.theme);
    const root = document.documentElement;
    const vars = {
      "--surface-rgb": theme.surface, "--desktop-accent": theme.accent,
      "--surface-alpha": appearance.opacity / 100,
      "--glass-blur": appearance.blur + "px", "--chrome-blur": appearance.chromeBlur + "px",
      "--dialog-blur": appearance.dialogBlur + "px",
      "--backdrop-brightness": appearance.brightness / 100,
      "--backdrop-softness": appearance.backgroundBlur + "px",
      "--rim": `rgb(229 239 246 / ${appearance.border / 100})`,
      "--highlight-alpha": appearance.highlight / 100, "--tint-alpha": appearance.tint / 100,
    };
    for (const [key, value] of Object.entries(vars)) root.style.setProperty(key, value);
    root.dataset.transparency = appearance.reducedTransparency ? "reduced" : "full";
    if (root.dataset.mergeNative) {
      root.classList.remove("theme-snow", "theme-glass");
      root.classList.add("dark");
    }
  }, [appearance]);
  async function persist() {
    const current = state.current;
    if (current.writing) {
      await current.promise;
      return current.failed ? false : persist();
    }
    if (!current.pending) return true;
    const value = current.pending; current.pending = null; current.writing = true; current.failed = false;
    current.promise = (async () => {
      try {
        const saved = await gatewayPost("/desktop/appearance", { revision: current.revision, appearance: value });
        current.revision = saved.revision;
        current.dirty = !!current.pending;
        setStatus(current.pending ? "Saving…" : "Saved to your workspace");
      } catch (error) {
        current.pending = current.pending || value; current.failed = true;
        setStatus(error.message + " Your preview is still applied.");
      } finally { current.writing = false; }
    })();
    await current.promise;
    return current.failed ? false : current.pending ? persist() : true;
  }
  function change(next) {
    const value = normalizeAppearance({ ...appearance, ...next });
    setAppearance(value);
    if (!state.current.owner) {
      try { localStorage.setItem(LEGACY_KEY, JSON.stringify(value)); setStatus("Saved on this device. Sign in to sync."); }
      catch { setStatus("Preview applied; this browser could not save it."); }
      return;
    }
    state.current.dirty = true; state.current.pending = value;
    setStatus("Saving…"); clearTimeout(state.current.timer);
    state.current.timer = setTimeout(persist, 250);
  }
  async function reload() {
    state.current.pending = null; state.current.dirty = false;
    await load();
  }
  return { appearance, change, status, ready, retry: persist, reload };
}
