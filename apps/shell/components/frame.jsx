import { tutorLink, classroomLink } from '../lib/navigation.mjs';
import { Account } from './account.jsx';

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
              <small>Your study space</small>
            </span>
          </a>
          <nav aria-label="Workspace navigation">
            <div className="nav-group">
              <span className="nav-heading">OVERVIEW</span>
              <a className={active === 'home' ? 'nav-link current' : 'nav-link'} href="/" aria-current={active === 'home' ? 'page' : undefined}>
                <span aria-hidden="true">⌂</span> Home
              </a>
              <a className={active === 'skills' ? 'nav-link current' : 'nav-link'} href="/skills" aria-current={active === 'skills' ? 'page' : undefined}>
                <span aria-hidden="true">◇</span> Skills
              </a>
              <a className={active === 'skill-chat' ? 'nav-link current' : 'nav-link'} href="/skill-chat" aria-current={active === 'skill-chat' ? 'page' : undefined}>
                <span aria-hidden="true">◉</span> Socratic tutor
              </a>
            </div>
            <div className="nav-group">
              <span className="nav-heading">TUTOR</span>
              <a className="nav-link" href={tutorLink(config, 'chat')}>
                Chat <span className="external-marker" aria-label="opens a separate app">↗</span>
              </a>
              <a className="nav-link" href={tutorLink(config, 'learning')}>
                Learning <span className="external-marker" aria-label="opens a separate app">↗</span>
              </a>
              <details className="nav-more">
                <summary>Learning tools</summary>
                {[
                  ['reading', 'Reading'], ['books', 'Books'], ['practice', 'Practice'],
                  ['knowledge', 'Knowledge bases'], ['notebook', 'Notebook'],
                  ['memory', 'Memory'], ['tasks', 'Task board'],
                ].map(([dest, label]) => <a key={dest} className="nav-link" href={tutorLink(config, dest)}>{label}</a>)}
              </details>
              <a className="nav-link" href={tutorLink(config, 'settings')}>
                Settings <span className="external-marker" aria-label="opens tutor settings">↗</span>
              </a>
            </div>
            <div className="nav-group">
              <span className="nav-heading">CLASSROOM</span>
              <a className="nav-link" href={classroomLink(config)}>
                Classroom home <span className="external-marker" aria-label="opens a separate app">↗</span>
              </a>
              <a className="nav-link" href={classroomLink(config, 'workspace')}>Workspace <span className="external-marker" aria-label="opens classroom workspace">↗</span></a>
            </div>
          </nav>
          <div className="sidebar-bottom">
            <span className="local-dot" aria-hidden="true" /> Personal workspace
            <p>Learn at your own pace.</p>
          </div>
        </aside>
        <div className="workspace-body">
          <header className="topbar">
            <span className="topbar-kicker">LEARNING WORKSPACE</span>
            <Account />
          </header>
          <main id="main" className="main">{children}</main>
        </div>
      </div>
    </>
  );
}
