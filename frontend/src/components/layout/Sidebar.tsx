"use client";

import { usePathname, useSearchParams } from "next/navigation";
import { useEffect, useRef } from "react";
import { NavGroup, type NavChild } from "@/components/layout/NavGroup";
import { Icon, type IconName } from "@/components/ui/Icon";
import { useAuth } from "@/lib/hooks/useAuth";

interface NavDefinition {
  label: string;
  icon: IconName;
  items: NavChild[];
}

const navGroups: NavDefinition[] = [
  {
    label: "Zeus",
    icon: "eye",
    items: [
      { href: "/zeus", label: "Mission control", icon: "dashboard" },
      { href: "/zeus?step=approval", label: "Final judgement", icon: "check" },
      { href: "/zeus?step=export", label: "Export", icon: "download" },
    ],
  },
  {
    label: "Writer",
    icon: "write",
    items: [
      { href: "/jobs?new=1", label: "Write new article", icon: "write" },
      { href: "/jobs?view=rewrite", label: "ReWrite an old Article", icon: "rewrite" },
    ],
  },
  {
    label: "Calendar",
    icon: "clock",
    items: [
      { href: "/calendar", label: "View calendar", icon: "eye" },
      { href: "/calendar?new=1", label: "New entry", icon: "plus" },
    ],
  },
  {
    label: "Doctrine",
    icon: "docs",
    items: [{ href: "/docs", label: "Doctrine library", icon: "eye" }],
  },
  {
    label: "Reporting",
    icon: "dashboard",
    items: [
      { href: "/reporting/google-search-console", label: "Google Search Console", icon: "search" },
      { href: "/reporting/serp", label: "SERP", icon: "eye" },
      { href: "/reporting/google-analytics", label: "Google Analytics", icon: "learning" },
      { href: "/reporting/dataforseo", label: "DataForSEO", icon: "dashboard" },
      { href: "/reporting/ahrefs", label: "Ahrefs", icon: "link" },
      { href: "/reporting/also-asked", label: "AlsoAsked", icon: "docs" },
      { href: "/reporting/serper", label: "Serper.dev", icon: "search" },
      { href: "/reporting/visby", label: "Visby", icon: "eye" },
      { href: "/reporting/ubersuggest", label: "Ubersuggest", icon: "docs" },
    ],
  },
  {
    label: "Analysis",
    icon: "learning",
    items: [
      { href: "/analysis", label: "Analysis runs", icon: "dashboard" },
      { href: "/analysis#intel-pack-section", label: "Intel Pack", icon: "docs" },
      { href: "/analysis#router-decision-section", label: "Router Decision", icon: "pipeline" },
      { href: "/analysis#strategic-directives-section", label: "Strategist", icon: "learning" },
      { href: "/analysis#execution-plan-section", label: "Execution Plan", icon: "pipeline" },
    ],
  },
  {
    label: "Agents",
    icon: "agents",
    items: [{ href: "/agents", label: "Agents & chat", icon: "agents" }],
  },
];

const settingsGroups: NavDefinition[] = [
  {
    label: "Settings",
    icon: "settings",
    items: [
      { href: "/settings/general", label: "General", icon: "settings" },
      { href: "/settings/reporting", label: "Reporting defaults", icon: "learning" },
      { href: "/settings/sources", label: "Source status", icon: "eye" },
      { href: "/settings/accessibility", label: "Accessibility & display", icon: "sun" },
      { href: "/settings/workflow", label: "Writing workflow", icon: "write" },
      { href: "/settings/users", label: "Users & audit", icon: "users" },
      { href: "/settings/system", label: "System health", icon: "info" },
    ],
  },
];

interface SidebarProps {
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

export function Sidebar({ mobileOpen, onCloseMobile }: SidebarProps) {
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const drawerRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLElement | null>(null);
  const navigatingRef = useRef(false);
  const { user } = useAuth();
  const showSettings = user?.role === "admin";

  const isActive = (href: string) => {
    if (href.startsWith("/jobs?")) {
      if (pathname !== "/jobs") return false;
      if (href.includes("new=1")) return searchParams.get("new") === "1";
      if (href.includes("view=rewrite")) return searchParams.get("view") === "rewrite";
    }
    if (href.startsWith("/calendar?")) {
      if (pathname !== "/calendar") return false;
      if (href.includes("new=1")) return searchParams.get("new") === "1";
    }
    if (href === "/calendar") {
      return pathname === "/calendar" && searchParams.get("new") !== "1";
    }
    if (href.includes("#")) {
      return pathname === href.split("#")[0];
    }
    if (href === "/docs") return pathname === "/docs" || pathname.startsWith("/docs/");
    if (href.startsWith("/settings/")) return pathname === href;
    return pathname === href;
  };

  useEffect(() => {
    if (!mobileOpen) return;
    navigatingRef.current = false;
    triggerRef.current = document.querySelector<HTMLElement>('[aria-label="Open navigation"]');
    const first = drawerRef.current?.querySelector<HTMLElement>(
      'button:not([disabled]), a[href]:not([tabindex="-1"])'
    );
    requestAnimationFrame(() => first?.focus());
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") { onCloseMobile(); return; }
      if (e.key !== "Tab" || !drawerRef.current) return;
      const nodes = Array.from(
        drawerRef.current.querySelectorAll<HTMLElement>(
          'button:not([disabled]), a[href]:not([tabindex="-1"])'
        )
      );
      if (nodes.length === 0) return;
      const firstNode = nodes[0];
      const lastNode = nodes[nodes.length - 1];
      if (e.shiftKey && document.activeElement === firstNode) { e.preventDefault(); lastNode.focus(); }
      else if (!e.shiftKey && document.activeElement === lastNode) { e.preventDefault(); firstNode.focus(); }
    };
    document.addEventListener("keydown", onKeyDown);
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    const outside = Array.from(document.querySelectorAll<HTMLElement>("header, main"));
    const previousInert = outside.map((el) => el.hasAttribute("inert"));
    outside.forEach((el) => el.setAttribute("inert", ""));

    return () => {
      document.removeEventListener("keydown", onKeyDown);
      document.body.style.overflow = previousOverflow;
      outside.forEach((el, i) => { if (!previousInert[i]) el.removeAttribute("inert"); });
      if (!navigatingRef.current) triggerRef.current?.focus();
    };
  }, [mobileOpen, onCloseMobile]);

  const closeOnNavigate = () => {
    navigatingRef.current = true;
    onCloseMobile();
  };

  const renderContent = (navLabel: string, settingsLabel: string) => (
    <div className="flex min-h-full flex-col">
      <div className="brand-block">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src="/hephaestus-seo-engine-logo.jpg"
          alt=""
          aria-hidden="true"
          className="brand-mark"
        />
        <div>
          <p className="brand-name">Hephaestus: SEO Engine</p>
          <p className="text-xs leading-4 text-muted">Control Room</p>
        </div>
      </div>
      <nav aria-label={navLabel} className="control-nav flex-1">
        {navGroups.map((group) => (
          <NavGroup
            key={group.label}
            label={group.label}
            icon={group.icon}
            items={group.items}
            isActive={isActive}
            onNavigate={closeOnNavigate}
          />
        ))}
      </nav>
      {showSettings && (
        <div className="mt-auto border-t border-line-soft px-3 py-3">
          <nav aria-label={settingsLabel}>
            {settingsGroups.map((group) => (
              <NavGroup
                key={group.label}
                label={group.label}
                icon={group.icon}
                items={group.items}
                isActive={isActive}
                onNavigate={closeOnNavigate}
              />
            ))}
          </nav>
        </div>
      )}
    </div>
  );

  return (
    <>
      <aside className="control-sidebar sticky top-0 hidden h-screen w-60 shrink-0 flex-col overflow-y-auto lg:flex">
        {renderContent("Main navigation", "Settings navigation")}
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-black/70" onClick={onCloseMobile} aria-hidden="true" />
          <div
            ref={drawerRef}
            role="dialog"
            aria-modal="true"
            aria-label="Main navigation"
            className="control-sidebar absolute inset-y-0 left-0 w-72 max-w-[85vw] overflow-y-auto"
          >
            <button
              type="button"
              onClick={onCloseMobile}
              aria-label="Close navigation"
              className="absolute right-3 top-4 z-10 flex h-11 w-11 items-center justify-center rounded-chip text-muted hover:bg-raised hover:text-ink"
            >
              <Icon name="x" />
            </button>
            {renderContent("Mobile navigation", "Mobile settings navigation")}
          </div>
        </div>
      )}
    </>
  );
}
