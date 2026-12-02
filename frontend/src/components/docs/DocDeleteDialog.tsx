"use client";

import { useCallback, useRef, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { Modal } from "@/components/ui/Modal";
import { useDocMutations } from "@/lib/hooks/useDocs";
import type { Document } from "@/types/document";

interface DocDeleteDialogProps {
  doc: Document;
  onClose: () => void;
  onDeleted: (doc: Document) => void;
}

/** Confirmation for a soft delete: the row leaves the list and agent retrieval. */
export function DocDeleteDialog({ doc, onClose, onDeleted }: DocDeleteDialogProps) {
  const { remove } = useDocMutations();
  const [deleting, setDeleting] = useState(false);
  const [actionError, setActionError] = useState("");
  const errorRef = useRef<HTMLParagraphElement>(null);

  const handleDelete = useCallback(async () => {
    setDeleting(true);
    setActionError("");
    try {
      const deleted = await remove(doc.id);
      onDeleted(deleted);
      onClose();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not delete the document");
      requestAnimationFrame(() => errorRef.current?.focus());
    } finally {
      setDeleting(false);
    }
  }, [doc, remove, onDeleted, onClose]);

  return (
    <Modal open onClose={onClose} title="Delete doctrine document?">
      <div className="space-y-4">
        <p className="flex items-start gap-2 text-sm text-ink">
          <Icon name="alert" className="mt-0.5 h-4 w-4 shrink-0 text-danger" />
          <span>
            <strong className="font-semibold">{doc.title}</strong> will be removed from the doctrine
            list and from the agents&apos; retrieval immediately.
          </span>
        </p>
        <p className="text-xs text-muted">
          The source file is not changed. A system administrator can restore the row if needed.
        </p>
        {actionError && (
          <p ref={errorRef} tabIndex={-1} className="flex items-center gap-2 text-sm font-medium text-danger" role="alert">
            <Icon name="alert" className="h-4 w-4 shrink-0" /> {actionError}
          </p>
        )}
        <div className="flex justify-end gap-2 border-t border-line-soft pt-4">
          <Button variant="secondary" onClick={onClose}>Keep document</Button>
          <Button variant="danger" loading={deleting} onClick={handleDelete}>
            <Icon name="trash" className="h-4 w-4" /> Delete document
          </Button>
        </div>
      </div>
    </Modal>
  );
}
