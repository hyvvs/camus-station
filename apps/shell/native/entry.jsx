import { createRoot } from "react-dom/client";
import { NativeChatSkills } from "../components/native-chat-skills.jsx";
import { BrandSignature } from "../components/brand.jsx";
import { SettingsNavigation } from "../components/settings-navigation.jsx";
import { SETTINGS_ROUTES } from "../lib/settings.mjs";
import { AppearancePanel } from "../components/appearance.jsx";
import { Desktop } from "../components/desktop.jsx";
import { desktopNavigation } from "../lib/navigation.mjs";
import { nativeNavigationHref, nativeRoute } from "../lib/native-navigation.mjs";
import { gatewayGet } from "../lib/gateway.mjs";

// Own React root: never reparent or replace native React-owned content.
async function start() {
  if (document.getElementById("merge-desktop-root") || !document.documentElement.dataset.mergeNative) return;
  const context = await gatewayGet("/desktop");
  const config = { deeptutor: context.origins.tutor, openmaic: context.origins.classroom, skillsGatewayEndpoint: true };
  const shell = context.origins.shell;
  const { links, tools } = desktopNavigation(config, shell);
  const node = document.createElement("div"); node.id = "merge-desktop-root";
  document.body.append(node);
  const root = createRoot(node);
  const chatNode=document.createElement("div");chatNode.id="camus-chat-skills-root";document.body.append(chatNode);
  const chatRoot=createRoot(chatNode);
  let classroomSettings=false;
  function render() {
    const path = location.pathname;
    const chatMatch=document.documentElement.dataset.mergeNative==="tutor" && path.match(/^\/chat(?:\/([A-Za-z0-9_-]+))?$/);
    document.documentElement.toggleAttribute("data-camus-chatbar",!!chatMatch);
    chatRoot.render(chatMatch?<NativeChatSkills key={path} sessionId={chatMatch[1]||null} shell={shell}/>:null);
    const route = nativeRoute(document.documentElement.dataset.mergeNative, path, classroomSettings);
    const local = href => document.documentElement.dataset.camusRouterReady === "true" ? nativeNavigationHref(document.documentElement.dataset.mergeNative, href, context.origins, location.href) || href : href;
    const hostLinks = Object.fromEntries(Object.entries(links).map(([id, href]) => [id, local(href)]));
    root.render(<Desktop native active={route.active} pageTitle={route.title} links={hostLinks} tools={tools.map(tool => ({...tool, href:local(tool.href)}))} />);
  }
  render();
  window.addEventListener("popstate", render);
  window.addEventListener("camus:router-ready", render);
  // Observe native SPA location changes without patching its router/history methods.
  let previous = location.pathname + location.search + location.hash;
  setInterval(() => { const here = location.pathname + location.search + location.hash; if (previous !== here) { previous = here; render(); readIntent(); } }, 400);
  // Bubble phase: the original workspace/draft guards and appearance flush run first.
  document.addEventListener("click", event => {
    const anchor = event.target.closest?.("#merge-desktop-root a[href]");
    if (!anchor || event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || anchor.target || anchor.hasAttribute("download")) return;
    const href = nativeNavigationHref(document.documentElement.dataset.mergeNative, anchor.getAttribute("href"), context.origins, location.href);
    if (!href) return;
    const navigation = new CustomEvent("camus:navigate", { cancelable: true, detail: href });
    if (!window.dispatchEvent(navigation)) {
      event.preventDefault();
      window.dispatchEvent(new Event("merge-desktop:navigated"));
    }
  });
  const slots = new Map();
  let intent=null, settingsOpened=false, hadSettings=false;
  function readIntent(){
    if(document.documentElement.dataset.mergeNative!=="classroom")return;
    const section=location.hash==="#models"?"model-services":location.hash.startsWith("#settings/")?location.hash.slice(10):null;
    if(section && SETTINGS_ROUTES.some(row=>row.engine==="classroom" && row.section===section)){intent=section;settingsOpened=false;mountSlots();}
    else if(hadSettings)window.dispatchEvent(new CustomEvent("camus:settings-navigate",{detail:{engine:"classroom",close:true}}));
  }
  function mountSlots() {
    for (const [slot,entry] of slots) if (!slot.isConnected) { entry.root.unmount(); slots.delete(slot); }
    const classroomSlot=document.querySelector('[data-merge-slot="settings-navigation"][data-settings-engine="classroom"]');
    if(classroomSettings!==!!classroomSlot){classroomSettings=!!classroomSlot;render();}
    const background=document.getElementById("merge-native-content");
    if(document.documentElement.dataset.mergeNative==="classroom" && background)background.inert=!!classroomSlot && !background.contains(classroomSlot);
    if(!classroomSlot && hadSettings && !intent){hadSettings=false;if(location.hash.startsWith("#settings/"))history.replaceState(history.state,"",location.pathname+location.search);}
    if(intent){
      if(!classroomSlot){const gear=document.querySelector(".home-desktop-settings button");if(gear && !settingsOpened){settingsOpened=true;gear.click();}}
      else {
        const event=new CustomEvent("camus:settings-navigate",{cancelable:true,detail:{engine:"classroom",section:intent}});
        if(!window.dispatchEvent(event)){history.replaceState(history.state,"",location.pathname+location.search+"#settings/"+intent);intent=null;}
      }
    }
    document.querySelectorAll('[data-merge-slot="appearance"], [data-merge-slot="brand"], [data-merge-slot="settings-navigation"]').forEach(slot => {
      let entry=slots.get(slot);
      if(!entry){entry={root:createRoot(slot),signature:null};slots.set(slot,entry);}
      const signature=[slot.dataset.mergeSlot,slot.dataset.settingsEngine,slot.dataset.settingsActive,slot.dataset.settingsAvailable,slot.dataset.settingsSearch,slot.dataset.settingsBusy,slot.dataset.settingsEngine==="classroom"?location.hash:""].join("|");
      if(entry.signature===signature)return;
      entry.signature=signature;
      if(slot.dataset.mergeSlot==="settings-navigation"){
        const engine=slot.dataset.settingsEngine,section=slot.dataset.settingsActive;
        const active=SETTINGS_ROUTES.find(row=>row.engine===engine && row.section===section)?.id;
        let available,nativeSearch;try{available=JSON.parse(slot.dataset.settingsAvailable);nativeSearch=JSON.parse(slot.dataset.settingsSearch||"{}");}catch{available=[];nativeSearch={};}
        entry.root.render(<SettingsNavigation config={config} shell={shell} engine={engine} active={active} available={available} nativeSearch={nativeSearch} notice={slot.dataset.settingsBusy==="true" ? "Saving changes. Navigation will be available when saving finishes." : engine==="classroom" && location.hash.startsWith("#settings/") && !available.includes(location.hash.slice(10)) ? "This section is unavailable in this workspace. Choose another section." : undefined} onNavigate={(row,href)=>{
          const event=new CustomEvent("camus:settings-navigate",{cancelable:true,detail:{engine:row.engine,section:row.section,href}});
          if(!window.dispatchEvent(event)){if(engine==="classroom"){history.pushState(history.state,"",location.pathname+location.search+"#settings/"+row.section);mountSlots();}return false;}
        }}/>);
        slot.dataset.camusMounted="true";
        if(engine==="classroom"){hadSettings=true;if(!intent && location.hash.startsWith("#settings/") && available.includes(location.hash.slice(10)))history.replaceState(history.state,"",location.pathname+location.search+"#settings/"+section);}
      }else entry.root.render(slot.dataset.mergeSlot === "brand" ? <BrandSignature home={shell}/> : <AppearancePanel/>);
    });
  }
  const observer=new MutationObserver(mountSlots); observer.observe(document.body,{childList:true,subtree:true,attributes:true,attributeFilter:["data-settings-active","data-settings-available","data-settings-search","data-settings-busy"]});
  mountSlots();readIntent();
  window.addEventListener("hashchange",readIntent);window.addEventListener("popstate",readIntent);
  window.addEventListener("merge-desktop:theme-applied", event => {
    if (document.documentElement.dataset.mergeNative === "tutor") window.dispatchEvent(new CustomEvent("deeptutor:code-block-settings", { detail: { codeBlockTheme: event.detail.editorTheme } }));
  });
  document.documentElement.dataset.mergeDesktopReady = "true";
}
start().catch(() => {
  // Native tools stay usable if the optional chrome service is temporarily unavailable.
  document.documentElement.dataset.mergeDesktopReady = "failed";
});
