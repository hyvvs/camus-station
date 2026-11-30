import { Frame } from '../../components/frame.jsx';
import { SkillChat } from '../../components/skill-chat.jsx';
import { readConfig } from '../../lib/config.mjs';
import { tutorLink } from '../../lib/navigation.mjs';
export const dynamic = 'force-dynamic';
export default function SkillChatPage() {
  const config = readConfig();
  return <Frame config={config} active="skill-chat">
    <SkillChat settingsUrl="/settings/connections" tutorUrl={tutorLink(config, 'chat')}/>
  </Frame>;
}
