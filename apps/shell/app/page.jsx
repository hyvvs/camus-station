import { Frame } from "../components/frame.jsx";
import { HomeDashboard } from "../components/home-dashboard.jsx";
import { readConfig } from "../lib/config.mjs";
import { tutorLink, classroomLink } from "../lib/navigation.mjs";
export const dynamic = "force-dynamic";
export default function Home() {
  const config = readConfig();
  return (
    <Frame config={config}>
      <HomeDashboard
        tutorUrl={tutorLink(config, "chat")}
        classroomUrl={classroomLink(config)}
        libraryUrl={tutorLink(config, "learning")}
        settingsUrl={tutorLink(config, "settings")}
      />
    </Frame>
  );
}
