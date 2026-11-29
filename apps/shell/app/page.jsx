import { Frame } from '../components/frame.jsx';
import { readConfig } from '../lib/config.mjs';
import { navigation, linkFor } from '../lib/navigation.mjs';
import { readUpstreamStatus } from '../lib/health.mjs';

export const dynamic = 'force-dynamic';

const labels = {
  responding: 'HTTP response',
  redirect: 'Redirected',
  error: 'HTTP error',
  unreachable: 'Unreachable',
};

function HealthCard({ result }) {
  return (
    <section className="health-card" aria-label={result.label}>
      <div className="health-title">
        <span>{result.label}</span>
        <span className={`status status-${result.status}`}>{labels[result.status]}</span>
      </div>
      <strong className="status-code">{result.httpStatus === null ? 'No response' : `HTTP ${result.httpStatus}`}</strong>
      <code className="health-url">{result.url}</code>
      <p>{result.interpretation}</p>
    </section>
  );
}

export default async function Home() {
  const config = readConfig();
  const checks = await readUpstreamStatus(config);

  return (
    <Frame config={config}>
      <div className="hero">
        <div>
          <p className="eyebrow">ONE PLACE TO START</p>
          <h1>Your learning tools,<br /><em>one clear entry.</em></h1>
          <p className="hero-description">
            Open real pages in the pinned tutor and classroom applications. This foundation
            is navigation, not an embedded or merged runtime.
          </p>
          <div className="hero-actions">
            <a className="primary-action" href={linkFor(config.deeptutor, '/chat')} target="_blank" rel="noopener noreferrer">
              Open tutor chat <span aria-hidden="true">↗</span>
            </a>
            <a className="secondary-action" href={linkFor(config.openmaic, '/')} target="_blank" rel="noopener noreferrer">
              Open classroom <span aria-hidden="true">↗</span>
            </a>
          </div>
        </div>
        <div className="hero-aside">
          <span className="eyebrow">CURRENT STATE</span>
          <strong>2 upstream apps</strong>
          <span>Separate origins and sign-ins</span>
          <div className="rule" />
          <strong>0 features merged</strong>
          <span>Integration and parity still require tests</span>
        </div>
      </div>

      <section className="notice" aria-label="Integration limitations">
        <div aria-hidden="true" className="notice-symbol">!</div>
        <div>
          <strong>Routing and identity are not unified yet.</strong>
          <p>
            Links below open the upstream apps directly on their configured origins.
            The proposed <code>/tutor</code> and <code>/classroom</code> path prefixes are
            unverified, and each app still handles its own account and model settings.
            No iframes or provider configuration changes occur here.
          </p>
        </div>
      </section>

      <section className="section" aria-labelledby="services-heading">
        <div className="section-heading">
          <div>
            <p className="eyebrow">READ-ONLY LIVE CHECK</p>
            <h2 id="services-heading">Service responses</h2>
          </div>
          <a className="refresh-link" href="/" aria-label="Reload page and recheck upstream services">Recheck now ↻</a>
        </div>
        <div className="health-grid">
          {checks.upstreams.map((result) => <HealthCard result={result} key={result.id} />)}
        </div>
        <p className="hint">
          Checked {checks.checkedAt}. An HTTP response does not mean model access, login,
          generation, skills, or full feature parity works. Status JSON: <a href="/api/upstream-status">/api/upstream-status</a>.
        </p>
      </section>

      <section className="section" aria-labelledby="areas-heading">
        <div className="section-heading">
          <div>
            <p className="eyebrow">PINNED UPSTREAM PAGES</p>
            <h2 id="areas-heading">Choose a workspace</h2>
          </div>
        </div>
        <div className="area-grid">
          {navigation.map((section) => (
            <section className="area" key={section.id} aria-labelledby={`${section.id}-heading`}>
              <div className="area-header">
                <div className={`area-symbol area-symbol-${section.id}`} aria-hidden="true">
                  {section.id === 'tutor' ? 'T' : 'C'}
                </div>
                <div>
                  <h3 id={`${section.id}-heading`}>{section.heading}</h3>
                  <p>{section.description}</p>
                </div>
              </div>
              <div className="entries">
                {section.entries.map((entry) => (
                  <a className="entry" key={entry.path} href={linkFor(config[section.app], entry.path)}
                    target="_blank" rel="noopener noreferrer" aria-label={`${entry.label}, opens ${section.heading} in another tab`}>
                    <span><strong>{entry.label}</strong><small>{entry.summary}</small></span>
                    <span className="entry-arrow" aria-hidden="true">↗</span>
                  </a>
                ))}
              </div>
            </section>
          ))}
        </div>
      </section>

      <section className="skills-strip" aria-label="Skills entry point">
        <div>
          <p className="eyebrow">SKILLS WORKSTREAM</p>
          <h2>Skills belong in this workspace.</h2>
          <p>The unified Skills Hub is not yet connected. You can reach the existing DeepTutor skill manager now.</p>
        </div>
        <a className="secondary-action" href="/skills">View Skills status →</a>
      </section>
    </Frame>
  );
}
