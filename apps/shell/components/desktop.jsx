"use client";

import { cloneElement, useEffect, useLayoutEffect, useRef, useState } from "react";
import {
  AnimatePresence,
  LayoutGroup,
  motion,
  useReducedMotion,
} from "motion/react";
import {
  Home,
  MessageCircle,
  Shapes,
  Presentation,
  Library,
  Settings2,
  Search,
  Command,
  BookOpenText,
  Palette,
  X,
  Grid2X2,
  ChevronRight,
  Keyboard,
  Check,
  PanelLeftClose,
  Menu,
} from "lucide-react";
import {useDesign} from "../lib/workspace-design.jsx";
import { BrandMark } from "./brand.jsx";
import { BRAND } from "../lib/brand.mjs";
import { Account } from "./account.jsx";
import {
  DEFAULT_APPEARANCE,
  THEMES,
  DESKTOP_SHORTCUTS,
  matchShortcut,
  formatShortcut,
} from "../lib/desktop.mjs";

const ICONS = {
  home: Home,
  chat: MessageCircle,
  skills: Shapes,
  classroom: Presentation,
  library: Library,
  settings: Settings2,
};
import { useAppearance } from "../lib/use-appearance.jsx";
import { AppearancePanel } from "./appearance.jsx";

const PRIMARY_DOCK_ITEMS = ["home", "chat", "skills", "classroom", "library"];

export function Desktop({ active, pageTitle, links, tools, children, studyPanel = null, hasLessonSources = false, passageBound = false, sourceCount = 0, native = false }) {
  const design=useDesign();
  useLayoutEffect(()=>{
    const root=document.documentElement;
    root.dataset.camusDesign=design;
    return ()=>{delete root.dataset.camusDesign;};
  },[design]);
  const [overlay, setOverlay] = useState(null);
  const [query, setQuery] = useState("");
  const [dockVisible, setDockVisible] = useState(true);
  const [dismissedDockTips, setDismissedDockTips] = useState([]);
  const showDockTip = (id) => setDismissedDockTips((items) => items.includes(id) ? items.filter((item) => item !== id) : items);
  const { appearance, change, status, ready, retry, reload } = useAppearance();
  const [mac, setMac] = useState(false);
  const [nativeToolsOpen, setNativeToolsOpen] = useState(false);
  const dialog = useRef(null);
  const restoreFocus = useRef(null);
  const reduceMotion = useReducedMotion();
  const title = pageTitle ||
    {
      home: "Home",
      skills: "Skills",
      "skill-chat": "Chat",
      account: "Account",
      chat: "Chat",
      classroom: "Classroom",
      library: "Library",
      settings: "Settings",
    }[active] || "Workspace";
  const [citation,setCitation]=useState(null);
  const studyLabel=sourceCount ? sourceCount+(sourceCount===1?" source":" sources") :
    passageBound?"Passage":hasLessonSources?"Sources":null;
  function open(which, key=null) {
    setCitation(key);
    if (!overlay) restoreFocus.current = document.activeElement;
    setQuery("");
    setOverlay(which);
  }
  const panelKey=studyPanel?.key;
  useEffect(()=>{
    if (panelKey==null || overlay) return;
    function follow(event) {
      const anchor=event.target.closest?.("a[href]");
      const match=anchor?.getAttribute("href")?.match(/^#camus-source-([a-f0-9]{64})$/);
      if (!match || event.defaultPrevented || event.button!==0) return;
      event.preventDefault();
      event.stopPropagation();
      open("passage",match[1]);
      restoreFocus.current=anchor;
    }
    document.addEventListener("click",follow,true);
    return ()=>document.removeEventListener("click",follow,true);
  },[panelKey,overlay]);
  async function close() {
    if (overlay === "appearance") await retry();
    const closing = dialog.current;
    const opener = restoreFocus.current;
    setOverlay(null);
    requestAnimationFrame(() => {
      // A learner can already be typing in Chat by the next frame.
      // Restore focus only if dismissal left it stranded.
      if (dialog.current && dialog.current !== closing) return;
      const active = document.activeElement;
      if (active && active !== document.body && active !== document.documentElement &&
          !closing?.contains(active)) return;
      const target = opener?.isConnected ? opener : document.querySelector('.search-launch');
      target?.focus?.();
    });
  }
  useEffect(() => {
    const show = () => open("appearance");
    const navigated = () => { setOverlay(null); setQuery(""); };
    window.addEventListener("merge-desktop:open-appearance", show);
    window.addEventListener("merge-desktop:navigated", navigated);
    return () => { window.removeEventListener("merge-desktop:open-appearance", show); window.removeEventListener("merge-desktop:navigated", navigated); };
  }, []);
  useEffect(() => { setMac(/Mac|iPhone|iPad/.test(navigator.platform)); }, []);
  useEffect(() => {
    function keydown(e) {
      if (e.key === "Escape") setDismissedDockTips(PRIMARY_DOCK_ITEMS);
      if (e.key === "Escape" && overlay) {
        e.preventDefault();
        close();
        return;
      }
      if (e.repeat || e.isComposing || e.defaultPrevented) return;
      const typing = e.target?.closest?.(
        'input,textarea,select,[contenteditable="true"]',
      );
      const command = DESKTOP_SHORTCUTS.find((s) =>
        matchShortcut(e, s.keys, mac),
      );
      if (
        !command ||
        (typing && !["palette", "shortcuts"].includes(command.id))
      )
        return;
      e.preventDefault();
      if (["palette", "quick-open", "shortcuts"].includes(command.id))
        open(command.id);
      if (command.id === "settings") { const link = document.querySelector('.desktop a[aria-label="Settings"]'); if (link) link.click(); else window.location.assign(links.settings); }
      if (command.id === "dock") setDockVisible((v) => !v);
      if (command.id === "back") history.back();
      if (command.id === "forward") history.forward();
    }
    window.addEventListener("keydown", keydown);
    return () => window.removeEventListener("keydown", keydown);
  }, [overlay, links.settings, mac]);
  useEffect(() => {
    if (!overlay || !dialog.current) return;
    dialog.current.showModal();
    const timer = requestAnimationFrame(() =>
      dialog.current?.querySelector("input,button,a")?.focus(),
    );
    return () => {
      cancelAnimationFrame(timer);
      dialog.current?.close();
    };
  }, [overlay]);
  useEffect(() => {
    if (!native) return;
    const observer = new MutationObserver(() => {
      const panel = document.getElementById("native-workspace-tools");
      const opened = panel?.dataset.mergeSidebarOpen === "true";
      setNativeToolsOpen(opened);
      if (opened) panel.querySelector("button,a,input")?.focus();
      else if (panel?.contains(document.activeElement)) document.querySelector('[aria-controls="native-workspace-tools"]')?.focus();
    });
    observer.observe(document.body, { subtree: true, attributes: true, attributeFilter: ["data-merge-sidebar-open"] });
    return () => observer.disconnect();
  }, [native]);
  const commands = [
    ...Object.entries(links).map(([id, href]) => ({
      label: {
        home: "Home",
        chat: "Open tutor",
        skills: "Skills",
        classroom: "Open classroom",
        library: "Library",
        settings: "Settings",
        socratic: "Start Socratic chat",
      }[id],
      href,
      category: "Navigation",
    })),
    ...tools.map((t) => ({ ...t, category: "Learning tools" })),
    {
      label: "Appearance",
      action: () => open("appearance"),
      category: "Workspace",
    },
    {
      label: "Keyboard shortcuts",
      action: () => open("shortcuts"),
      category: "Workspace",
    },
  ]
    .filter(
      (c, i, all) => all.findIndex((other) => other.label === c.label) === i,
    )
    .filter((c) =>
      (c.label + " " + c.category).toLowerCase().includes(query.toLowerCase()),
    );
  return (
    <>
      <link rel="stylesheet" href="/desktop/station.css" precedence="station"/>
      <div className="desktop-backdrop" aria-hidden="true" />
      <div className="desktop-light" aria-hidden="true" />
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <div data-section={active} data-appearance-ready={ready ? "true" : "false"}
        className={"desktop " + (native ? "native-desktop " : "") + (!dockVisible ? "dock-hidden" : "")}>
        <header className="desktop-header">
          <a href={links.home} className="workspace-identity" aria-label={BRAND.name + " Home"} title={BRAND.name}>
            <span className="workspace-symbol">
              <BrandMark size={25} />
            </span>
            <span className="brand-wordmark">{BRAND.shortName || BRAND.name}</span>
          </a>
          <div className="breadcrumb glass">
            <span>Workspace</span>
            <ChevronRight size={14} />
            <strong>{title}</strong>
          </div>
          <div className="header-actions">
            {studyPanel && <button className={studyLabel?"search-launch glass":"icon-button glass"}
              title={hasLessonSources?"View lesson sources and study a passage":sourceCount?"Manage chat collection":passageBound?"Manage passage access":"Study a passage"}
              aria-label="Study a passage" aria-description={hasLessonSources?"Inspect original lesson sources or manage access.":sourceCount?"Collection connected. Manage access.":passageBound?"Passage connected. Manage access.":undefined} aria-haspopup="dialog" onClick={()=>open("passage")}>
              <BookOpenText size={19} color={passageBound?"var(--desktop-accent)":undefined}/>{studyLabel && <span>{studyLabel}</span>}
            </button>}
            {native && !["classroom", "settings"].includes(active) && <button
              className="icon-button glass" aria-label="Tutor tools"
              aria-controls="native-workspace-tools" aria-expanded={nativeToolsOpen}
              onClick={() => window.dispatchEvent(new Event("merge-desktop:tools"))}
            ><PanelLeftClose size={19} /></button>}

            <button
              className="search-launch glass"
              onClick={() => open("palette")}
              aria-label="Open command palette"
            >
              <Search size={17} />
              <span>Search or jump to…</span>
              <kbd>{mac ? "⌘" : "Ctrl"} ⇧ P</kbd>
            </button>
            <button
              className="icon-button glass"
              aria-label="Appearance"
              onClick={() => open("appearance")}
            >
              <Palette size={19} />
            </button>
            <Account home={links.home} />
          </div>
        </header>
        <LayoutGroup>
          {dockVisible && (
            <aside className="desktop-dock glass" aria-label="Application dock">
              <nav aria-label="Workspace navigation">
                {PRIMARY_DOCK_ITEMS.map(
                  (id) => {
                    const Icon = ICONS[id];
                    const selected =
                      id === active ||
                      (id === "chat" && active === "skill-chat");
                    const label = id[0].toUpperCase() + id.slice(1);
                    return (
                      <a
                        key={id}
                        href={links[id]}
                        className={"dock-item " + (selected ? "selected" : "")}
                        aria-label={label}
                        data-tip-dismissed={dismissedDockTips.includes(id) ? "true" : undefined}
                        onFocus={() => showDockTip(id)}
                        onPointerEnter={() => showDockTip(id)}
                        aria-current={selected ? "page" : undefined}
                      >
                        {selected && (
                          <motion.span
                            className="dock-indicator"
                            layoutId="dock-active"
                            transition={
                              reduceMotion
                                ? { duration: 0 }
                                : {
                                    type: "spring",
                                    stiffness: 360,
                                    damping: 32,
                                  }
                            }
                          />
                        )}
                        <Icon size={21} />
                        {design==="research" && <span className="station-label" aria-hidden="true">{label}</span>}
                        <span className="dock-tooltip">{label}</span>
                      </a>
                    );
                  },
                )}
                <span className="dock-divider" />
                <button
                  className="dock-item"
                  aria-label="All learning tools"
                  onClick={() => open("tools")}
                >
                  <Grid2X2 size={20} />
                  <span className="dock-tooltip">All learning tools</span>
                </button>
              </nav>
              <div className="dock-bottom">
                <button
                  className="dock-item"
                  aria-label="Keyboard shortcuts"
                  onClick={() => open("shortcuts")}
                >
                  <Keyboard size={20} />
                  <span className="dock-tooltip">Keyboard shortcuts</span>
                </button>
                <a
                  className="dock-item"
                  href={links.settings}
                  aria-label="Settings" aria-current={active==="settings"?"page":undefined}
                >
                  <Settings2 size={21} />
                  <span className="dock-tooltip">Settings</span>
                </a>
              </div>
            </aside>
          )}
          {!dockVisible && (
            <button
              className="show-dock icon-button glass"
              aria-label="Show navigation"
              onClick={() => setDockVisible(true)}
            >
              <Menu size={20} />
            </button>
          )}
          {!native && <motion.main
            id="main"
            className="main"
            initial={reduceMotion ? false : { opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4, ease: [0.2, 0.7, 0.2, 1] }}
          >
            {children}
          </motion.main>}
        </LayoutGroup>
        {!native && <footer className="desktop-footer">
          <span>{BRAND.name}</span>
          <button onClick={() => open("palette")}>
            <Command size={13} /> Commands <kbd>{mac ? "⌘" : "Ctrl"} ⇧ P</kbd>
          </button>
          <span>Local workspace</span>
        </footer>}
      </div>
      {/* A rapid reopen must never recover a dismissed passage or pending submission. */}
      <AnimatePresence key={overlay === "passage" ? "passage" : "desktop"}>
        {overlay && (
          <dialog
            aria-labelledby="desktop-dialog-title"
            ref={dialog}
            className={
              "desktop-dialog glass " +
              (overlay === "appearance" ? "appearance-dialog" : overlay === "passage" ? "passage-dialog" : "")
            }
            onCancel={(e) => {
              e.preventDefault();
              close();
            }}
            onClick={(e) => {
              if (e.target === dialog.current) {
                const rect = e.target.getBoundingClientRect();
                if (
                  e.clientX < rect.left ||
                  e.clientX > rect.right ||
                  e.clientY < rect.top ||
                  e.clientY > rect.bottom
                )
                  close();
              }
            }}
          >
            <motion.div
              initial={reduceMotion ? false : { opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
            >
              <div className="dialog-heading">
                <div>
                  <span className="eyebrow">WORKSPACE</span>
                  <h2 id="desktop-dialog-title">
                    {
                      {
                        passage: citation ? "Cited passage" : "Study a passage",
                        appearance: "Appearance",
                        shortcuts: "Keyboard shortcuts",
                        tools: "Learning tools",
                        "quick-open": "Quick open",
                        palette: "Commands",
                      }[overlay]
                    }
                  </h2>
                </div>
                <button
                  className="icon-button"
                  aria-label="Close dialog"
                  onClick={close}
                >
                  <X size={20} />
                </button>
              </div>
              {overlay === "passage" ? (studyPanel && citation ? cloneElement(studyPanel,{citationKey:citation}) : studyPanel) : overlay === "appearance" ? (
                <>
                  <AppearancePanel compact />
                  <div className="dialog-footer"><button className="secondary-action" onClick={close}>Done</button></div>
                </>
              ) : overlay === "shortcuts" ? (
                <div className="shortcut-list">
                  {DESKTOP_SHORTCUTS.map((c) => (
                    <div key={c.id}>
                      <span>{c.label}</span>
                      <kbd>{formatShortcut(c.keys, mac)}</kbd>
                    </div>
                  ))}
                  <div>
                    <span>Close active overlay</span>
                    <kbd>Escape</kbd>
                  </div>
                </div>
              ) : (
                <>
                  <div className="command-search">
                    <Search size={19} />
                    <input
                      aria-label={
                        overlay === "tools"
                          ? "Search learning tools"
                          : "Search commands"
                      }
                      placeholder={
                        overlay === "tools"
                          ? "Find a learning tool…"
                          : "Type a command or destination…"
                      }
                      value={query}
                      onChange={(e) => setQuery(e.target.value)}
                      autoComplete="off"
                    />
                  </div>
                  <div className="command-results">
                    {commands
                      .filter(
                        (c) =>
                          overlay !== "tools" ||
                          c.category === "Learning tools",
                      )
                      .map((c) =>
                        c.href ? (
                          <a
                            key={c.label}
                            href={c.href}
                            className="command-row"
                          >
                            <span>
                              {c.label}
                              <small>{c.category}</small>
                            </span>
                            <ChevronRight size={16} />
                          </a>
                        ) : (
                          <button
                            key={c.label}
                            className="command-row"
                            onClick={c.action}
                          >
                            <span>
                              {c.label}
                              <small>{c.category}</small>
                            </span>
                            <ChevronRight size={16} />
                          </button>
                        ),
                      )}
                    {!commands.length && (
                      <p className="empty-search">No matching commands</p>
                    )}
                  </div>
                  <div className="command-hint">
                    <span>Tab to move · Enter to open</span>
                    <span>Esc to close</span>
                  </div>
                </>
              )}
            </motion.div>
          </dialog>
        )}
      </AnimatePresence>
    </>
  );
}
