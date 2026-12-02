import Link from "next/link";
import type { ReactNode } from "react";
import { Badge } from "@/components/ui/Badge";
import { Icon } from "@/components/ui/Icon";
import type { Document } from "@/types/document";

const typeColors: Record<string, "success" | "warning" | "info" | "default" | "danger"> = {
  doctrine: "info",
  agent: "success",
  playbook: "warning",
  brand_module: "default",
  system: "danger",
  schema: "info",
  sop: "warning",
};

function escapeRegExp(s: string) {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function Highlighted({ text, terms }: { text: string; terms: string[] }) {
  const active = terms.filter((t) => t.length > 0);
  if (active.length === 0) return <>{text}</>;
  const pattern = new RegExp(`(${active.map(escapeRegExp).join("|")})`, "gi");
  const parts = text.split(pattern);
  return (
    <>
      {parts.map((part, i) =>
        active.some((t) => t.toLowerCase() === part.toLowerCase()) ? (
          <mark key={i} className="rounded-chip bg-accent/20 px-0.5 font-semibold text-ink">
            {part}
          </mark>
        ) : (
          <span key={i}>{part}</span>
        )
      )}
    </>
  );
}

interface DocCardProps {
  doc: Document;
  search?: string;
  actions?: ReactNode;
  selected?: boolean;
  onView?: () => void;
}

/** Full-width library row — no card chrome, so the list owns the whole viewport. */
export function DocCard({ doc, search, actions, selected, onView }: DocCardProps) {
  const hasCoverage = doc.chunk_count != null && doc.chunk_count > 0;
  const embedded = doc.embedded_chunks ?? 0;
  const coveragePct = hasCoverage ? Math.round((embedded / doc.chunk_count!) * 100) : null;
  const terms = (search || "").split(/\s+/);
  const title = <Highlighted text={doc.title} terms={terms} />;

  return (
    <div
      className={`group flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-line-soft px-4 py-3 transition-colors hover:bg-raised sm:px-6 lg:px-8 ${
        selected ? "bg-raised" : ""
      }`}
    >
      <div className="min-w-0 flex-1 basis-64">
        {onView ? (
          <button
            type="button"
            onClick={onView}
            className="max-w-full min-h-11 truncate text-left text-sm font-semibold text-ink hover:text-accent hover:underline"
          >
            {title}
          </button>
        ) : (
          <Link
            href={`/docs/${doc.id}`}
            className="inline-flex min-h-11 max-w-full items-center truncate text-sm font-semibold text-ink hover:text-accent hover:underline"
          >
            {title}
          </Link>
        )}
        <p className="truncate font-mono text-xs text-muted">
          <Highlighted text={doc.filename} terms={terms} />
        </p>
      </div>

      <div className="hidden w-56 shrink-0 flex-wrap gap-1 md:flex">
        {doc.series && <Badge variant="info">Doc {doc.series}</Badge>}
        {doc.doc_type && <Badge variant={typeColors[doc.doc_type] || "default"}>{doc.doc_type}</Badge>}
        {doc.content_overridden && <Badge variant="warning">Edited here</Badge>}
      </div>

      <div className="hidden w-40 shrink-0 flex-col gap-0.5 text-xs text-muted lg:flex">
        {doc.version && <span>v{doc.version}</span>}
        {doc.word_count != null && <span>{doc.word_count.toLocaleString()} words</span>}
        {doc.score != null && <span>relevance {(doc.score * 100).toFixed(0)}%</span>}
      </div>

      <div className="hidden w-32 shrink-0 lg:block">
        {hasCoverage ? (
          <div>
            <div
              className={`flex items-center gap-1 text-xs ${
                coveragePct === 100 ? "font-medium text-success" : "text-muted"
              }`}
            >
              {coveragePct === 100 && <Icon name="check" className="h-3.5 w-3.5" />}
              {embedded} / {doc.chunk_count} chunks
            </div>
            <div
              className="mt-1 h-1.5 overflow-hidden rounded-full bg-raised"
              role="progressbar"
              aria-valuenow={coveragePct ?? 0}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-label={`${coveragePct}% of chunks embedded`}
            >
              <div
                className={`h-full rounded-full ${
                  coveragePct === 100 ? "bg-success" : coveragePct! < 90 ? "bg-warning" : "bg-accent"
                }`}
                style={{ width: `${coveragePct}%` }}
              />
            </div>
          </div>
        ) : (
          <Badge variant={doc.status === "active" ? "success" : "warning"}>{doc.status}</Badge>
        )}
      </div>

      <div className="flex w-[140px] shrink-0 items-center justify-end gap-1">{actions}</div>

      {doc.snippet && (
        <p className="w-full truncate pl-0 text-xs leading-relaxed text-muted sm:pl-0">
          <Highlighted text={doc.snippet} terms={terms} />
        </p>
      )}
    </div>
  );
}
