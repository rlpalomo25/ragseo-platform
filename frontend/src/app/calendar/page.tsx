"use client";

import Link from "next/link";
import { useCallback, useMemo, useState } from "react";
import { AuthGuard } from "@/components/layout/AuthGuard";
import { Sidebar } from "@/components/layout/Sidebar";
import { Header } from "@/components/layout/Header";
import { SkipLink } from "@/components/ui/SkipLink";
import { Spinner } from "@/components/ui/Spinner";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Modal } from "@/components/ui/Modal";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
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
  "rounded-md border border-gray-300 bg-white px-3 py-1.5 text-sm text-gray-700 shadow-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500 dark:border-gray-700 dark:bg-gray-900 dark:text-gray-200";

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

export default function CalendarPage() {
  return (
    <AuthGuard>
      <SkipLink />
      <div className="flex min-h-screen">
        <Sidebar />
        <div className="ml-64 flex-1">
          <Header />
          <main id="main-content" className="p-6" tabIndex={-1}>
            <CalendarContent />
          </main>
        </div>
      </div>
    </AuthGuard>
  );
}

function CalendarContent() {
  const [month, setMonth] = useState(() => startOfMonth(new Date()));
  const [brand, setBrand] = useState("");
  const [status, setStatus] = useState("");
  const [contentType, setContentType] = useState("");
  const [showCreate, setShowCreate] = useState(false);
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
    <div className="space-y-6">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900 dark:text-gray-100">Content Calendar</h1>
          <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
            Plan content, schedule work, and launch pipeline jobs from one place.
          </p>
        </div>
        <Button onClick={() => setShowCreate(true)}>New Entry</Button>
      </div>

      <div className="flex flex-wrap items-center gap-3" role="group" aria-label="Calendar filters">
        <div className="flex items-center gap-2">
          <Button variant="secondary" size="sm" onClick={() => setMonth(new Date(month.getFullYear(), month.getMonth() - 1, 1))}>Prev</Button>
          <div className="min-w-40 text-center text-sm font-medium text-gray-700 dark:text-gray-200">{monthLabel(month)}</div>
          <Button variant="secondary" size="sm" onClick={() => setMonth(new Date(month.getFullYear(), month.getMonth() + 1, 1))}>Next</Button>
        </div>
        <select className={selectClass} value={brand} onChange={(e) => setBrand(e.target.value)} aria-label="Filter by brand">
          {BRANDS.map((b) => <option key={b.value} value={b.value}>{b.label}</option>)}
        </select>
        <select className={selectClass} value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Filter by status">
          {STATUSES.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
        </select>
        <select className={selectClass} value={contentType} onChange={(e) => setContentType(e.target.value)} aria-label="Filter by content type">
          {CONTENT_TYPES.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
        </select>
      </div>

      {actionError && <p className="text-sm text-red-600 dark:text-red-400" role="alert">{actionError}</p>}

      {isLoading ? (
        <div className="flex justify-center py-12"><Spinner size="lg" /></div>
      ) : (
        <div className="grid gap-6 xl:grid-cols-[1fr_320px]">
          <Card>
            <CardHeader>
              <div className="grid grid-cols-7 gap-2 text-xs font-semibold uppercase tracking-wide text-gray-500 dark:text-gray-400">
                {["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((d) => <div key={d} className="px-1">{d}</div>)}
              </div>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-7 gap-2">
                {days.map((day) => {
                  const key = isoDate(day);
                  const inMonth = day.getMonth() === month.getMonth();
                  const items = byDate.get(key) ?? [];
                  return (
                    <div key={key} className={`min-h-28 rounded-md border p-2 ${inMonth ? "border-gray-200 bg-white dark:border-gray-800 dark:bg-gray-900" : "border-gray-100 bg-gray-50 dark:border-gray-900 dark:bg-gray-950"}`}>
                      <div className={`text-xs font-medium ${inMonth ? "text-gray-700 dark:text-gray-300" : "text-gray-400 dark:text-gray-600"}`}>{day.getDate()}</div>
                      <div className="mt-2 space-y-1">
                        {items.slice(0, 3).map((entry) => (
                          <button key={entry.id} type="button" onClick={() => setEditing(entry)} className="block w-full truncate rounded bg-brand-50 px-1.5 py-1 text-left text-[11px] text-brand-800 hover:bg-brand-100 dark:bg-brand-900/30 dark:text-brand-200 dark:hover:bg-brand-900/50" title={entry.title}>
                            {entry.title}
                          </button>
                        ))}
                        {items.length > 3 && <div className="text-[11px] text-gray-500 dark:text-gray-400">+{items.length - 3} more</div>}
                      </div>
                    </div>
                  );
                })}
              </div>
            </CardContent>
          </Card>

          <div className="space-y-4">
            <Card>
              <CardHeader><h2 className="text-sm font-semibold text-gray-900 dark:text-gray-100">Unscheduled</h2></CardHeader>
              <CardContent className="space-y-2">
                {unscheduled.length === 0 ? <p className="text-sm text-gray-500 dark:text-gray-400">No unscheduled entries.</p> : unscheduled.map((entry) => <EntryRow key={entry.id} entry={entry} onEdit={setEditing} onCreateJob={onCreateJob} compact />)}
              </CardContent>
            </Card>
            <Card>
              <CardHeader><h2 className="text-sm font-semibold text-gray-900 dark:text-gray-100">Agenda</h2></CardHeader>
              <CardContent className="space-y-3">
                {entries.length === 0 ? <p className="text-sm text-gray-500 dark:text-gray-400">No entries in this range.</p> : entries.filter((e) => e.planned_date).sort((a, b) => (a.planned_date || "").localeCompare(b.planned_date || "")).map((entry) => <EntryRow key={entry.id} entry={entry} onEdit={setEditing} onCreateJob={onCreateJob} />)}
              </CardContent>
            </Card>
          </div>
        </div>
      )}

      {showCreate && <EntryModal title="New Calendar Entry" onClose={() => setShowCreate(false)} onSaved={async () => { setShowCreate(false); await mutate(); }} />}
      {editing && <EntryModal title="Edit Calendar Entry" entry={editing} onClose={() => setEditing(null)} onSaved={async () => { setEditing(null); await mutate(); }} />}
    </div>
  );
}

function EntryRow({ entry, onEdit, onCreateJob, compact = false }: { entry: CalendarEntry; onEdit: (entry: CalendarEntry) => void; onCreateJob: (entry: CalendarEntry) => Promise<void>; compact?: boolean; }) {
  const [working, setWorking] = useState(false);
  const canCreateJob = !entry.job_id || !["running", "awaiting_approval"].includes(entry.job_status || "");
  return (
    <div className="rounded-md border border-gray-200 p-3 dark:border-gray-800">
      <div className="flex items-start justify-between gap-2">
        <button type="button" onClick={() => onEdit(entry)} className="text-left">
          <div className="text-sm font-medium text-gray-900 dark:text-gray-100">{entry.title}</div>
          <div className="mt-0.5 text-xs text-gray-500 dark:text-gray-400">{entry.planned_date || "Unscheduled"}{entry.brand ? ` · ${entry.brand}` : ""}{entry.content_type ? ` · ${entry.content_type}` : ""}</div>
        </button>
        <Badge variant={calendarStatusVariant(entry.status)}>{entry.status.replace("_", " ")}</Badge>
      </div>
      {!compact && entry.target_keyword && <div className="mt-2 text-xs text-gray-500 dark:text-gray-400">Keyword: {entry.target_keyword}</div>}
      <div className="mt-2 flex flex-wrap gap-2">
        {entry.job_id ? <Link href={`/jobs/${entry.job_id}`} className="text-xs font-medium text-brand-600 hover:text-brand-700 dark:text-brand-400">Open job</Link> : null}
        {canCreateJob && (
          <button type="button" className="text-xs font-medium text-brand-600 hover:text-brand-700 disabled:opacity-50 dark:text-brand-400" disabled={working} onClick={async () => { setWorking(true); try { await onCreateJob(entry); } finally { setWorking(false); } }}>
            {working ? "Creating..." : "Create job"}
          </button>
        )}
      </div>
    </div>
  );
}

function EntryModal({ title, entry, onClose, onSaved }: { title: string; entry?: CalendarEntry; onClose: () => void; onSaved: () => Promise<void>; }) {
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
        title: form.title, brief: form.brief || undefined, brand: form.brand || undefined, content_type: form.content_type || undefined,
        target_keyword: form.target_keyword || undefined, planned_date: form.planned_date || undefined, due_date: form.due_date || undefined,
        priority: form.priority || undefined, status: form.status || undefined, notes: form.notes || undefined,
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
          <label htmlFor="cal-brief" className="block text-sm font-medium text-gray-700 dark:text-gray-300">Brief</label>
          <textarea id="cal-brief" rows={4} value={form.brief} onChange={(e) => set("brief", e.target.value)} className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500 dark:border-gray-700 dark:bg-gray-900 dark:text-gray-100" />
        </div>
        <div className="grid grid-cols-2 gap-4">
          <label className="block text-sm font-medium text-gray-700 dark:text-gray-300">Brand
            <select className={`${selectClass} mt-1 block w-full`} value={form.brand} onChange={(e) => set("brand", e.target.value)}>
              {BRANDS.map((b) => <option key={b.value || "auto"} value={b.value}>{b.label}</option>)}
            </select>
          </label>
          <label className="block text-sm font-medium text-gray-700 dark:text-gray-300">Content type
            <select className={`${selectClass} mt-1 block w-full`} value={form.content_type} onChange={(e) => set("content_type", e.target.value)}>
              {CONTENT_TYPES.map((t) => <option key={t.value || "auto"} value={t.value}>{t.label}</option>)}
            </select>
          </label>
        </div>
        <Input id="cal-keyword" label="Target keyword" value={form.target_keyword} onChange={(e) => set("target_keyword", e.target.value)} />
        <div className="grid grid-cols-2 gap-4">
          <Input id="cal-planned" label="Planned date" type="date" value={form.planned_date} onChange={(e) => set("planned_date", e.target.value)} />
          <Input id="cal-due" label="Due date" type="date" value={form.due_date} onChange={(e) => set("due_date", e.target.value)} />
        </div>
        <div className="grid grid-cols-2 gap-4">
          <label className="block text-sm font-medium text-gray-700 dark:text-gray-300">Priority
            <select className={`${selectClass} mt-1 block w-full`} value={form.priority} onChange={(e) => set("priority", e.target.value)}>
              <option value="low">Low</option><option value="normal">Normal</option><option value="high">High</option>
            </select>
          </label>
          <label className="block text-sm font-medium text-gray-700 dark:text-gray-300">Status
            <select className={`${selectClass} mt-1 block w-full`} value={form.status} onChange={(e) => set("status", e.target.value)}>
              {STATUSES.filter((s) => s.value).map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
            </select>
          </label>
        </div>
        <Input id="cal-notes" label="Notes" value={form.notes} onChange={(e) => set("notes", e.target.value)} />
        {error && <p className="text-sm text-red-600 dark:text-red-400" role="alert">{error}</p>}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={saving}>{entry ? "Save" : "Create"}</Button>
        </div>
      </form>
    </Modal>
  );
}
