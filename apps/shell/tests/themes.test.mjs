import test from "node:test";
import assert from "node:assert/strict";
import { THEMES, EDITOR_THEMES, validateTheme, resolveTheme, themeVariables, readableContrast } from "../lib/themes.mjs";
import { DEFAULT_APPEARANCE, normalizeAppearance } from "../lib/desktop.mjs";
test("every preset paints a complete distinct palette and follows system mode", () => {
 const palettes=THEMES.filter(t=>t.mode!=="system");
 assert.equal(new Set(palettes.map(t=>t.colors.surface)).size,palettes.length);
 for (const theme of palettes) {
  validateTheme(theme); const paint=themeVariables({...DEFAULT_APPEARANCE,theme:theme.id});
  assert.equal(paint.vars["--text"],theme.colors.text);
  assert.equal(paint.vars["--desktop-accent"],theme.colors.accent);
  assert.ok(readableContrast(theme.colors.text,theme.colors.surface)>=4.5,theme.id+" text");
  assert.ok(readableContrast(theme.colors.accentText,theme.colors.accent)>=4.5,theme.id+" accent text");
 }
 assert.equal(resolveTheme("system",[],false).mode,"light");
 assert.equal(resolveTheme("system",[],true).mode,"dark");
});
test("all native syntax options retain their own colours",()=>{
 assert.equal(EDITOR_THEMES.length,46);
 for (const editor of EDITOR_THEMES) {
  assert.equal(normalizeAppearance({editorTheme:editor.id}).editorTheme,editor.id);
  assert.equal(themeVariables({...DEFAULT_APPEARANCE,editorTheme:editor.id}).vars["--editor-background"],editor.background);
 }
});
test("custom files cannot supply CSS or external image URLs",()=>{
 assert.throws(()=>validateTheme({...THEMES[1],colors:{...THEMES[1].colors,surface:"url(https://invalid/)"}}));
 assert.equal(normalizeAppearance({background:"https://invalid/image.jpg"}).background,"default");
 assert.equal(normalizeAppearance({tintColor:"red; background:url(x)"}).tintColor,"");
 assert.equal(themeVariables({...DEFAULT_APPEARANCE,reducedTransparency:true}).vars["--glass-blur"],"0px");
});
