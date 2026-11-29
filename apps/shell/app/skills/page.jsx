import { Frame } from '../../components/frame.jsx';
import { readConfig } from '../../lib/config.mjs';
import { linkFor } from '../../lib/navigation.mjs';

export const dynamic = 'force-dynamic';

export const metadata = {
  title: 'Skills status • Learning workspace',
};

export default function SkillsPage() {
  const config = readConfig();
  return (
    <Frame config={config} active="skills">
      <div className="page-heading">
        <p className="eyebrow">SKILLS / FOUNDATION</p>
        <h1>Skills integration</h1>
        <p>Find the real upstream entry now; a shared Skills Hub and gateway contract still need implementation and verification.</p>
      </div>
      <section className="notice" aria-label="Skills Hub connection state">
        <div aria-hidden="true" className="notice-symbol">!</div>
        <div>
          <strong>Skills Hub not connected</strong>
          <p>
            This shell does not list, install, execute, authorize or sync skills.
            It does not claim that the gateway, sandbox runner, permissions, starter packs
            or persistent skill chats are operational.
          </p>
        </div>
      </section>
      <div className="area-grid skills-areas">
        <section className="area">
          <div className="area-header">
            <div className="area-symbol area-symbol-tutor" aria-hidden="true">T</div>
            <div>
              <h2>Upstream skill manager</h2>
              <p>Real DeepTutor route • separate session</p>
            </div>
          </div>
          <div className="inside-card">
            <p>DeepTutor provides its own skill management page. It is not the shared Skills Hub.</p>
            <a className="primary-action" href={linkFor(config.deeptutor, '/space/skills')} target="_blank" rel="noopener noreferrer">
              Open DeepTutor skills ↗
            </a>
          </div>
        </section>
        <section className="area">
          <div className="area-header">
            <div className="area-symbol area-symbol-classroom" aria-hidden="true">G</div>
            <div>
              <h2>Gateway connection</h2>
              <p>Future Skills Hub contract</p>
            </div>
          </div>
          <div className="inside-card">
            {config.skillsGatewayEndpoint ? (
              <>
                <p>Operator-configured endpoint (display-only, not probed or wired):</p>
                <code className="endpoint">{config.skillsGatewayEndpoint}</code>
              </>
            ) : (
              <p>No gateway endpoint has been configured. Set <code>SHELL_SKILLS_GATEWAY_URL</code> to display an explicit endpoint once a gateway contract exists.</p>
            )}
            <p className="hint">No gateway credentials or network requests are sent from this page.</p>
          </div>
        </section>
      </div>
      <p className="hint">
        The complete Skills Hub, universal compatibility and native-usage parity remain required;
        showing a link here does not satisfy those acceptance tests.
      </p>
    </Frame>
  );
}
