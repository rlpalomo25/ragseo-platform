import { AccessibilitySettings } from "@/components/settings/AccessibilitySettings";
import { SettingsShell } from "@/components/settings/SettingsShell";

export default function AccessibilitySettingsPage() {
  return (
    <SettingsShell
      title="Accessibility & display"
      description="Per-admin-browser display choices. No colour or contrast overrides are available."
    >
      <AccessibilitySettings />
    </SettingsShell>
  );
}
