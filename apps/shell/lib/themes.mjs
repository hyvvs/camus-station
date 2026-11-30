import editors from "./editor-themes.json" with { type: "json" };
export const EDITOR_THEMES = editors;
import builtins from "./themes.json" with { type: "json" };
export const THEMES = Object.freeze([{ id: "system", name: "System", detail: "Follow your device", mode: "system", colors: builtins[0].colors }, ...builtins]);
export const COLOR_LABELS = { surface: "Surface", text: "Text", muted: "Secondary text", accent: "Accent", accentText: "Text on accent", backdrop: "Backdrop", tint: "Tint", border: "Border" };
export const rgb = hex => hex.slice(1).match(/../g).map(v => parseInt(v, 16)).join(" ");
export function validateTheme(raw) {
  if (!raw || typeof raw !== "object" || Array.isArray(raw) || !["dark", "light"].includes(raw.mode) || typeof raw.name !== "string" || !raw.name.trim() || raw.name.length > 60) throw new Error("Enter a theme name and choose light or dark.");
  if (!raw.colors || Object.keys(raw.colors).length !== Object.keys(COLOR_LABELS).length || Object.keys(COLOR_LABELS).some(k => !/^#[a-f0-9]{6}$/i.test(raw.colors[k]))) throw new Error("Theme colours must be six-digit hex values.");
  return { name: raw.name.trim(), mode: raw.mode, colors: Object.fromEntries(Object.keys(COLOR_LABELS).map(k => [k, raw.colors[k].toLowerCase()])) };
}
export function resolveTheme(id, custom = [], systemDark = true) {
  const selected = [...THEMES, ...custom].find(t => t.id === id) || THEMES[1];
  return selected.id === "system" ? THEMES.find(t => t.id === (systemDark ? "graphite" : "snow")) : selected;
}
export function readableContrast(first, second) {
  const lum = hex => hex.slice(1).match(/../g).map(v => parseInt(v,16)/255).map(v => v <= .04045 ? v/12.92 : ((v+.055)/1.055)**2.4).reduce((sum,v,i) => sum + v*[.2126,.7152,.0722][i],0);
  const [a,b] = [lum(first),lum(second)].sort((a,b) => a-b); return (b+.05)/(a+.05);
}
export function themeVariables(appearance, custom = [], systemDark = true, draft = null) {
  const selected = draft || resolveTheme(appearance.theme, custom, systemDark), c = selected.colors;
  const light = selected.mode === "light";
  const editor = editors.find(t => t.id === (appearance.editorTheme === "auto" ? (light ? "oneLight" : "oneDark") : appearance.editorTheme)) || editors[0];
  const image = appearance.background === "none" ? "none" : appearance.background === "default" ? 'url("/desktop/moonlit-city.jpeg")' : `url("/gateway/desktop/backgrounds/${appearance.background}")`;
  return { theme: selected, mode: selected.mode, vars: {
    "--surface-rgb": rgb(c.surface), "--accent-rgb": rgb(c.accent), "--text-rgb": rgb(c.text), "--muted-rgb": rgb(c.muted),
    "--text": c.text, "--desktop-muted": c.muted, "--desktop-accent": c.accent, "--accent-text": c.accentText,
    "--backdrop-base": c.backdrop, "--tint-rgb": rgb(appearance.tintColor || c.tint),
    "--surface-alpha": appearance.reducedTransparency ? .98 : appearance.opacity/100,
    "--glass-blur": (appearance.reducedTransparency ? 0 : appearance.blur)+"px",
    "--chrome-blur": (appearance.reducedTransparency ? 0 : appearance.chromeBlur)+"px",
    "--dialog-blur": (appearance.reducedTransparency ? 0 : appearance.dialogBlur)+"px",
    "--backdrop-brightness": appearance.brightness/100, "--backdrop-softness": appearance.backgroundBlur+"px",
    "--rim": `rgb(${rgb(c.border)} / ${appearance.border/100})`, "--quiet": `rgb(${rgb(c.text)} / .07)`,
    "--highlight-alpha": appearance.highlight/100, "--tint-alpha": appearance.tint/100,
    "--desktop-background": image, "--background-opacity": appearance.backgroundOpacity/100,
    "--background-position": `${appearance.backgroundX}% ${appearance.backgroundY}%`,
    "--background-size": appearance.backgroundScale, "--background-zoom": appearance.backgroundZoom/100, "--background-safety": appearance.backgroundScale === "cover" ? 1.025 : 1,
    "--dark-wash": light ? 0 : appearance.tint/120, "--light-wash": light ? ".6" : "0", "--light-wash-rgb": rgb(c.surface),
    "--selected-fill": light ? c.text : "#f7f8fa", "--selected-text": light ? c.surface : "#1b2731",
    "--editor-background": editor.background, "--editor-foreground": editor.foreground, "--editor-keyword": editor.keyword, "--editor-string": editor.string,
  }};
}
