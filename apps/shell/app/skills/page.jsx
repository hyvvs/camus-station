import { SkillLibrary } from '../../components/skill-library.jsx';
import { SETTINGS_ROUTES, settingsHref } from '../../lib/settings.mjs';
import { Frame } from '../../components/frame.jsx';
import { readConfig } from '../../lib/config.mjs';
import { tutorLink } from '../../lib/navigation.mjs';
export const dynamic = 'force-dynamic';
export default function SkillsPage() {
  const config = readConfig();
  if (config.continuousFrontend) {
    const classroom = SETTINGS_ROUTES.find(row => row.id === "classroom-skills");
    return <Frame config={config} active="skills">
      <SkillLibrary classroomHref={settingsHref(classroom, config)} learningHref={tutorLink(config, "learning")}/>
    </Frame>;
  }
  return <Frame config={config} active="skills">
    <div className="page-heading"><p className="eyebrow">LEARNING TOOLS</p><h1>Skills</h1><p>Choose a learning method for your next conversation.</p></div>
    <div className="learning-grid">
      <a className="learning-card" href="/skill-chat?start=socratic"><div className="learning-icon green">S</div><div><h3>Socratic tutor</h3><p>Ask one question at a time, check understanding, and build toward mastery.</p></div><span>Start a conversation →</span></a>
      <a className="learning-card" href={tutorLink(config, 'learning')}><div className="learning-icon teal">T</div><div><h3>Learning library</h3><p>Explore the tutor workspace and its available learning tools.</p></div><span>Open library →</span></a>
    </div>
  </Frame>;
}
