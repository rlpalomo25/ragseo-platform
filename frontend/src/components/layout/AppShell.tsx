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
        <Suspense fallback={<div className="hidden w-60 shrink-0 border-r border-line-soft bg-surface lg:block" />}>
          <Sidebar mobileOpen={mobileOpen} onCloseMobile={closeNav} />
        </Suspense>
        <div className="min-w-0 flex-1">
          <Header onOpenNav={openNav} />
          <main
            id="main-content"
            tabIndex={-1}
            className={fullWidth ? "" : "mx-auto max-w-[1400px] px-4 py-6 sm:px-6 lg:px-8 lg:py-8"}
          >
            <div className={fullWidth ? "page-head mb-0 px-4 pt-6 sm:px-6 lg:px-8" : "page-head"}>
              <div className="min-w-0">
                <h1 ref={headingRef} tabIndex={-1} className="page-title">
                  {title}
                </h1>
                {description && <p className="page-description">{description}</p>}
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
