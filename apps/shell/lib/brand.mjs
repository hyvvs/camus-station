import identity from "./brand.json" with { type: "json" };
import wordmarkPaths from "./brand-wordmark.json" with { type: "json" };
export const BRAND = Object.freeze(identity);
export const BRAND_ICONS = Object.freeze({
  icon: [
    { url: "/desktop/brand/favicon.ico", sizes: "16x16 32x32 48x48", type: "image/x-icon" },
    { url: "/desktop/brand/icon.svg", sizes: "any", type: "image/svg+xml" },
  ],
  apple: "/desktop/brand/apple-touch-icon.png",
});
const escape = value => value.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll('"', "&quot;");
export function brandSvg({ icon = false, light = false, wordmark = false } = {}) {
  const foreground = icon || light ? BRAND.paper : BRAND.ink;
  const mark = `<path d="${BRAND.mark.path}" fill="${BRAND.mark.solid ? foreground : "none"}" stroke="${BRAND.mark.solid ? "none" : foreground}" stroke-width="${BRAND.mark.strokeWidth}" stroke-linecap="round" stroke-linejoin="round"/>`;
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${wordmark ? "0 0 246 40" : BRAND.mark.viewBox}" role="img" aria-labelledby="title"><title id="title">${escape(BRAND.name)}</title>${icon ? `<rect width="32" height="32" rx="8" fill="${BRAND.iconBackground}"/>` : ""}${wordmark ? `<g transform="translate(0 4)">${mark}</g><g fill="${foreground}" transform="translate(43 28) scale(.025 -.025)">${wordmarkPaths.paths.map(p => `<path transform="translate(${p.x} ${p.y})" d="${p.d}"/>`).join("")}</g>` : mark}</svg>`;
}
