"use client";

import { useCallback, useEffect, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { Spinner } from "@/components/ui/Spinner";
import { DocCard } from "./DocCard";
import { DocDeleteDialog } from "./DocDeleteDialog";
import { DocEditor } from "./DocEditor";
import { DocReader } from "./DocReader";
import { DocSearch } from "./DocSearch";
import { DocSeries } from "./DocSeries";
import { DocType } from "./DocType";
import { useAuth } from "@/lib/hooks/useAuth";
import { useDocs } from "@/lib/hooks/useDocs";
import type { Document } from "@/types/document";

export function DocList() {
  const { user } = useAuth();
  const canEdit = user?.role === "admin" || user?.role === "writer";
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [series, setSeries] = useState("");
  const [docType, setDocType] = useState("");
  const [page, setPage] = useState(1);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [deletingDoc, setDeletingDoc] = useState<Document | null>(null);

  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedSearch(search);
      setPage(1);
    }, 300);
    return () => clearTimeout(t);
  }, [search]);

  const { data, isLoading, error, mutate } = useDocs({
    page,
    series: series || undefined,
    doc_type: docType || undefined,
    search: debouncedSearch || undefined,
  });

  const handleDeleted = useCallback(
    (deleted: Document) => {
      if (selectedId === deleted.id) setSelectedId(null);
      void mutate();
    },
    [selectedId, mutate]
  );

  return (
    <div className="w-full">
      {/* Toolbar spans the full window. */}
      <section aria-label="Doctrine library" className="w-full border-t border-line-soft">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3 sm:px-6 lg:px-8">
          <DocSearch value={search} onChange={setSearch} />
          <DocType
            value={docType}
            onChange={(v) => {
              setDocType(v);
              setPage(1);
            }}
          />
          <div className="hidden h-11 w-px bg-line-soft lg:block" aria-hidden="true" />
          <DocSeries
            value={series}
            onChange={(v) => {
              setSeries(v);
              setPage(1);
            }}
          />
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 border-y border-line-soft bg-surface px-4 py-2 sm:px-6 lg:px-8">
          <p className="text-sm text-muted" role="status">
            <span className="sr-only">Search results: </span>
            {data ? data.total.toLocaleString() : "…"} document
            {!data || data.total !== 1 ? "s" : ""}
          </p>
          <p className="hidden text-xs text-muted lg:block">
            View / Read opens the full-page reader · Modify opens the editor
          </p>
        </div>

        {/* Column headings mirror the row grid on wide screens. */}
        <div className="hidden items-center gap-x-4 border-b border-line-soft px-4 py-2 sm:px-6 lg:flex lg:px-8">
          <span className="min-w-0 flex-1 eyebrow">Document</span>
          <span className="w-56 shrink-0 eyebrow">Classification</span>
          <span className="w-40 shrink-0 eyebrow">Version</span>
          <span className="w-32 shrink-0 eyebrow">Coverage</span>
          <span className="w-[140px] shrink-0 text-right eyebrow">Actions</span>
        </div>

        {isLoading && (
          <div className="flex justify-center py-16">
            <Spinner size="lg" />
          </div>
        )}

        {error && (
          <p className="px-4 py-16 text-center text-sm font-medium text-danger" role="alert">
            <Icon name="alert" className="mr-2 inline h-4 w-4" />
            Failed to load documents. Please try again.
          </p>
        )}

        {data && data.documents.length === 0 && (
          <p className="px-4 py-16 text-center text-sm text-muted" role="status">
            No documents found. Try adjusting your search or filters.
          </p>
        )}

        {data && data.documents.length > 0 && (
          <ul className="w-full">
            {data.documents.map((doc) => (
              <li key={doc.id}>
                <DocCard
                  doc={doc}
                  search={search}
                  selected={selectedId === doc.id}
                  onView={() => setSelectedId(doc.id)}
                  actions={
                    <>
                      <button
                        type="button"
                        onClick={() => setSelectedId(doc.id)}
                        aria-label={`View / Read: ${doc.title}`}
                        title="View / Read"
                        className="flex h-11 w-11 items-center justify-center rounded-chip text-muted transition-colors hover:bg-raised hover:text-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                      >
                        <Icon name="eye" className="h-4 w-4" />
                      </button>
                      {canEdit && (
                        <button
                          type="button"
                          onClick={() => setEditingId(doc.id)}
                          aria-label={`Modify: ${doc.title}`}
                          title="Modify"
                          className="flex h-11 w-11 items-center justify-center rounded-chip text-muted transition-colors hover:bg-raised hover:text-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                        >
                          <Icon name="edit" className="h-4 w-4" />
                        </button>
                      )}
                      {canEdit && (
                        <button
                          type="button"
                          onClick={() => setDeletingDoc(doc)}
                          aria-label={`Delete: ${doc.title}`}
                          title="Delete"
                          className="flex h-11 w-11 items-center justify-center rounded-chip text-muted transition-colors hover:bg-raised hover:text-danger focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-danger"
                        >
                          <Icon name="trash" className="h-4 w-4" />
                        </button>
                      )}
                    </>
                  }
                />
              </li>
            ))}
          </ul>
        )}

        {data && data.total > data.page_size && (
          <div className="flex flex-wrap items-center justify-center gap-2 border-t border-line-soft px-4 py-3 sm:px-6 lg:px-8">
            <Button
              size="sm"
              variant="secondary"
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={page === 1}
            >
              Previous
            </Button>
            <span className="flex min-h-11 items-center px-3 text-sm text-muted" role="status">
              Page {page} of {Math.ceil(data.total / data.page_size)}
            </span>
            <Button
              size="sm"
              variant="secondary"
              onClick={() => setPage((p) => p + 1)}
              disabled={page >= Math.ceil(data.total / data.page_size)}
            >
              Next
            </Button>
          </div>
        )}
      </section>

      {selectedId && <DocReader docId={selectedId} onClose={() => setSelectedId(null)} />}

      {editingId && (
        <DocEditor
          docId={editingId}
          title={data?.documents.find((d) => d.id === editingId)?.title ?? "document"}
          onClose={() => setEditingId(null)}
          onSaved={() => undefined}
        />
      )}
      {deletingDoc && (
        <DocDeleteDialog
          doc={deletingDoc}
          onClose={() => setDeletingDoc(null)}
          onDeleted={handleDeleted}
        />
      )}
    </div>
  );
}
