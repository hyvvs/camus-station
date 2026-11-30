import { redirect } from "next/navigation";
import { readConfig } from "../../../lib/config.mjs";
import { settingsHref, SETTINGS_ROUTES } from "../../../lib/settings.mjs";
export const dynamic="force-dynamic";
export default function AppearanceSettings() { redirect(settingsHref(SETTINGS_ROUTES.find(row=>row.id==="tutor-appearance"),readConfig())); }
