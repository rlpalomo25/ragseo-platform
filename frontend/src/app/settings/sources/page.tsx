import { SettingsShell } from "@/components/settings/SettingsShell";
import { SourceStatus } from "@/components/settings/SourceStatus";

export default function SourceStatusPage() {
  return (
    <SettingsShell
      title="Source status"
      description="Read-only connection health derived from backend config. Credentials and switches are never shown here."
    >
      <SourceStatus />
    </SettingsShell>
  );
}
