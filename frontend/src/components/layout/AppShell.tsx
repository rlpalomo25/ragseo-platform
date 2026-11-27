"use client";

import { usePathname } from "next/navigation";
import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { AuthGuard } from "@/components/layout/AuthGuard";
import { Sidebar } from "@/components/layout/Sidebar";
import { Header } from "@/components/layout/Header";
import { SkipLink } from "@/components/ui/SkipLink";

interface AppShellProps {
  title: string;
  description?: string;
  eyebrow?: string;
  actions?: React.ReactNode;
  requireAdmin?: boolean;
  /** Edge-to-edge content for workspace pages that own their own gutters. */
  fullWidth?: boolean;
  children: React.ReactNode;
}

/** One responsive shell for every authenticated page. */
export function AppShell({
  title,
  description,
  eyebrow,
  actions,
  requireAdmin,
  fullWidth = false,
  children,
}: AppShellProps) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const pathname = usePathname();
  const headingRef = useRef<HTMLHeadingElement>(null);
  const firstRender = useRef(true);
  const openNav = useCallback(() => setMobileOpen(true), []);
  const closeNav = useCallback(() => setMobileOpen(false), []);

  useEffect(() => {
    if (firstRender.current) { firstRender.current = false; return; }
    headingRef.current?.focus();
  }, [pathname]);

  return (
    <AuthGuard requireAdmin={requireAdmin}>
      <SkipLink />
      <div className="min-h-screen lg:flex">
        <Suspense fallback={<div className="hidden w-60 shrink-0 border-r border-line bg-surface lg:block" />}>
          <Sidebar mobileOpen={mobileOpen} onCloseMobile={closeNav} />
        </Suspense>
        <div className="min-w-0 flex-1">
          <Header onOpenNav={openNav} />
          <main
            id="main-content"
            tabIndex={-1}
            className={fullWidth ? "" : "mx-auto max-w-[1400px] px-4 py-6 sm:px-6 lg:px-8 lg:py-8"}
          >
            <div
              className={
                fullWidth
                  ? "flex flex-col gap-4 border-b border-line bg-surface px-4 py-4 sm:flex-row sm:items-end sm:justify-between sm:px-6 lg:px-8"
                  : "mb-7 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between"
              }
            >
              <div className="min-w-0">
                {eyebrow && <p className="eyebrow mb-1.5">{eyebrow}</p>}
                <h1
                  ref={headingRef}
                  tabIndex={-1}
                  className="text-2xl font-bold tracking-tight text-ink sm:text-3xl"
                >
                  {title}
                </h1>
                {description && <p className="mt-2 max-w-2xl text-sm text-muted">{description}</p>}
              </div>
              {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
            </div>
            {children}
          </main>
        </div>
      </div>
    </AuthGuard>
  );
}
