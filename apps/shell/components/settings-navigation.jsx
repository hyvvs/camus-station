import { Palette, Settings2, Plug, Bot, Shapes, Folder, Network } from "lucide-react";
import { tutorLink } from "../lib/navigation.mjs";
export function SettingsNavigation({ config, active }) {
  const entries = [
    ["general","General",Settings2,tutorLink(config,"settings")],
    ["appearance","Appearance",Palette,"/settings/appearance"],
    ["connections","Connections & models",Plug,"/settings/connections"],
    ["tools","Agents & tools",Bot,tutorLink(config,"tools")],
    ["skills","Skills",Shapes,"/skills"],
    ["workspace","Workspace",Folder,tutorLink(config,"workspace-settings")],
    ["network","Network & access",Network,tutorLink(config,"auth-settings")],
  ];
  return <nav className="workspace-settings-nav" aria-label="Settings categories"><strong>Settings</strong>{entries.map(([id,label,Icon,href]) => <a key={id} href={href} aria-current={active===id ? "page" : undefined} className={active===id ? "selected" : ""}><Icon size={17}/><span>{label}</span></a>)}</nav>;
}
