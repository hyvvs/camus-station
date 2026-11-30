import { build } from "esbuild";
import postcss from "postcss";
import { mkdir, readFile, writeFile, copyFile } from "node:fs/promises";
const out = new URL("../public/desktop/", import.meta.url);
await mkdir(out, { recursive: true });
await build({ entryPoints: [new URL("../native/entry.jsx", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1")],
  bundle: true, minify: true, format: "iife", jsx: "automatic", target: ["chrome120", "safari17.4", "firefox128"],
  outfile: new URL("native.js", out).pathname.replace(/^\/([A-Za-z]:)/, "$1"),
  define: { "process.env.NODE_ENV": '"production"' }, legalComments: "linked" });
const css = postcss.parse(await readFile(new URL("../app/globals.css", import.meta.url), "utf8"), { from: undefined });
let tokens = "";
css.walkRules(rule => {
  if (rule.selector === ":root") {
    let projected = rule.clone({ selector: ":root[data-merge-native]" });
    for (let parent = rule.parent; parent?.type === "atrule"; parent = parent.parent) {
      projected = parent.clone({ nodes: [projected] });
    }
    tokens += projected.toString(); rule.remove();
  }
  else if (["html", "body"].includes(rule.selector)) rule.remove();
});
const scoped = `@scope (#merge-desktop-root) { ${css.toString()} }`;
await writeFile(new URL("native.css", out), tokens + "\n" + scoped + "\n" + await readFile(new URL("../native/native.css", import.meta.url), "utf8"));
await copyFile(new URL("../public/backgrounds/moonlit-city.jpeg", import.meta.url), new URL("moonlit-city.jpeg", out));
console.log("Built shared desktop assets from canonical shell components and tokens");
