"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useMemo, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { Modal } from "@/components/ui/Modal";
import { Spinner } from "@/components/ui/Spinner";
import {
  createCalendarEntry,
  createJobFromCalendarEntry,
  updateCalendarEntry,
  useCalendar,
} from "@/lib/hooks/useCalendar";
import { calendarStatusVariant, type CalendarEntry } from "@/types/calendar";

const BRANDS = [
  { value: "", label: "All brands" },
  { value: "mastershield", label: "MasterShield" },
  { value: "kleangutter", label: "Klean Gutter" },
  { value: "mmgg", label: "MMGG" },
];

const CONTENT_TYPES = [
  { value: "", label: "All types" },
  { value: "comparison", label: "Comparison" },
  { value: "local_page", label: "Local Page" },
  { value: "blog_post", label: "Blog Post" },
  { value: "service_page", label: "Service Page" },
  { value: "faq_page", label: "FAQ Page" },
];

const STATUSES = [
  { value: "", label: "All statuses" },
  { value: "planned", label: "Planned" },
  { value: "in_progress", label: "In progress" },
  { value: "awaiting_approval", label: "Awaiting approval" },
  { value: "approved", label: "Approved" },
  { value: "published", label: "Published" },
  { value: "cancelled", label: "Cancelled" },
];

const selectClass =
  "min-h-11 w-full rounded-chip border border-line bg-canvas px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none focus:ring-1 focus:ring-accent";

function startOfMonth(date: Date): Date {
  return new Date(date.getFullYear(), date.getMonth(), 1);
}
function endOfMonth(date: Date): Date {
  return new Date(date.getFullYear(), date.getMonth() + 1, 0);
}
function isoDate(date: Date): string {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, "0");
  const d = String(date.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}
function monthLabel(date: Date): string {
  return new Intl.DateTimeFormat("en-US", { month: "long", year: "numeric" }).format(date);
}
function buildGrid(month: Date): Date[] {
  const start = startOfMonth(month);
  const end = endOfMonth(month);
  const gridStart = new Date(start);
  gridStart.setDate(start.getDate() - start.getDay());
  const gridEnd = new Date(end);
  gridEnd.setDate(end.getDate() + (6 - end.getDay()));
  const days: Date[] = [];
  const cur = new Date(gridStart);
  while (cur <= gridEnd) {
    days.push(new Date(cur));
    cur.setDate(cur.getDate() + 1);
  }
  return days;
}
function statusLabel(status: string): string {
  return status.replace(/_/g, " ");
}

export default function CalendarPage() {
  return (
    <AppShell
      eyebrow="Writer"
      title="Content Calendar"
      description="Plan content, schedule work, and launch pipeline jobs from one place."
    >
      <Suspense fallback={<div className="flex justify-center py-12"><Spinner size="lg" /></div>}>
        <CalendarContent />
      </Suspense>
    </AppShell>
  );
}

function CalendarContent() {
  const params = useSearchParams();
  const router = useRouter();
  const showCreate = params.get("new") === "1";
  const closeCreate = useCallback(() => { router.replace("/calendar"); }, [router]);

  const [month, setMonth] = useState(() => startOfMonth(new Date()));
  const [brand, setBrand] = useState("");
  const [status, setStatus] = useState("");
  const [contentType, setContentType] = useState("");
  const [editing, setEditing] = useState<CalendarEntry | null>(null);
  const [actionError, setActionError] = useState("");

  const rangeFrom = isoDate(startOfMonth(month));
  const rangeTo = isoDate(endOfMonth(month));
  const { entries, isLoading, mutate } = useCalendar({
    from: rangeFrom,
    to: rangeTo,
    brand: brand || undefined,
    status: status || undefined,
    content_type: contentType || undefined,
  });

  const byDate = useMemo(() => {
    const map = new Map<string, CalendarEntry[]>();
    for (const entry of entries) {
      const key = entry.planned_date || "unscheduled";
      const list = map.get(key) ?? [];
      list.push(entry);
      map.set(key, list);
    }
    for (const list of map.values()) list.sort((a, b) => a.title.localeCompare(b.title));
    return map;
  }, [entries]);

  const days = useMemo(() => buildGrid(month), [month]);
  const weeks = useMemo(() => {
    const rows: Date[][] = [];
    for (let i = 0; i < days.length; i += 7) rows.push(days.slice(i, i + 7));
    return rows;
  }, [days]);
  const unscheduled = byDate.get("unscheduled") ?? [];

  const onCreateJob = useCallback(
    async (entry: CalendarEntry) => {
      setActionError("");
      try {
        await createJobFromCalendarEntry(entry.id);
        await mutate();
      } catch (err) {
        setActionError(err instanceof Error ? err.message : "Failed to create job");
      }
    },
    [mutate]
  );

  return (
    <>
      <div className="mb-6 flex flex-wrap items-end gap-4" role="group" aria-label="Calendar filters">
        <div className="flex items-center gap-2">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => setMonth(new Date(month.getFullYear(), month.getMonth() - 1, 1))}
          >
            Previous month
          </Button>
          <p className="min-w-40 text-center text-sm font-semibold text-ink" role="status">
            {monthLabel(month)}
          </p>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => setMonth(new Date(month.getFullYear(), month.getMonth() + 1, 1))}
          >
            Next month
          </Button>
        </div>
        <div className="w-40">
          <label htmlFor="cal-filter-brand" className="mb-1 block text-xs font-medium text-muted">Brand</label>
          <select id="cal-filter-brand" className={selectClass} value={brand} onChange={(e) => setBrand(e.target.value)}>
            {BRANDS.map((b) => <option key={b.value || "all"} value={b.value}>{b.label}</option>)}
          </select>
        </div>
        <div className="w-40">
          <label htmlFor="cal-filter-status" className="mb-1 block text-xs font-medium text-muted">Status</label>
          <select id="cal-filter-status" className={selectClass} value={status} onChange={(e) => setStatus(e.target.value)}>
            {STATUSES.map((s) => <option key={s.value || "all"} value={s.value}>{s.label}</option>)}
          </select>
        </div>
        <div className="w-40">
          <label htmlFor="cal-filter-type" className="mb-1 block text-xs font-medium text-muted">Content type</label>
          <select id="cal-filter-type" className={selectClass} value={contentType} onChange={(e) => setContentType(e.target.value)}>
            {CONTENT_TYPES.map((t) => <option key={t.value || "all"} value={t.value}>{t.label}</option>)}
          </select>
        </div>
      </div>

      {actionError && <p className="mb-4 text-sm font-medium text-danger" role="alert">{actionError}</p>}

      {isLoading ? (
        <div className="flex justify-center py-12" role="status">
          <Spinner size="lg" />
          <span className="sr-only">Loading calendar entries</span>
        </div>
      ) : (
        <div className="grid gap-6 xl:grid-cols-[1fr_320px]">
          <Card>
            <div className="overflow-x-auto">
              <table className="w-full border-collapse">
                <caption className="sr-only">Content calendar for {monthLabel(month)}</caption>
                <thead>
                  <tr className="border-b border-line-soft">
                    {["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((day) => (
                      <th key={day} scope="col" className="eyebrow px-2 py-3 text-left">{day}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {weeks.map((week, index) => (
                    <tr key={index} className="border-b border-line-soft last:border-b-0">
                      {week.map((day) => {
                        const key = isoDate(day);
                        const inMonth = day.getMonth() === month.getMonth();
                        const items = byDate.get(key) ?? [];
                        return (
                          <td key={key} className="align-top p-2">
                            <div className={`min-h-28 rounded-chip border p-2 ${inMonth ? "border-line-soft bg-canvas" : "border-line-soft bg-raised opacity-70"}`}>
                              <span className={`block text-xs font-semibold ${inMonth ? "text-ink" : "text-muted"}`} aria-hidden="true">
                                {day.getDate()}
                              </span>
                              <span className="sr-only">{monthLabel(day)}</span>
                              <div className="mt-2 space-y-1">
                                {items.slice(0, 3).map((entry) => (
                                  <button
                                    key={entry.id}
                                    type="button"
                                    onClick={() => setEditing(entry)}
                                    aria-label={`${entry.title}, ${statusLabel(entry.status)}, ${key}`}
                                    title={entry.title}
                                    className="flex min-h-11 w-full truncate rounded-chip border border-line-soft bg-surface px-2 text-left text-xs font-medium text-ink hover:bg-raised focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                                  >
                                    {entry.title}
                                  </button>
                                ))}
                                {items.length > 3 && (
                                  <span className="block text-xs text-muted">+{items.length - 3} more</span>
                                )}
                              </div>
                            </div>
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <div className="space-y-4">
            <Card>
              <CardHeader><h2 className="text-sm font-semibold text-ink">Unscheduled</h2></CardHeader>
              <CardContent className="space-y-2">
                {unscheduled.length === 0 ? (
                  <p className="text-sm text-muted">No unscheduled entries.</p>
                ) : (
                  unscheduled.map((entry) => (
                    <EntryRow key={entry.id} entry={entry} onEdit={setEditing} onCreateJob={onCreateJob} compact />
                  ))
                )}
              </CardContent>
            </Card>
            <Card>
              <CardHeader><h2 className="text-sm font-semibold text-ink">Agenda</h2></CardHeader>
              <CardContent className="space-y-3">
                {entries.length === 0 ? (
                  <p className="text-sm text-muted">No entries in this range.</p>
                ) : (
                  entries
                    .filter((e) => e.planned_date)
                    .sort((a, b) => (a.planned_date || "").localeCompare(b.planned_date || ""))
                    .map((entry) => (
                      <EntryRow key={entry.id} entry={entry} onEdit={setEditing} onCreateJob={onCreateJob} />
                    ))
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      )}

      {showCreate && (
        <EntryModal title="New calendar entry" onClose={closeCreate} onSaved={async () => { closeCreate(); await mutate(); }} />
      )}
      {editing && (
        <EntryModal title="Edit calendar entry" entry={editing} onClose={() => setEditing(null)} onSaved={async () => { setEditing(null); await mutate(); }} />
      )}
    </>
  );
}

function EntryRow({ entry, onEdit, onCreateJob, compact = false }: {
  entry: CalendarEntry;
  onEdit: (entry: CalendarEntry) => void;
  onCreateJob: (entry: CalendarEntry) => Promise<void>;
  compact?: boolean;
}) {
  const [working, setWorking] = useState(false);
  const canCreateJob = !entry.job_id || !["running", "awaiting_approval"].includes(entry.job_status || "");
  return (
    <article className="rounded-chip border border-line-soft bg-surface p-3">
      <div className="flex items-start justify-between gap-2">
        <button type="button" onClick={() => onEdit(entry)} className="min-h-11 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent">
          <span className="block text-sm font-semibold text-ink">{entry.title}</span>
          <span className="mt-0.5 block text-xs text-muted">
            {entry.planned_date || "Unscheduled"}
            {entry.brand ? ` · ${entry.brand}` : ""}
            {entry.content_type ? ` · ${entry.content_type}` : ""}
          </span>
        </button>
        <Badge variant={calendarStatusVariant(entry.status)}>{statusLabel(entry.status)}</Badge>
      </div>
      {!compact && entry.target_keyword && (
        <p className="mt-2 text-xs text-muted">Keyword: {entry.target_keyword}</p>
      )}
      <div className="mt-2 flex flex-wrap items-center gap-2">
        {entry.job_id && (
          <Link href={`/jobs/${entry.job_id}`} className="inline-flex min-h-11 items-center text-xs font-semibold text-accent hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent">
            Open job
          </Link>
        )}
        {canCreateJob && (
          <Button
            variant="ghost"
            size="sm"
            loading={working}
            onClick={async () => {
              setWorking(true);
              try { await onCreateJob(entry); } finally { setWorking(false); }
            }}
          >
            Create job
          </Button>
        )}
      </div>
    </article>
  );
}

function EntryModal({ title, entry, onClose, onSaved }: {
  title: string;
  entry?: CalendarEntry;
  onClose: () => void;
  onSaved: () => Promise<void>;
}) {
  const [form, setForm] = useState({
    title: entry?.title ?? "",
    brief: entry?.brief ?? "",
    brand: entry?.brand ?? "",
    content_type: entry?.content_type ?? "",
    target_keyword: entry?.target_keyword ?? "",
    planned_date: entry?.planned_date ?? "",
    due_date: entry?.due_date ?? "",
    priority: entry?.priority ?? "normal",
    status: entry?.status ?? "planned",
    notes: entry?.notes ?? "",
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const set = (key: keyof typeof form, value: string) => setForm((f) => ({ ...f, [key]: value }));

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError("");
    try {
      const payload = {
        title: form.title,
        brief: form.brief || undefined,
        brand: form.brand || undefined,
        content_type: form.content_type || undefined,
        target_keyword: form.target_keyword || undefined,
        planned_date: form.planned_date || undefined,
        due_date: form.due_date || undefined,
        priority: form.priority || undefined,
        status: form.status || undefined,
        notes: form.notes || undefined,
      };
      if (entry) await updateCalendarEntry(entry.id, payload);
      else await createCalendarEntry(payload);
      await onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save entry");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal open={true} onClose={onClose} title={title}>
      <form onSubmit={submit} className="space-y-4">
        <Input id="cal-title" label="Title" value={form.title} onChange={(e) => set("title", e.target.value)} required />
        <div>
          <label htmlFor="cal-brief" className="mb-1.5 block text-sm font-medium text-ink">Brief</label>
          <textarea
            id="cal-brief"
            rows={4}
            value={form.brief}
            onChange={(e) => set("brief", e.target.value)}
            className={`${selectClass} resize-y`}
          />
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="cal-brand" className="mb-1.5 block text-sm font-medium text-ink">Brand</label>
            <select id="cal-brand" className={selectClass} value={form.brand} onChange={(e) => set("brand", e.target.value)}>
              {BRANDS.map((b) => <option key={b.value || "auto"} value={b.value}>{b.label}</option>)}
            </select>
          </div>
          <div>
            <label htmlFor="cal-type" className="mb-1.5 block text-sm font-medium text-ink">Content type</label>
            <select id="cal-type" className={selectClass} value={form.content_type} onChange={(e) => set("content_type", e.target.value)}>
              {CONTENT_TYPES.map((t) => <option key={t.value || "auto"} value={t.value}>{t.label}</option>)}
            </select>
          </div>
        </div>
        <Input id="cal-keyword" label="Target keyword" value={form.target_keyword} onChange={(e) => set("target_keyword", e.target.value)} />
        <div className="grid gap-4 sm:grid-cols-2">
          <Input id="cal-planned" label="Planned date" type="date" value={form.planned_date} onChange={(e) => set("planned_date", e.target.value)} />
          <Input id="cal-due" label="Due date" type="date" value={form.due_date} onChange={(e) => set("due_date", e.target.value)} />
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="cal-priority" className="mb-1.5 block text-sm font-medium text-ink">Priority</label>
            <select id="cal-priority" className={selectClass} value={form.priority} onChange={(e) => set("priority", e.target.value)}>
              <option value="low">Low</option>
              <option value="normal">Normal</option>
              <option value="high">High</option>
            </select>
          </div>
          <div>
            <label htmlFor="cal-status" className="mb-1.5 block text-sm font-medium text-ink">Status</label>
            <select id="cal-status" className={selectClass} value={form.status} onChange={(e) => set("status", e.target.value)}>
              {STATUSES.filter((s) => s.value).map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
            </select>
          </div>
        </div>
        <Input id="cal-notes" label="Notes" value={form.notes} onChange={(e) => set("notes", e.target.value)} />
        {error && <p className="text-sm font-medium text-danger" role="alert">{error}</p>}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={saving}>{entry ? "Save" : "Create"}</Button>
        </div>
      </form>
    </Modal>
  );
}
