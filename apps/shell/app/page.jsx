import { Frame } from '../components/frame.jsx';
import { readConfig } from '../lib/config.mjs';
import { tutorLink, classroomLink } from '../lib/navigation.mjs';

export const dynamic = 'force-dynamic';

export default function Home() {
  const config = readConfig();
  return <Frame config={config}>
    <section className="welcome">
      <div className="welcome-content"><p className="eyebrow">YOUR LEARNING SPACE</p>
        <h1>Make sense of<br/><em>something new.</em></h1>
        <p>Explore a question, work through a difficult idea, or build an interactive lesson. Choose how you want to learn today.</p>
        <div className="hero-actions"><a className="primary-action" href="/skill-chat">Start learning <span aria-hidden="true">→</span></a>
          <a className="secondary-action" href="/skills">Explore skills</a></div>
      </div>
      <div className="welcome-art" aria-hidden="true">
        <svg viewBox="0 0 310 235" role="presentation">
          <path d="M155 30c-25-19-70-24-117-10v152c48-12 88-6 117 15 29-21 69-27 117-15V20c-47-14-92-9-117 10Z" fill="#f7fbf5" stroke="#6b9c87" strokeWidth="2"/>
          <path d="M155 30v157M64 63c29-5 52-1 70 10M64 86c29-5 52-1 70 10M64 109c29-5 52-1 70 10M176 73c18-11 41-15 70-10M176 96c18-11 41-15 70-10M176 119c18-11 41-15 70-10" fill="none" stroke="#8db7a1" strokeWidth="2" strokeLinecap="round"/>
          <circle cx="234" cy="40" r="29" fill="#d7e6a7"/><path d="M234 25v30m-15-15h30" stroke="#52705a" strokeWidth="2" strokeLinecap="round"/>
          <path d="M39 192c45-12 89-7 116 13 28-20 71-25 116-13" fill="none" stroke="#5d8974" strokeWidth="2" strokeLinecap="round"/>
        </svg>
      </div>
    </section>
    <section className="section workspace-section">
      <div className="section-heading"><div><p className="eyebrow">CHOOSE YOUR APPROACH</p><h2>Ways to learn</h2></div></div>
      <div className="learning-grid">
        <a className="learning-card" href="/skill-chat"><div className="learning-icon green">S</div><div><h3>Socratic tutor</h3><p>Develop understanding through guided questions and practice.</p></div><span>Start a conversation →</span></a>
        <a className="learning-card" href={tutorLink(config, 'chat')}><div className="learning-icon teal">T</div><div><h3>Tutor chat</h3><p>Ask questions and explore ideas with DeepTutor.</p></div><span>Open tutor →</span></a>
        <a className="learning-card" href={classroomLink(config)}><div className="learning-icon blue">C</div><div><h3>Classroom</h3><p>Create and explore interactive lessons with OpenMAIC.</p></div><span>Open classroom →</span></a>
      </div>
    </section>
    <section className="quick-section">
      <div><p className="eyebrow">YOUR TOOLS</p><h2>Keep learning.</h2><p>Open your learning materials or choose a model for your tutor.</p></div>
      <div className="quick-links"><a className="secondary-action" href={tutorLink(config, 'learning')}>Learning library →</a><a className="secondary-action" href={tutorLink(config, 'settings')}>Model settings →</a></div>
    </section>
  </Frame>;
}
