import { desktopNavigation } from "../lib/navigation.mjs";
import { Desktop } from "./desktop.jsx";

export function Frame({ config, active = "home", children }) {
  return <Desktop active={active} {...desktopNavigation(config)}>{children}</Desktop>;
}
