import { ReportingSettings } from "@/components/settings/EditableSettings";
import { SettingsShell } from "@/components/settings/SettingsShell";

export default function ReportingSettingsPage() {
  return (
    <SettingsShell
      title="Reporting defaults"
      description="Default source properties, range and data state. Measured and estimated signals remain separate."
    >
      <ReportingSettings />
    </SettingsShell>
  );
}
