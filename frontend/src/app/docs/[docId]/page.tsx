"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { AppShell } from "@/components/layout/AppShell";
import { Spinner } from "@/components/ui/Spinner";
import { Badge } from "@/components/ui/Badge";
import { Icon } from "@/components/ui/Icon";
import { DocViewer } from "@/components/docs/DocViewer";
import { DocTableOfContents } from "@/components/docs/DocTableOfContents";
import { useDoc } from "@/lib/hooks/useDocs";
import { useDocReferences } from "@/lib/hooks/useDocReferences";

export default function DocDetailPage() {
  const params = useParams<{ docId: string }>();
  const docId = typeof params?.docId === "string" ? params.docId : null;
  return (
    <AppShell eyebrow="Doctrine" title="Document" description="Governing doctrine, provenance and cross-references.">
      {docId && <DocDetailContent docId={docId} />}
    </AppShell>
  );
}

function DocDetailContent({ docId }: { docId: string }) {
  const { data: doc, isLoading, error } = useDoc(docId);
  const { data: refs } = useDocReferences(docId);

  if (isLoading) {
    return (
      <div className="flex justify-center py-12">
        <Spinner size="lg" />
      </div>
    );
  }

  if (error || !doc) {
    return (
      <p className="panel px-5 py-8 text-center text-sm font-medium text-danger" role="alert">
        <Icon name="alert" className="mr-2 inline h-4 w-4" />
        Failed to load document.
      </p>
    );
  }

  return (
    <div>
      <div className="mb-6">
        <Link
          href="/docs"
          className="inline-flex min-h-11 items-center gap-1.5 text-sm font-semibold text-accent hover:underline"
        >
          <Icon name="arrow-left" className="h-4 w-4" />
          Back to documents
        </Link>
        <div className="mt-2 flex items-start gap-3">
          <h2 className="text-xl font-semibold tracking-tight text-ink">{doc.title}</h2>
          {doc.version && <Badge>v{doc.version}</Badge>}
          {doc.doc_type && <Badge>{doc.doc_type}</Badge>}
        </div>
        <p className="mt-1 font-mono text-xs text-muted">{doc.filename}</p>
        {doc.chunk_count != null && (
          <div className="mt-3 flex items-center gap-2 text-xs text-muted">
            <span>Embedded</span>
            <div className="h-1.5 w-40 overflow-hidden rounded-full bg-raised" aria-hidden="true">
              <div
                className={`h-full rounded-full ${
                  doc.embedded_chunks === doc.chunk_count
                    ? "bg-success"
                    : (doc.embedded_chunks ?? 0) < doc.chunk_count * 0.9
                    ? "bg-warning"
                    : "bg-accent"
                }`}
                style={{
                  width: `${doc.chunk_count ? Math.round(((doc.embedded_chunks ?? 0) / doc.chunk_count) * 100) : 0}%`,
                }}
              />
            </div>
            <span style={{ fontVariantNumeric: "tabular-nums" }}>
              {doc.embedded_chunks ?? 0} / {doc.chunk_count} chunks
            </span>
          </div>
        )}
      </div>

      {refs && refs.outgoing.length > 0 && (
        <section aria-label="References" className="panel mb-6 p-4">
          <h2 className="eyebrow mb-2">References</h2>
          <ul className="flex flex-wrap gap-1">
            {refs.outgoing.map((r) => (
              <li key={r.target} className="rounded-chip border border-line-soft bg-raised px-2 py-0.5 text-xs text-muted">
                Doc {r.target}
              </li>
            ))}
          </ul>
        </section>
      )}

      <div className="flex gap-8">
        <div className="min-w-0 flex-1">
          <DocViewer content={doc.content} />
        </div>
        <div className="hidden w-56 shrink-0 lg:block">
          <DocTableOfContents content={doc.content} />
        </div>
      </div>
    </div>
  );
}
