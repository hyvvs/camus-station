import { createRoot } from "react-dom/client";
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
  document.documentElement.dataset.mergeDesktopReady = "true";
}
start().catch(() => {
  // Native tools stay usable if the optional chrome service is temporarily unavailable.
  document.documentElement.dataset.mergeDesktopReady = "failed";
});
