import SettingsPageContent from "@tutor/components/settings/SettingsPageContent";

// Same component and native form state, with a collision-free public URL.
export default function StationSettingsContent({section,...props}) {
  return <SettingsPageContent {...props} section={section==="provider-profiles"?"connections":section}/>;
}
