import { SettingsShell } from "@/components/settings/SettingsShell";
import { WorkflowSettings } from "@/components/settings/EditableSettings";

export default function WorkflowSettingsPage() {
  return (
    <SettingsShell
      title="Writing workflow"
      description="Defaults for new drafting jobs. Individual jobs can still override these values."
    >
      <WorkflowSettings />
    </SettingsShell>
  );
}
