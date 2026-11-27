"use client";

import { Icon } from "@/components/ui/Icon";

interface DocSearchProps {
  value: string;
  onChange: (value: string) => void;
}

export function DocSearch({ value, onChange }: DocSearchProps) {
  return (
    <div className="relative w-full sm:w-80">
      <label htmlFor="doc-search" className="mb-1.5 block text-xs font-medium text-muted">
        Search documents
      </label>
      <input
        id="doc-search"
        type="search"
        placeholder="Title, filename or content…"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        autoComplete="off"
        spellCheck={false}
        className="h-11 w-full rounded-chip border border-line bg-canvas py-2 pl-10 pr-4 text-sm text-ink placeholder:text-muted focus:border-accent focus:outline-none focus:ring-1 focus:ring-accent"
      />
      <Icon name="search" className="pointer-events-none absolute left-3 top-11 h-4 w-4 -translate-y-1/2 text-muted" />
    </div>
  );
}
