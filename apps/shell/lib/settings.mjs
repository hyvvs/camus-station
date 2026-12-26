import routes from "./settings-routes.json" with { type: "json" };
export const SETTINGS_ROUTES = Object.freeze(routes.map(row => Object.freeze(row)));
export function settingsHref(row, config, shell = "", engine = "shell") {
  if (row.engine === "shell") return shell + row.path + (row.id==="skill-permissions" ? "#skill-permissions" : "");
  // The host and the native editor both own /settings/connections.
  if (config.continuousFrontend && row.id === "tutor-connections") return "/settings/provider-profiles";
  if (config.continuousFrontend) return row.engine === "classroom" ? "/classroom" + row.path.slice(1) : row.path;
  const origin = row.engine === "tutor" ? config.deeptutor : config.openmaic;
  if (row.engine === engine || !config.skillsGatewayEndpoint) return new URL(row.path, origin).href;
  return new URL("/gateway/auth/sso/start?target=" + row.engine + "&dest=settings-" + row.section, origin).href;
}
export function settingsGroups({query="",engine="shell",available,nativeSearch={}}={}) {
  const needle=query.trim().toLocaleLowerCase();
  const allowed=available ? new Set(available) : null;
  const groups=new Map();
  for(const row of SETTINGS_ROUTES){
    if(row.alias)continue;
    if(allowed && row.engine===engine && !allowed.has(row.section))continue;
    if(needle && ![row.label,row.group,row.keywords,row.section,row.engine===engine?nativeSearch[row.section]:""].join(" ").toLocaleLowerCase().includes(needle))continue;
    if(!groups.has(row.group))groups.set(row.group,[]);
    groups.get(row.group).push(row);
  }
  return [...groups].map(([label,entries])=>({label,entries}));
}
