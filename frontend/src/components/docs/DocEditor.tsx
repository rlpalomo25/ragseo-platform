"use client";

import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { StatusChip } from "@/components/ui/StatusChip";
import { useDoc, useDocMutations } from "@/lib/hooks/useDocs";

const FOCUSABLE =
  'a[href], button:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

interface DocEditorProps {
  docId: string;
  title: string;
  onClose: () => void;
  onSaved: () => void;
}

/**
 * Full-viewport Markdown editor for a doctrine document.
 *
 * The gutter is a transform-synced mirror of the textarea's scroll position, so
 * line numbers stay glued to their lines without wrapping the textarea (which
 * would break the 1:1 line/row mapping). Tab is deliberately left to the
 * browser so keyboard users can always leave the editor; Ctrl/⌘+S saves.
 */
export function DocEditor({ docId, title, onClose, onSaved }: DocEditorProps) {
  const titleId = useId();
  const { data: doc, isLoading, error } = useDoc(docId);
  const { update } = useDocMutations();

  const [content, setContent] = useState("");
  const [original, setOriginal] = useState<string | null>(null);
  const [scrollTop, setScrollTop] = useState(0);
  const [cursor, setCursor] = useState({ line: 1, column: 1 });
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [actionError, setActionError] = useState("");
  const [confirmDiscard, setConfirmDiscard] = useState(false);

  const containerRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const errorRef = useRef<HTMLParagraphElement>(null);
  const triggerRef = useRef<HTMLElement | null>(null);

  const lineCount = useMemo(() => content.split("\n").length, [content]);
  const wordCount = useMemo(
    () => (content.trim() ? content.trim().split(/\s+/).length : 0),
    [content]
  );
  const dirty = original !== null && content !== original;

  useEffect(() => {
    if (doc && original === null) {
      setContent(doc.content);
      setOriginal(doc.content);
      requestAnimationFrame(() => textareaRef.current?.focus());
    }
  }, [doc, original]);

  // Full-page dialog: lock scroll, make the rest of the app inert, restore on exit.
  useEffect(() => {
    triggerRef.current = document.activeElement as HTMLElement | null;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const outside = Array.from(document.querySelectorAll<HTMLElement>("header, nav, main, aside"));
    const previousInert = outside.map((el) => el.hasAttribute("inert"));
    outside.forEach((el) => el.setAttribute("inert", ""));
    return () => {
      document.body.style.overflow = previousOverflow;
      outside.forEach((el, i) => {
        if (!previousInert[i]) el.removeAttribute("inert");
      });
      triggerRef.current?.focus();
    };
  }, []);

  const requestClose = useCallback(() => {
    if (confirmDiscard) {
      setConfirmDiscard(false);
      return;
    }
    if (dirty && !saved) {
      setConfirmDiscard(true);
      return;
    }
    onClose();
  }, [confirmDiscard, dirty, saved, onClose]);

  const handleSave = useCallback(async () => {
    if (saving) return;
    if (!content.trim()) {
      setActionError("Content cannot be empty.");
      requestAnimationFrame(() => errorRef.current?.focus());
      return;
    }
    setSaving(true);
    setActionError("");
    setSaved(false);
    try {
      const updated = await update(docId, content);
      setContent(updated.content);
      setOriginal(updated.content);
      setSaved(true);
      onSaved();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not save the document");
      requestAnimationFrame(() => errorRef.current?.focus());
    } finally {
      setSaving(false);
    }
  }, [saving, content, docId, update, onSaved]);

  const updateCursor = useCallback(() => {
    const el = textareaRef.current;
    if (!el) return;
    const lines = el.value.slice(0, el.selectionStart).split("\n");
    setCursor({ line: lines.length, column: lines[lines.length - 1].length + 1 });
  }, []);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    if (e.key === "Escape") {
      e.preventDefault();
      requestClose();
      return;
    }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
      e.preventDefault();
      void handleSave();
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
  };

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
      <div className="flex min-h-[64px] shrink-0 flex-wrap items-center gap-3 border-b border-line-soft bg-surface px-4 py-2">
        <button
          type="button"
          onClick={requestClose}
          aria-label="Close editor"
          className="flex h-11 w-11 shrink-0 items-center justify-center rounded-chip text-muted transition-colors hover:bg-raised hover:text-ink"
        >
          <Icon name="arrow-left" className="h-5 w-5" />
        </button>
        <div className="min-w-0 flex-1">
          <p className="eyebrow">Doctrine editor</p>
          <h2 id={titleId} className="truncate text-sm font-semibold text-ink">
            {title}
          </h2>
        </div>
        <div role="status">
          {saved && <StatusChip variant="success">Saved — live for agents</StatusChip>}
          {!saved && dirty && <StatusChip variant="warning">Unsaved changes</StatusChip>}
        </div>
        <Button
          loading={saving}
          disabled={isLoading || !!error}
          onClick={() => void handleSave()}
          title="Save (Ctrl+S or ⌘S)"
        >
          <Icon name="check" className="h-4 w-4" /> Save
        </Button>
      </div>

      {actionError && (
        <p
          ref={errorRef}
          tabIndex={-1}
          className="flex shrink-0 items-center gap-2 border-b border-danger bg-raised px-4 py-2 text-sm font-medium text-danger"
          role="alert"
        >
          <Icon name="alert" className="h-4 w-4 shrink-0" /> {actionError}
        </p>
      )}

      {confirmDiscard && (
        <div className="flex shrink-0 flex-wrap items-center gap-3 border-b border-warning bg-raised px-4 py-2" role="alert">
          <p className="flex items-center gap-2 text-sm font-medium text-ink">
            <Icon name="alert" className="h-4 w-4 shrink-0 text-warning" />
            You have unsaved changes. Discard them?
          </p>
          <div className="flex gap-2">
            <Button size="sm" variant="secondary" onClick={() => setConfirmDiscard(false)}>
              Keep editing
            </Button>
            <Button
              size="sm"
              variant="danger"
              onClick={() => {
                setConfirmDiscard(false);
                onClose();
              }}
            >
              Discard changes
            </Button>
          </div>
        </div>
      )}

      {isLoading && (
        <div className="flex flex-1 items-center justify-center gap-2 text-sm text-muted" role="status">
          <Icon name="clock" className="h-4 w-4" /> Loading document…
        </div>
      )}
      {error && (
        <div className="flex flex-1 items-center justify-center gap-2 text-sm font-medium text-danger" role="alert">
          <Icon name="alert" className="h-4 w-4" /> Failed to load the document.
        </div>
      )}

      {!isLoading && !error && (
        <div className="flex min-h-0 flex-1">
          <div
            aria-hidden="true"
            className="scroll-region w-16 shrink-0 overflow-hidden border-r border-line-soft bg-surface text-right font-mono text-sm leading-6"
          >
            <div className="pt-4" style={{ transform: `translateY(${-scrollTop}px)` }}>
              {Array.from({ length: lineCount }, (_, i) => (
                <div
                  key={i}
                  className={`h-6 pr-3 leading-6 ${
                    cursor.line === i + 1 ? "font-semibold text-accent" : "text-muted"
                  }`}
                >
                  {i + 1}
                </div>
              ))}
            </div>
          </div>
          <label htmlFor="doc-editor-content" className="sr-only">
            Document content (Markdown)
          </label>
          <textarea
            ref={textareaRef}
            id="doc-editor-content"
            value={content}
            onChange={(e) => {
              setContent(e.target.value);
              setSaved(false);
              updateCursor();
            }}
            onScroll={(e) => setScrollTop(e.currentTarget.scrollTop)}
            onSelect={updateCursor}
            onKeyUp={updateCursor}
            onClick={updateCursor}
            aria-describedby="doc-editor-hint"
            spellCheck={false}
            wrap="off"
            className="min-h-0 flex-1 resize-none overflow-auto bg-canvas px-4 py-4 font-mono text-sm leading-6 text-ink placeholder:text-muted focus:outline-none focus:ring-2 focus:ring-inset focus:ring-accent"
          />
        </div>
      )}

      <p id="doc-editor-hint" className="sr-only">
        Markdown source. Saving replaces the stored content and rebuilds the agent searchable chunks. Press Control S or Command S to save.
      </p>

      <div className="flex min-h-10 shrink-0 flex-wrap items-center justify-between gap-2 border-t border-line-soft bg-surface px-4 py-1 font-mono text-xs text-muted">
        <span>
          Ln {cursor.line}, Col {cursor.column} <span className="mx-2 text-line-soft">|</span> {lineCount} lines
        </span>
        <span>
          {wordCount.toLocaleString()} words <span className="mx-2 text-line-soft">|</span>{" "}
          {content.length.toLocaleString()} chars <span className="mx-2 text-line-soft">|</span> Markdown
        </span>
      </div>
    </div>,
    document.body
  );
}
