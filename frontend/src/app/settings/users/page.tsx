import { UsersContent } from "@/app/admin/users/page";
import { AuditLogPanel } from "@/components/settings/AuditLogPanel";
import { SettingsShell } from "@/components/settings/SettingsShell";

export default function UsersAndAuditPage() {
  return (
    <SettingsShell
      title="Users & audit"
      description="Manage accounts and review the recorded administrative action trail."
    >
      <div className="space-y-5">
        <UsersContent />
        <AuditLogPanel />
      </div>
    </SettingsShell>
  );
}
