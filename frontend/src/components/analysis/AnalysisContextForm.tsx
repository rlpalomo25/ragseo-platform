"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/Button";
import { saveAnalysisContext, useAnalysisContext } from "@/lib/hooks/useAnalysis";

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Unexpected error.";
}

export function AnalysisContextForm({ isAdmin }: { isAdmin: boolean }) {
  const { data, mutate } = useAnalysisContext();
  const [phase, setPhase] = useState(1);
  const [roster, setRoster] = useState("");
  const [priority, setPriority] = useState("");
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    if (!data) return;
    setPhase(data.build_phase || 1);
    setRoster((data.active_roster ?? []).map((item) => item.keyword).join("\n"));
    setPriority((data.priority_keywords ?? []).map((item) => item.keyword).join("\n"));
    setNotes(data.priority_notes ?? "");
  }, [data]);

  if (!isAdmin) return null;

  const split = (value: string) =>
    value
      .split("\n")
      .map((line) => line.trim().toLowerCase())
      .filter(Boolean)
      .map((keyword) => ({ keyword }));

  const onSave = async () => {
    setError(null);
    setSaved(false);
    setSaving(true);
    try {
      await saveAnalysisContext({
        build_phase: phase,
        active_roster: split(roster),
        priority_keywords: split(priority),
        priority_notes: notes.trim() || null,
      });
      await mutate();
      setSaved(true);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="panel px-5 py-5" aria-labelledby="analysis-context-heading">
      <h2 id="analysis-context-heading" className="text-sm font-semibold text-ink">
        Doctrine context
      </h2>
      <p className="mt-1 text-xs leading-5 text-muted">
        Doc 300 needs an Active Roster (already-owned keywords are excluded), a Build Phase, and a human
        Priority Snapshot. Each run stores a copy of what it used.
      </p>

      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <div>
          <label htmlFor="analysis-phase" className="block text-sm font-medium text-ink">
            Build phase
          </label>
          <select
            id="analysis-phase"
            value={phase}
            onChange={(event) => setPhase(Number(event.target.value))}
            className="mt-1 block w-full rounded-chip border border-line bg-canvas px-3 py-2.5 text-sm text-ink focus:border-accent"
          >
            <option value={1}>Phase 1 — Pillars</option>
            <option value={2}>Phase 2 — Clusters</option>
            <option value={3}>Phase 3 — Local + cost</option>
          </select>
          <p className="mt-1 text-xs text-muted">Doc 111 §6 production balance.</p>
        </div>

        <div>
          <label htmlFor="analysis-roster" className="block text-sm font-medium text-ink">
            Active roster
          </label>
          <textarea
            id="analysis-roster"
            value={roster}
            onChange={(event) => setRoster(event.target.value)}
            rows={5}
            placeholder={"One keyword per line\ngutter guards"}
            className="mt-1 block w-full rounded-chip border border-line bg-canvas px-3 py-2.5 text-sm text-ink placeholder:text-muted focus:border-accent"
          />
          <p className="mt-1 text-xs text-muted">Keywords already owned are excluded from the run.</p>
        </div>

        <div>
          <label htmlFor="analysis-priority" className="block text-sm font-medium text-ink">
            Priority snapshot
          </label>
          <textarea
            id="analysis-priority"
            value={priority}
            onChange={(event) => setPriority(event.target.value)}
            rows={5}
            placeholder="One priority keyword per line"
            className="mt-1 block w-full rounded-chip border border-line bg-canvas px-3 py-2.5 text-sm text-ink placeholder:text-muted focus:border-accent"
          />
          <p className="mt-1 text-xs text-muted">Priority keywords are flagged, never fabricated.</p>
        </div>
      </div>

      <div className="mt-4">
        <label htmlFor="analysis-notes" className="block text-sm font-medium text-ink">
          Priority notes
        </label>
        <textarea
          id="analysis-notes"
          value={notes}
          onChange={(event) => setNotes(event.target.value)}
          rows={2}
          className="mt-1 block w-full rounded-chip border border-line bg-canvas px-3 py-2.5 text-sm text-ink focus:border-accent"
        />
      </div>

      <div className="mt-4 flex items-center gap-3">
        <Button onClick={onSave} loading={saving}>
          Save context
        </Button>
        {saved && <span role="status" className="text-sm text-success">Context saved.</span>}
        {error && <span role="alert" className="text-sm font-medium text-danger">{error}</span>}
      </div>
    </section>
  );
}
