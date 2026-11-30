"use client";

import { useEffect, useRef, useState } from "react";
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
  Palette,
  X,
  Grid2X2,
  ChevronRight,
  Keyboard,
  Check,
  PanelLeftClose,
  Menu,
} from "lucide-react";
import { Account } from "./account.jsx";
import {
  DEFAULT_APPEARANCE,
  THEMES,
  normalizeAppearance,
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
const PREFS_KEY = "merge-kit.appearance.v1";

export function Desktop({ active, links, tools, children }) {
  const [overlay, setOverlay] = useState(null);
  const [query, setQuery] = useState("");
  const [dockVisible, setDockVisible] = useState(true);
  const [appearance, setAppearance] = useState(DEFAULT_APPEARANCE);
  const [storageError, setStorageError] = useState("");
  const [mac, setMac] = useState(false);
  const dialog = useRef(null);
  const restoreFocus = useRef(null);
  const reduceMotion = useReducedMotion();
  const title =
    {
      home: "Home",
      skills: "Skills",
      "skill-chat": "Chat",
      account: "Account",
    }[active] || "Workspace";
  function open(which) {
    restoreFocus.current = document.activeElement;
    setQuery("");
    setOverlay(which);
  }
  function close() {
    setOverlay(null);
    requestAnimationFrame(() => restoreFocus.current?.focus?.());
  }
  useEffect(() => {
    setMac(/Mac|iPhone|iPad/.test(navigator.platform));
    try {
      setAppearance(
        normalizeAppearance(
          JSON.parse(localStorage.getItem(PREFS_KEY) || "{}"),
        ),
      );
    } catch {
      setStorageError("Appearance could not be restored on this device.");
    }
  }, []);
  useEffect(() => {
    const theme = THEMES.find((t) => t.id === appearance.theme);
    const root = document.documentElement;
    root.style.setProperty("--surface-rgb", theme.surface);
    root.style.setProperty("--accent", theme.accent);
    root.style.setProperty("--surface-alpha", appearance.opacity / 100);
    root.style.setProperty("--glass-blur", appearance.blur + "px");
    root.style.setProperty(
      "--backdrop-brightness",
      appearance.brightness / 100,
    );
    root.style.setProperty(
      "--backdrop-softness",
      appearance.backgroundBlur + "px",
    );
    root.dataset.transparency = appearance.reducedTransparency
      ? "reduced"
      : "full";
  }, [appearance]);
  function change(next) {
    const value = normalizeAppearance({ ...appearance, ...next });
    setAppearance(value);
    try {
      localStorage.setItem(PREFS_KEY, JSON.stringify(value));
      setStorageError("");
    } catch {
      setStorageError(
        "Changes apply now, but this browser could not save them.",
      );
    }
  }
  useEffect(() => {
    function keydown(e) {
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
      if (command.id === "settings") window.location.assign(links.settings);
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
      <div className="desktop-backdrop" aria-hidden="true" />
      <div className="desktop-light" aria-hidden="true" />
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <div className={"desktop " + (!dockVisible ? "dock-hidden" : "")}>
        <header className="desktop-header">
          <a href="/" className="workspace-identity">
            <span className="workspace-symbol">
              <Library size={20} />
            </span>
            <span>Personal workspace</span>
          </a>
          <div className="breadcrumb glass">
            <span>Workspace</span>
            <ChevronRight size={14} />
            <strong>{title}</strong>
          </div>
          <div className="header-actions">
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
            <Account />
          </div>
        </header>
        <LayoutGroup>
          {dockVisible && (
            <aside className="desktop-dock glass" aria-label="Application dock">
              <nav aria-label="Workspace navigation">
                {["home", "chat", "skills", "classroom", "library"].map(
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
                  aria-label="Settings"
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
          <motion.main
            id="main"
            className="main"
            initial={reduceMotion ? false : { opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4, ease: [0.2, 0.7, 0.2, 1] }}
          >
            {children}
          </motion.main>
        </LayoutGroup>
        <footer className="desktop-footer">
          <span>Personal workspace</span>
          <button onClick={() => open("palette")}>
            <Command size={13} /> Commands <kbd>{mac ? "⌘" : "Ctrl"} ⇧ P</kbd>
          </button>
          <span>Local workspace</span>
        </footer>
      </div>
      <AnimatePresence>
        {overlay && (
          <dialog
            aria-labelledby="desktop-dialog-title"
            ref={dialog}
            className={
              "desktop-dialog glass " +
              (overlay === "appearance" ? "appearance-dialog" : "")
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
              {overlay === "appearance" ? (
                <>
                  <p className="muted">Theme and lighting</p>
                  <div className="theme-options">
                    {THEMES.map((t) => (
                      <button
                        key={t.id}
                        className={
                          "theme-card " +
                          (appearance.theme === t.id ? "chosen" : "")
                        }
                        onClick={() => change({ theme: t.id })}
                        aria-pressed={appearance.theme === t.id}
                      >
                        <span className={"theme-swatch swatch-" + t.id}>
                          <i />
                          <i />
                          <i />
                          {appearance.theme === t.id && <Check size={14} />}
                        </span>
                        <strong>{t.name}</strong>
                        <small>{t.detail}</small>
                      </button>
                    ))}
                  </div>
                  <div className="appearance-controls">
                    {[
                      ["opacity", "Surface depth", 35, 95, "%"],
                      ["blur", "Glass blur", 0, 24, "px"],
                      ["brightness", "Background brightness", 70, 180, "%"],
                      ["backgroundBlur", "Background blur", 0, 12, "px"],
                    ].map(([key, label, min, max, suffix]) => (
                      <label className="range-row" key={key}>
                        <span>
                          {label}
                          <output>
                            {appearance[key]}
                            {suffix}
                          </output>
                        </span>
                        <input
                          type="range"
                          min={min}
                          max={max}
                          value={appearance[key]}
                          onChange={(e) =>
                            change({ [key]: Number(e.target.value) })
                          }
                        />
                      </label>
                    ))}
                    <label className="toggle-row">
                      <span>
                        <strong>Reduce transparency</strong>
                        <small>Increase contrast and simplify effects</small>
                      </span>
                      <input
                        type="checkbox"
                        checked={appearance.reducedTransparency}
                        onChange={(e) =>
                          change({ reducedTransparency: e.target.checked })
                        }
                      />
                    </label>
                  </div>
                  <div className="dialog-footer">
                    <button
                      className="text-button"
                      onClick={() => change(DEFAULT_APPEARANCE)}
                    >
                      Reset appearance
                    </button>
                    <button className="secondary-action" onClick={close}>
                      Done
                    </button>
                  </div>
                  {storageError && (
                    <p role="alert" className="error-text">
                      {storageError}
                    </p>
                  )}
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
