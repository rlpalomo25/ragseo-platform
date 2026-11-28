"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "@/lib/hooks/useAuth";
import { useTheme } from "@/lib/hooks/useTheme";
import { Icon } from "@/components/ui/Icon";
import { StatusChip } from "@/components/ui/StatusChip";

const labels: Record<string, string> = {
  docs: "Doctrine",
  exports: "Weekly Exports",
  jobs: "Pipeline",
  learning: "Performance",
  reporting: "Reporting",
  agents: "Agents",
  ingest: "Data Ingest",
  admin: "Administration",
  users: "Users",
};

interface HeaderProps {
  onOpenNav: () => void;
}

export function Header({ onOpenNav }: HeaderProps) {
  const { user, logout } = useAuth();
  const { dark, toggle } = useTheme();
  const pathname = usePathname();
  const segments = pathname.split("/").filter(Boolean);
  const crumbs = segments.map((segment, index) => ({
    label: labels[segment] ?? (index > 0 && segment.length > 8 ? "Detail" : segment.replace(/[-_]/g, " ")),
    href: "/" + segments.slice(0, index + 1).join("/"),
  }));

  return (
    <header className="sticky top-0 z-20 flex h-16 items-center justify-between gap-4 border-b border-line bg-surface px-4 sm:px-6">
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          onClick={onOpenNav}
          aria-label="Open navigation"
          className="flex h-11 w-11 items-center justify-center rounded-chip text-muted hover:bg-raised hover:text-ink lg:hidden"
        >
          <Icon name="menu" />
        </button>
        <nav aria-label="Breadcrumb" className="min-w-0">
          <ol className="flex items-center gap-1.5 text-xs text-muted">
            <li><Link href="/" className="hover:text-ink">Home</Link></li>
            {crumbs.map((crumb, index) => (
              <li key={crumb.href} className="flex items-center gap-1.5">
                <Icon name="chevron-right" className="h-3.5 w-3.5" />
                {index === crumbs.length - 1 ? (
                  <span aria-current="page" className="truncate font-medium capitalize text-ink">{crumb.label}</span>
                ) : (
                  <Link href={crumb.href} className="truncate hover:text-ink">{crumb.label}</Link>
                )}
              </li>
            ))}
          </ol>
        </nav>
      </div>

      <div className="flex shrink-0 items-center gap-2 sm:gap-3">
        <button
          type="button"
          onClick={toggle}
          aria-label={dark ? "Switch to light mode" : "Switch to dark mode"}
          className="flex h-11 w-11 items-center justify-center rounded-chip text-muted hover:bg-raised hover:text-ink"
        >
          <Icon name={dark ? "sun" : "moon"} />
        </button>
        {user && (
          <>
            <span className="hidden text-sm text-ink sm:inline">{user.username}</span>
            <StatusChip variant={user.role === "admin" ? "accent" : "neutral"}>{user.role}</StatusChip>
            <button
              type="button"
              onClick={logout}
              className="min-h-11 rounded-chip border border-line px-3 text-xs font-semibold text-muted hover:bg-raised hover:text-ink"
            >
              Sign out
            </button>
          </>
        )}
      </div>
    </header>
  );
}
