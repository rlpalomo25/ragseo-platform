import { SettingsShell } from "@/components/settings/SettingsShell";
import { SystemStatus } from "@/components/settings/SystemStatus";

export default function SystemHealthPage() {
  return (
    <SettingsShell
      title="System health"
      description="Read-only runtime snapshot. Kill switches, credentials and approval flags live in backend config."
    >
      <SystemStatus />
    </SettingsShell>
  );
}
