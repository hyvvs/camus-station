import { createRoot } from "react-dom/client";
import { BrandSignature } from "../components/brand.jsx";
import { AppearancePanel } from "../components/appearance.jsx";
import { Desktop } from "../components/desktop.jsx";
import { desktopNavigation } from "../lib/navigation.mjs";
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
  function render() {
    const path = location.pathname;
    const active = document.documentElement.dataset.mergeNative === "classroom" ? "classroom"
      : path.startsWith("/settings") ? "settings" : path.startsWith("/learning") ? "library" : "chat";
    root.render(<Desktop native active={active} links={links} tools={tools} />);
  }
  render();
  window.addEventListener("popstate", render);
  // Observe native SPA location changes without patching its router/history methods.
  let previous = location.pathname;
  setInterval(() => { if (previous !== location.pathname) { previous = location.pathname; render(); } }, 400);
  const slots = new Map();
  let modelsIntent=location.hash==="#models" && document.documentElement.dataset.mergeNative==="classroom", settingsOpened=false;
  function mountSlots() {
    // Invoke existing native controls for an allowlisted desktop destination.
    if(modelsIntent){
      const gear=document.querySelector(".home-desktop-settings button");
      if(gear && !settingsOpened){settingsOpened=true;gear.click();}
      const models=document.querySelector('[data-testid="settings-nav-model-services"]');
      if(models){modelsIntent=false;models.click();history.replaceState(history.state,"",location.pathname+location.search);}
    }
    for (const [slot,root] of slots) if (!slot.isConnected) { root.unmount(); slots.delete(slot); }
    document.querySelectorAll('[data-merge-slot="appearance"], [data-merge-slot="brand"]').forEach(slot => {
      if (!slots.has(slot)) { const root=createRoot(slot); slots.set(slot,root); root.render(slot.dataset.mergeSlot === "brand" ? <BrandSignature home={shell}/> : <AppearancePanel/>); }
    });
  }
  mountSlots();
  const observer=new MutationObserver(mountSlots); observer.observe(document.body,{childList:true,subtree:true});
  window.addEventListener("merge-desktop:theme-applied", event => {
    if (document.documentElement.dataset.mergeNative === "tutor") window.dispatchEvent(new CustomEvent("deeptutor:code-block-settings", { detail: { codeBlockTheme: event.detail.editorTheme } }));
  });
  document.documentElement.dataset.mergeDesktopReady = "true";
}
start().catch(() => {
  // Native tools stay usable if the optional chrome service is temporarily unavailable.
  document.documentElement.dataset.mergeDesktopReady = "failed";
});
