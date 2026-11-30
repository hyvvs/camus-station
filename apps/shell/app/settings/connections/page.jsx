import { Frame } from "../../../components/frame.jsx";
import { Connections } from "../../../components/connections.jsx";
import { SettingsNavigation } from "../../../components/settings-navigation.jsx";
import { readConfig } from "../../../lib/config.mjs";
import { tutorLink, classroomLink } from "../../../lib/navigation.mjs";
export const dynamic="force-dynamic";
export default function ConnectionSettings(){const config=readConfig();return <Frame config={config} active="settings"><div className="workspace-settings glass"><SettingsNavigation config={config} active="connections"/><section className="workspace-settings-content"><header className="settings-page-heading"><span className="eyebrow">WORKSPACE SETTINGS</span><h1>Connections &amp; models</h1><p className="muted">Choose how your learning tools access AI</p></header><Connections tutorSettings={tutorLink(config,"providers")} classroomSettings={classroomLink(config,"models")}/></section></div></Frame>;}
