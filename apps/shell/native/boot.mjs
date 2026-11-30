import { normalizeAppearance } from "../lib/desktop.mjs";
import { themeVariables, validateTheme } from "../lib/themes.mjs";
try {
  const cached = JSON.parse(localStorage.getItem("merge-kit.desktop-paint.v2") || "null");
  const result = themeVariables(normalizeAppearance(cached?.appearance || {}), [], matchMedia("(prefers-color-scheme: dark)").matches, cached?.theme ? validateTheme(cached.theme) : null);
  const root = document.documentElement;
  for (const [key,value] of Object.entries(result.vars)) root.style.setProperty(key,value);
  root.dataset.themeMode = result.mode; root.style.colorScheme = result.mode;
  root.classList.toggle("dark", result.mode === "dark");
} catch {}
