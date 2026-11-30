import { Frame } from "../../../components/frame.jsx";
import { AppearancePanel } from "../../../components/appearance.jsx";
import { readConfig } from "../../../lib/config.mjs";
import { SettingsNavigation } from "../../../components/settings-navigation.jsx";
export const dynamic = "force-dynamic";
export default function AppearanceSettings() {
  const config = readConfig();
  return <Frame config={config} active="settings"><div className="workspace-settings glass">
    <SettingsNavigation config={config} active="appearance"/>
    <section className="workspace-settings-content"><header className="settings-page-heading"><span className="eyebrow">WORKSPACE SETTINGS</span><h1>Appearance</h1><p className="muted">Themes, backgrounds, glass and code colours</p></header><AppearancePanel/></section>
  </div></Frame>;
}
