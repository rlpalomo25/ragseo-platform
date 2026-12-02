"use client";

import { useCallback, useEffect, useId, useRef } from "react";
import { createPortal } from "react-dom";
import { Badge } from "@/components/ui/Badge";
import { Icon } from "@/components/ui/Icon";
import { Spinner } from "@/components/ui/Spinner";
import { StatusChip } from "@/components/ui/StatusChip";
import { DocTableOfContents } from "./DocTableOfContents";
import { DocViewer } from "./DocViewer";
import { useDoc } from "@/lib/hooks/useDocs";

const FOCUSABLE = 'a[href], button:not([disabled]), [tabindex]:not([tabindex="-1"])';

interface DocReaderProps {
  docId: string;
  onClose: () => void;
}

/** Full-viewport doctrine reader, mirroring the full-page editor. */
export function DocReader({ docId, onClose }: DocReaderProps) {
  const titleId = useId();
  const { data: doc, isLoading, error } = useDoc(docId);
  const containerRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    triggerRef.current = document.activeElement as HTMLElement | null;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const outside = Array.from(document.querySelectorAll<HTMLElement>("header, nav, main, aside"));
    const previousInert = outside.map((el) => el.hasAttribute("inert"));
    outside.forEach((el) => el.setAttribute("inert", ""));
    requestAnimationFrame(
      () => containerRef.current?.querySelector<HTMLElement>('[data-autofocus]')?.focus()
    );
    return () => {
      document.body.style.overflow = previousOverflow;
      outside.forEach((el, i) => {
        if (!previousInert[i]) el.removeAttribute("inert");
      });
      triggerRef.current?.focus();
    };
  }, []);

  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent<HTMLDivElement>) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
        return;
      }
      if (e.key !== "Tab" || !containerRef.current) return;
      const nodes = Array.from(containerRef.current.querySelectorAll<HTMLElement>(FOCUSABLE));
      if (nodes.length === 0) {
        e.preventDefault();
        containerRef.current.focus();
        return;
      }
      const first = nodes[0];
      const last = nodes[nodes.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    },
    [onClose]
  );

  if (typeof document === "undefined") return null;

  return createPortal(
    <div
      ref={containerRef}
      role="dialog"
      aria-modal="true"
      aria-labelledby={titleId}
      tabIndex={-1}
      onKeyDown={handleKeyDown}
      className="fixed inset-0 z-50 flex h-screen flex-col bg-canvas outline-none"
    >
      <div className="flex min-h-[64px] shrink-0 items-center gap-3 border-b border-line-soft bg-surface px-4 py-2 sm:px-6">
        <button
          type="button"
          data-autofocus
          onClick={onClose}
          aria-label="Close reader"
          className="flex h-11 w-11 shrink-0 items-center justify-center rounded-chip text-muted transition-colors hover:bg-raised hover:text-ink"
        >
          <Icon name="arrow-left" className="h-5 w-5" />
        </button>
        <div className="min-w-0 flex-1">
          <p className="eyebrow">Doctrine reader</p>
          <h2 id={titleId} className="truncate text-sm font-semibold text-ink">
            {doc?.title ?? "Loading document…"}
          </h2>
        </div>
        <span className="hidden text-sm text-muted sm:inline">Press Esc to close</span>
      </div>

      {isLoading && (
        <div className="flex flex-1 items-center justify-center gap-2 text-sm text-muted" role="status">
          <Spinner size="lg" />
        </div>
      )}
      {error && (
        <div className="flex flex-1 items-center justify-center gap-2 text-sm font-medium text-danger" role="alert">
          <Icon name="alert" className="h-4 w-4" /> Failed to load the document.
        </div>
      )}

      {doc && (
        <div className="min-h-0 flex-1 overflow-y-auto px-4 py-6 sm:px-6 lg:px-8">
          <div className="mx-auto flex max-w-[1600px] gap-10">
            <div className="min-w-0 flex-1">
              <div className="mb-5 flex flex-wrap items-center gap-2 border-b border-line-soft pb-4">
                {doc.version && <Badge>v{doc.version}</Badge>}
                {doc.series && <Badge variant="info">Doc {doc.series}</Badge>}
                {doc.doc_type && <Badge>{doc.doc_type}</Badge>}
                {doc.content_overridden && <Badge variant="warning">Edited here</Badge>}
                {doc.chunk_count != null && (
                  <StatusChip
                    variant={
                      doc.embedded_chunks === doc.chunk_count
                        ? "success"
                        : (doc.embedded_chunks ?? 0) < doc.chunk_count * 0.9
                        ? "warning"
                        : "info"
                    }
                  >
                    {doc.embedded_chunks ?? 0} / {doc.chunk_count} chunks embedded
                  </StatusChip>
                )}
              </div>
              <p className="mb-6 break-all font-mono text-xs text-muted">{doc.filename}</p>
              <DocViewer content={doc.content} />
            </div>
            <div className="hidden w-56 shrink-0 xl:block">
              <DocTableOfContents content={doc.content} />
            </div>
          </div>
        </div>
      )}
    </div>,
    document.body
  );
}
