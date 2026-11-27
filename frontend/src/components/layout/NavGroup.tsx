"use client";

import Link from "next/link";
import { useEffect, useId, useState } from "react";
import { Icon, type IconName } from "@/components/ui/Icon";

export interface NavChild {
  href: string;
  label: string;
  icon: IconName;
}

interface NavGroupProps {
  label: string;
  icon: IconName;
  items: NavChild[];
  isActive: (href: string) => boolean;
  onNavigate: () => void;
}

/** Accessible accordion group with subtle, reduced-motion-safe animation. */
export function NavGroup({ label, icon, items, isActive, onNavigate }: NavGroupProps) {
  const [open, setOpen] = useState(() => items.some((item) => isActive(item.href)));
  const panelId = useId();
  const groupActive = items.some((item) => isActive(item.href));

  useEffect(() => {
    if (groupActive) setOpen(true);
  }, [groupActive]);

  return (
    <div>
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-expanded={open}
        aria-controls={panelId}
        className={`relative flex min-h-11 w-full items-center gap-3 rounded-chip px-3 text-sm font-medium transition-colors hover:bg-raised ${
          groupActive ? "text-accent" : "text-muted hover:text-ink"
        }`}
      >
        {groupActive && (
          <span aria-hidden="true" className="absolute left-0 top-2 h-7 w-0.5 rounded-full bg-accent" />
        )}
        <Icon name={icon} className="h-5 w-5 shrink-0" />
        <span className="flex-1 text-left">{label}</span>
        <Icon
          name="chevron-down"
          className={`h-4 w-4 shrink-0 transition-transform duration-200 motion-reduce:transition-none ${
            open ? "rotate-180" : ""
          }`}
        />
      </button>

      <div
        id={panelId}
        aria-hidden={!open}
        className={`grid transition-[grid-template-rows,opacity] duration-200 ease-out motion-reduce:transition-none ${
          open ? "grid-rows-[1fr] opacity-100" : "pointer-events-none grid-rows-[0fr] opacity-0"
        }`}
      >
        <div className="overflow-hidden">
          <div className="ml-4 space-y-1 border-l border-line pl-3 pt-1">
            {items.map((item) => {
              const active = isActive(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  tabIndex={open ? undefined : -1}
                  onClick={() => { onNavigate(); }}
                  aria-current={active ? "page" : undefined}
                  className={`flex min-h-11 items-center gap-2 rounded-chip px-2 text-xs font-medium transition-colors hover:bg-raised hover:text-ink ${
                    active ? "bg-raised text-accent" : "text-muted"
                  }`}
                >
                  <Icon name={item.icon} className="h-4 w-4 shrink-0" />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
