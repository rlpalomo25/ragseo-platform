import { GeneralSettings } from "@/components/settings/EditableSettings";
import { SettingsShell } from "@/components/settings/SettingsShell";

export default function GeneralSettingsPage() {
  return (
    <SettingsShell
      title="General"
      description="Workspace labels and date defaults. Product identity and backend configuration stay fixed."
    >
      <GeneralSettings />
    </SettingsShell>
  );
}
