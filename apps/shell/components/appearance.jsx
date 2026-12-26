"use client";
import { useEffect, useId, useRef, useState } from "react";
import { Check, Copy, Download, FileUp, ImagePlus, Pencil, Plus, Trash2, X } from "lucide-react";
import {requestBuiltin} from "../lib/use-appearance.jsx";
import {chooseDesign,useDesign} from "../lib/workspace-design.jsx";
import { useAppearance } from "../lib/use-appearance.jsx";
import { DEFAULT_APPEARANCE } from "../lib/desktop.mjs";
import { openBackground } from "../lib/background-file.mjs";
import { COLOR_LABELS, EDITOR_THEMES, resolveTheme, readableContrast, validateTheme } from "../lib/themes.mjs";

const MATERIAL = [
  ["opacity","Surface opacity",35,95,"%"], ["blur","Panel blur",0,24,"px"],
  ["chromeBlur","Navigation blur",0,24,"px"], ["dialogBlur","Dialog blur",0,32,"px"],
  ["brightness","Background brightness",70,180,"%"], ["backgroundBlur","Background blur",0,12,"px"],
  ["tint","Tint strength",0,70,"%"], ["border","Border intensity",0,40,"%"], ["highlight","Inner highlight",0,25,"%"],
];
function Range({ field, label, min, max, suffix = "", appearance, change }) {
  return <label className="range-row"><span>{label}<output>{appearance[field]}{suffix}</output></span>
    <input aria-label={label} type="range" min={min} max={max} value={appearance[field]} onChange={e => change({ [field]: Number(e.target.value) })}/></label>;
}
export function AppearancePanel({ compact = false }) {
  const model = useAppearance(), { appearance, allThemes, change, ready } = model;
  const [error,setError] = useState(""), [busy,setBusy] = useState(false), [editor,setEditor] = useState(null), [file,setFile] = useState(null), [fileURL,setFileURL] = useState(null);
  const design=useDesign();
  const [backgroundError,setBackgroundError] = useState(""), [busyLabel,setBusyLabel] = useState("Saving…");
  const themeImport = useRef(null), imageInput = useRef(null), previewURL = useRef(null), owner = useId();
  // Swatch, editor and exported copy must match the actual default inks.
  const displayTheme=theme=>design==="research" && ["graphite","system"].includes(theme.id) ?
    {...theme,colors:{surface:"#181818",text:"#e8e8e6",muted:"#a2a2a2",accent:"#ffffff",accentText:"#090909",backdrop:"#090909",tint:"#090909",border:"#929292"}} : theme;
  const selected = displayTheme(resolveTheme(appearance.theme, model.themes, typeof matchMedia === "function" ? matchMedia("(prefers-color-scheme: dark)").matches : true));
  const isCustom = appearance.theme.startsWith("custom-");
  useEffect(() => () => { if (previewURL.current) URL.revokeObjectURL(previewURL.current); model.clearPreview(owner); }, []);
  async function run(action, report = setError, label = "Saving…") { setBusyLabel(label); setBusy(true); report(""); try { await action(); } catch (e) { report(e.message); } finally { setBusy(false); } }
  function edit(theme, duplicate = false) {
    const draft = { ...theme, colors: { ...theme.colors }, name: duplicate ? theme.name + " copy" : theme.name };
    if (duplicate || !draft.id?.startsWith("custom-")) { delete draft.id; delete draft.revision; }
    setEditor(draft); model.previewTheme(draft, owner);
  }
  function updateDraft(next) { const draft = { ...editor, ...next }; setEditor(draft); model.previewTheme(draft, owner); }
  function cancelEdit() { setEditor(null); model.clearPreview(owner); }
  async function saveDraft() { await run(async () => { await model.saveTheme(editor, editor.id ? editor : null); setEditor(null); }); }
  function exportTheme() {
    const data = { schemaVersion: 1, ...validateTheme(selected) };
    const url = URL.createObjectURL(new Blob([JSON.stringify(data,null,2)], { type: "application/json" }));
    const a = document.createElement("a"); a.href=url; a.download=selected.name.replace(/[^a-z0-9_-]+/gi,"-")+".theme.json"; a.click(); setTimeout(() => URL.revokeObjectURL(url),1000);
  }
  async function importTheme(event) {
    const item=event.target.files?.[0]; event.target.value=""; if (!item) return;
    await run(async () => { if (item.size>65536) throw new Error("Theme files must be 64 KB or smaller."); const data=JSON.parse(await item.text()); if (data.schemaVersion!==1) throw new Error("This theme format is not supported."); const theme=validateTheme(data); edit(theme, false); });
  }
  function clearFile() { setBackgroundError(""); if (previewURL.current) URL.revokeObjectURL(previewURL.current); previewURL.current=null; setFile(null); setFileURL(null); model.clearPreview(owner); }
  async function chooseBackground(event) {
    const item=event.target.files?.[0]; event.target.value=""; if (!item) return;
    await run(async () => {
      const selected=await openBackground(item,model.backgroundLimits);
      if (previewURL.current) URL.revokeObjectURL(previewURL.current);
      previewURL.current=selected.url; setFile(selected.file); setFileURL(selected.url); model.previewBackground(selected.url, owner);
    }, setBackgroundError, "Opening image…");
  }
  const ratio = editor ? readableContrast(editor.colors.text, editor.colors.surface) : null;
  return <div className={"appearance-panel " + (compact ? "appearance-compact" : "")} data-appearance-panel>
    <label className="interface-setting"><span>Interface on this device</span>
      <select value={design} onChange={event=>chooseDesign(event.target.value)}>
        <option value="research">Research</option>
        <option value="classic">Classic</option>
      </select>
    </label>
    <fieldset disabled={!ready || busy} className="appearance-fieldset">
      <div className="appearance-section-heading"><div><h3>Themes</h3><p className="muted">One palette across your workspace</p></div>
        <div className="appearance-actions"><button type="button" className="secondary-action" onClick={() => edit({ ...selected, id: undefined, revision: undefined, name: "My theme" })}><Plus size={15}/>Create</button><button type="button" className="secondary-action" onClick={() => themeImport.current.click()}><FileUp size={15}/>Import</button></div></div>
      <input hidden ref={themeImport} type="file" accept="application/json,.json" aria-label="Import theme file" onChange={importTheme}/>
      <div className="theme-options">
        {allThemes.map(displayTheme).map(theme => <button type="button" key={theme.id} className={"theme-card " + (appearance.theme===theme.id ? "chosen" : "")} aria-pressed={appearance.theme===theme.id} aria-label={theme.name + " " + (theme.detail || "Custom theme")} onClick={() => { cancelEdit(); model.selectTheme(theme.id); }}>
          <span className="theme-palette" style={{ background: theme.colors.surface, color: theme.colors.text }}><span className="theme-palette-dock" style={{ background: theme.colors.muted + "33" }}/><span className="theme-palette-lines"><i style={{background:theme.colors.text}}/><i style={{background:theme.colors.muted}}/><i style={{background:theme.colors.accent}}/></span>{appearance.theme===theme.id && <Check size={14}/>}</span>
          <strong>{theme.name}</strong><small>{theme.detail || "Custom theme"}</small></button>)}
      </div>
      <div className="appearance-actions theme-management">
        <button type="button" className="text-button" onClick={() => edit(selected,!isCustom)}><Pencil size={14}/>{isCustom ? "Edit theme" : "Customize theme"}</button>
        <button type="button" className="text-button" onClick={() => edit(selected,true)}><Copy size={14}/>Duplicate</button>
        <button type="button" className="text-button" onClick={exportTheme}><Download size={14}/>Export</button>
        {isCustom && <button type="button" className="text-button" onClick={() => { if (window.confirm("Delete this custom theme?")) run(() => model.deleteTheme(selected)); }}><Trash2 size={14}/>Delete theme</button>}
      </div>
      {editor && <section className="theme-editor" aria-label="Theme editor">
        <div className="appearance-section-heading"><h3>{editor.id ? "Edit theme" : "Create theme"}</h3><button type="button" className="icon-button" aria-label="Cancel theme editing" onClick={cancelEdit}><X size={18}/></button></div>
        <label className="form-field">Name<input aria-label="Theme name" maxLength={60} value={editor.name} onChange={e => updateDraft({name:e.target.value})}/></label>
        <label className="form-field">Appearance<select aria-label="Theme mode" value={editor.mode} onChange={e => updateDraft({mode:e.target.value})}><option value="dark">Dark</option><option value="light">Light</option></select></label>
        <div className="theme-colors">{Object.entries(COLOR_LABELS).map(([key,label]) => <label key={key} className="color-field"><span>{label}</span><input type="color" aria-label={label+" colour"} value={editor.colors[key]} onChange={e => updateDraft({ colors: { ...editor.colors, [key]: e.target.value } })}/><code>{editor.colors[key]}</code></label>)}</div>
        <p className="muted">Text on surface: {ratio.toFixed(2)}:1{ratio<4.5 ? " Â· Increase contrast for easier reading" : ""}</p>
        <div className="appearance-actions"><button type="button" className="primary-action" onClick={saveDraft}>Save theme</button><button type="button" className="secondary-action" onClick={cancelEdit}>Cancel</button></div>
      </section>}
      <section className="appearance-section" aria-label="Glass and lighting">
        <h3>Glass and lighting</h3>
        <div className="appearance-controls">{MATERIAL.map(([field,label,min,max,suffix]) => <Range key={field} {...{field,label,min,max,suffix,appearance,change}}/>)}</div>
        <label className="color-field tint-color"><span>Tint colour</span><input type="color" aria-label="Background tint colour" value={appearance.tintColor || selected.colors.tint} onChange={e => change({tintColor:e.target.value})}/><button type="button" className="text-button" onClick={() => change({tintColor:""})}>Use theme tint</button></label>
        <label className="toggle-row"><span><strong>Reduce transparency</strong><small>Increase contrast and simplify effects</small></span><input type="checkbox" checked={appearance.reducedTransparency} onChange={e => change({reducedTransparency:e.target.checked})}/></label>
      </section>
      <section className="appearance-section" aria-label="Background settings">
        <div className="appearance-section-heading"><div><h3>Background</h3><p className="muted">Choose a local image and adjust its framing</p></div><button type="button" className="secondary-action" onClick={() => imageInput.current.click()}><ImagePlus size={15}/>{busy && busyLabel === "Opening image…" ? busyLabel : appearance.background === "none" ? "Choose image" : "Replace image"}</button></div>
        <input hidden ref={imageInput} type="file" accept="image/png,image/jpeg,image/webp" aria-label="Choose background file" onChange={chooseBackground}/>
        {backgroundError && <p role="alert" className="error-text">{backgroundError}</p>}
        {file && <div className="background-preview"><img src={fileURL} alt="Selected background"/><div><strong>{file.name}</strong><p className="muted">This image is applied here until you save or cancel.</p><div className="appearance-actions"><button type="button" className="primary-action" onClick={() => run(async () => { await model.uploadBackground(file); clearFile(); }, setBackgroundError)} disabled={!model.owner}>Apply background</button><button type="button" className="secondary-action" onClick={clearFile}>Cancel image</button></div>{!model.owner && <a href="/sign-in">Sign in to save the background</a>}</div></div>}
        <div className="appearance-actions"><button type="button" className="text-button" onClick={() => { clearFile(); requestBuiltin(true); change({background:"default"}); }}>Use built-in image</button><button type="button" className="text-button" onClick={() => { clearFile(); requestBuiltin(false); change({background:"none"}); }}>Remove background</button></div>
        <div className="appearance-controls">{[["backgroundOpacity","Image visibility",0,100,"%"],["backgroundX","Horizontal position",0,100,"%"],["backgroundY","Vertical position",0,100,"%"],["backgroundZoom","Image scale",50,200,"%"]].map(([field,label,min,max,suffix]) => <Range key={field} {...{field,label,min,max,suffix,appearance,change}}/>)}</div>
        <label className="form-field">Image fitting<select aria-label="Image fitting" value={appearance.backgroundScale} onChange={e => change({backgroundScale:e.target.value,backgroundZoom:100})}><option value="cover">Fill screen</option><option value="contain">Fit whole image</option></select></label>
        {model.backgrounds.length>0 && <div className="background-library" aria-label="Saved backgrounds">{model.backgrounds.map(bg => <div key={bg.id}><button type="button" aria-label={"Use background "+bg.name} className={appearance.background===bg.id ? "chosen" : ""} onClick={() => change({background:bg.id})}><img alt="" loading="lazy" decoding="async" src={"/gateway/desktop/backgrounds/"+bg.id}/><span>{bg.name}</span></button><button type="button" className="icon-button" aria-label={"Delete background "+bg.name} onClick={() => { if (window.confirm("Delete this saved background copy?")) run(() => model.deleteBackground(bg.id)); }}><Trash2 size={15}/></button></div>)}</div>}
      </section>
      <section className="appearance-section" aria-label="Editor appearance"><h3>Editor appearance</h3><label className="form-field">Syntax theme<select aria-label="Editor syntax theme" value={appearance.editorTheme} onChange={e => change({editorTheme:e.target.value})}>{[["auto","Auto â€” match app"], ...EDITOR_THEMES.map(t => [t.id,t.label])].map(([id,label]) => <option key={id} value={id}>{label}</option>)}</select></label><pre className="syntax-preview" data-syntax-theme={appearance.editorTheme}><code><span className="syntax-keyword">def</span> learn(topic):{"\n"}    <span className="syntax-keyword">return</span> <span className="syntax-string">"Keep asking questions"</span></code></pre></section>
      <div className="dialog-footer"><button type="button" className="text-button" onClick={() => { cancelEdit(); clearFile(); model.reset(); }}>Reset appearance</button><button type="button" className="secondary-action" onClick={() => run(() => model.retry())}>Save now</button></div>
    </fieldset>
    <p role="status" className="appearance-save">{busy ? "Savingâ€¦" : model.status}</p>
    {model.status.includes("not saved") && <div className="appearance-actions"><button type="button" className="text-button" onClick={model.retry}>Retry saving</button><button type="button" className="text-button" onClick={model.reload}>Reload saved settings</button></div>}
    {error && <p role="alert" className="error-text">{error}</p>}
  </div>;
}
