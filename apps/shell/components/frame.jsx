import { linkFor } from '../lib/navigation.mjs';

export function Frame({ config, active = 'home', children }) {
  return (
    <>
      <a className="skip-link" href="#main">Skip to content</a>
      <div className="app-frame">
        <aside className="sidebar">
          <a className="brand" href="/" aria-label="Learning workspace home">
            <span aria-hidden="true" className="brand-mark">L</span>
            <span>
              <strong>Learning workspace</strong>
              <small>Local foundation</small>
            </span>
          </a>
          <nav aria-label="Workspace navigation">
            <div className="nav-group">
              <span className="nav-heading">OVERVIEW</span>
              <a className={active === 'home' ? 'nav-link current' : 'nav-link'} href="/" aria-current={active === 'home' ? 'page' : undefined}>
                <span aria-hidden="true">⌂</span> Home &amp; status
              </a>
              <a className={active === 'skills' ? 'nav-link current' : 'nav-link'} href="/skills" aria-current={active === 'skills' ? 'page' : undefined}>
                <span aria-hidden="true">◇</span> Skills
              </a>
            </div>
            <div className="nav-group">
              <span className="nav-heading">TUTOR</span>
              <a className="nav-link" href={linkFor(config.deeptutor, '/chat')} target="_blank" rel="noopener noreferrer">
                Chat <span className="external-marker" aria-label="opens a separate app">↗</span>
              </a>
              <a className="nav-link" href={linkFor(config.deeptutor, '/learning')} target="_blank" rel="noopener noreferrer">
                Learning <span className="external-marker" aria-label="opens a separate app">↗</span>
              </a>
              <a className="nav-link" href={linkFor(config.deeptutor, '/learning/reading')} target="_blank" rel="noopener noreferrer">
                Reading <span className="external-marker" aria-label="opens a separate app">↗</span>
              </a>
            </div>
            <div className="nav-group">
              <span className="nav-heading">CLASSROOM</span>
              <a className="nav-link" href={linkFor(config.openmaic, '/')} target="_blank" rel="noopener noreferrer">
                Classroom home <span className="external-marker" aria-label="opens a separate app">↗</span>
              </a>
            </div>
          </nav>
          <div className="sidebar-bottom">
            <span className="local-dot" aria-hidden="true" /> Loopback-only dev UI
            <p>Two independent apps. Unified login and route proxy are not connected.</p>
          </div>
        </aside>
        <div className="workspace-body">
          <header className="topbar">
            <span className="topbar-kicker">UNIFIED ENTRY / PHASE 1</span>
            <span className="topbar-mode">Upstream links open separately ↗</span>
          </header>
          <main id="main" className="main">{children}</main>
          <footer className="footer">
            Prototype navigation only. No shared sessions, configuration writes, production routing or parity verification.
          </footer>
        </div>
      </div>
    </>
  );
}
