"use client";

import type { ReactNode } from "react";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";

/** Missing values render as an em dash. They are never coerced to zero. */
export const MISSING = "—";

/** Read the first populated key so read-model aliases do not become false gaps. */
export function pick(row: object | undefined, keys: string[]): unknown {
  if (!row) return null;
  const record = row as Record<string, unknown>;
  for (const key of keys) {
    const value = record[key];
    if (value !== null && value !== undefined && value !== "") return value;
  }
  return null;
}

export function text(value: unknown): string {
  if (typeof value === "string") return value.trim() || MISSING;
  if (typeof value === "number" && Number.isFinite(value)) return String(value);
  return MISSING;
}

export function firstText(row: object | undefined, keys: string[]): string {
  return text(pick(row, keys));
}

export function decimal(value: unknown, digits = 2): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return MISSING;
  return value.toFixed(digits);
}

export function integer(value: unknown): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return MISSING;
  return Math.round(value).toLocaleString();
}

/** Yes/No/Fallback is textual: status never depends on colour alone. */
export function yesNo(value: unknown): string {
  if (typeof value === "boolean") return value ? "Yes" : "No";
  return MISSING;
}

/** Only sanctioned http(s) destinations become links; other values stay text. */
export function link(value: unknown): ReactNode {
  const raw = text(value);
  if (raw === MISSING) return MISSING;
  try {
    const parsed = new URL(raw);
    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") return raw;
    return (
      <a
        href={parsed.href}
        target="_blank"
        rel="noopener noreferrer"
        className="break-all underline underline-offset-2 hover:text-accent"
      >
        {raw}
      </a>
    );
  } catch {
    return raw;
  }
}

export interface VisbyColumn<T> {
  key: string;
  label: string;
  numeric?: boolean;
  render: (row: T) => ReactNode;
}

interface VisbyTableProps<T> {
  title: string;
  caption: string;
  rowHeaderLabel: string;
  rows: T[];
  columns: Array<VisbyColumn<T>>;
  rowHeader: (row: T, index: number) => ReactNode;
  rowKey?: (row: T, index: number) => string;
}

/** Shared table shell: sr-only caption, column/row scopes, no colour-only meaning. */
export function VisbyTable<T extends object>({
  title,
  caption,
  rowHeaderLabel,
  rows,
  columns,
  rowHeader,
  rowKey,
}: VisbyTableProps<T>) {
  return (
    <Card>
      <CardHeader>
        <h3 className="text-sm font-semibold text-ink">{title}</h3>
      </CardHeader>
      <CardContent>
        <div className="scroll-region overflow-x-auto">
          <table className="data-table min-w-[760px]">
            <caption className="sr-only">{caption}</caption>
            <thead>
              <tr>
                <th scope="col">{rowHeaderLabel}</th>
                {columns.map((column) => (
                  <th key={column.key} scope="col" className={column.numeric ? "text-right" : undefined}>
                    {column.label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, index) => (
                <tr key={rowKey?.(row, index) ?? `${title}-${index}`}>
                  <th scope="row" className="max-w-[320px] break-words font-medium text-ink">
                    {rowHeader(row, index)}
                  </th>
                  {columns.map((column) => (
                    <td
                      key={column.key}
                      className={column.numeric ? "text-right tabular-nums text-ink" : "text-ink"}
                    >
                      {column.render(row)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </CardContent>
    </Card>
  );
}
