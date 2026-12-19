import { desktopNavigation } from "../lib/navigation.mjs";
import { FrameBoundary } from "./frame-boundary.jsx";

export function Frame({ config, active = "home", children }) {
  return <FrameBoundary active={active} navigation={desktopNavigation(config)}>{children}</FrameBoundary>;
}
