"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { AppShell } from "@/components/layout/AppShell";

const SECTIONS = [
  { href: "/settings/general", label: "General" },
  { href: "/settings/reporting", label: "Reporting defaults" },
  { href: "/settings/sources", label: "Source status" },
  { href: "/settings/accessibility", label: "Accessibility & display" },
  { href: "/settings/workflow", label: "Writing workflow" },
  { href: "/settings/users", label: "Users & audit" },
  { href: "/settings/system", label: "System health" },
];

interface SettingsShellProps {
  title: string;
  description: string;
  children: React.ReactNode;
}

/** Admin-only page frame with a visible, keyboard-navigable settings sub-nav. */
export function SettingsShell({ title, description, children }: SettingsShellProps) {
  const pathname = usePathname();
  return (
    <AppShell requireAdmin eyebrow="Settings" title={title} description={description}>
      <nav aria-label="Settings sections" className="settings-subnav mb-6">
        <ul className="flex flex-wrap gap-2">
          {SECTIONS.map((section) => {
            const active = pathname === section.href;
            return (
              <li key={section.href}>
                <Link
                  href={section.href}
                  aria-current={active ? "page" : undefined}
                  className={`flex min-h-11 items-center rounded-chip border px-3 text-xs font-medium transition-colors duration-150 hover:bg-raised hover:text-ink motion-reduce:transition-none ${
                    active
                      ? "border-line-soft bg-raised text-ink"
                      : "border-transparent text-muted"
                  }`}
                >
                  {section.label}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
      {children}
    </AppShell>
  );
}
