"use client";

import { useId } from "react";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Icon } from "@/components/ui/Icon";
import { Spinner } from "@/components/ui/Spinner";
import { useSettingsSection } from "@/lib/hooks/useSettings";
import type { SettingsSection } from "@/types/settings";

type FieldValue = string | number;
const controlClass = "h-11 w-full rounded-chip border border-line bg-canvas px-3 text-sm text-ink";

function Field({
  label,
  hint,
  children,
}: {
  label: string;
  hint?: string;
  children: (id: string, describedBy: string | undefined) => React.ReactNode;
}) {
  const id = useId();
  const hintId = hint ? `${id}-hint` : undefined;
  return (
    <div className="grid gap-1.5">
      <label htmlFor={id} className="field-label mb-0">{label}</label>
      {children(id, hintId)}
      {hint && <p id={hintId} className="text-xs leading-relaxed text-muted">{hint}</p>}
    </div>
  );
}

function SelectRow({
  label,
  hint,
  value,
  options,
  onChange,
}: {
  label: string;
  hint?: string;
  value: string;
  options: Array<string | number>;
  onChange: (value: string) => void;
}) {
  return (
    <Field label={label} hint={hint}>
      {(id, describedBy) => (
        <select
          id={id}
          aria-describedby={describedBy}
          className={controlClass}
          value={value}
          onChange={(event) => onChange(event.target.value)}
        >
          {options.map((option) => (
            <option key={String(option)} value={String(option)}>{String(option)}</option>
          ))}
        </select>
      )}
    </Field>
  );
}

function TextRow({
  label,
  hint,
  value,
  maxLength,
  onChange,
}: {
  label: string;
  hint?: string;
  value: string;
  maxLength?: number;
  onChange: (value: string) => void;
}) {
  return (
    <Field label={label} hint={hint}>
      {(id, describedBy) => (
        <input
          id={id}
          type="text"
          className={controlClass}
          value={value}
          maxLength={maxLength}
          aria-describedby={describedBy}
          onChange={(event) => onChange(event.target.value)}
        />
      )}
    </Field>
  );
}

function NumberRow({
  label,
  hint,
  value,
  min,
  max,
  onChange,
}: {
  label: string;
  hint?: string;
  value: number;
  min: number;
  max: number;
  onChange: (value: number) => void;
}) {
  return (
    <Field label={label} hint={hint}>
      {(id, describedBy) => (
        <input
          id={id}
          type="number"
          className={controlClass}
          value={value}
          min={min}
          max={max}
          aria-describedby={describedBy}
          onChange={(event) => {
            const next = Number(event.target.value);
            if (Number.isFinite(next)) onChange(next);
          }}
        />
      )}
    </Field>
  );
}

function SaveBar({
  dirty,
  saving,
  message,
  actionError,
  onSave,
  onReset,
}: {
  dirty: boolean;
  saving: boolean;
  message: string;
  actionError: string;
  onSave: () => void;
  onReset: () => void;
}) {
  return (
    <div className="flex flex-wrap items-center gap-3 border-t border-line-soft pt-4">
      <Button onClick={onSave} loading={saving} disabled={!dirty}>
        <Icon name="check" className="h-4 w-4" /> Save changes
      </Button>
      <Button variant="secondary" onClick={onReset} disabled={!dirty || saving}>Reset</Button>
      {message && <p role="status" className="text-sm text-success">{message}</p>}
      {actionError && <p role="alert" className="text-sm font-medium text-danger">{actionError}</p>}
      {!dirty && !message && !actionError && (
        <p className="text-xs text-muted">No unsaved changes.</p>
      )}
    </div>
  );
}

function useSection(section: SettingsSection) {
  const state = useSettingsSection(section);
  if (state.isLoading) return { state, ready: false as const, loadError: undefined };
  if (state.loadError || Object.keys(state.values).length === 0) {
    return {
      state,
      ready: false as const,
      loadError: state.loadError instanceof Error ? state.loadError.message : "Could not load settings",
    };
  }
  return { state, ready: true as const, loadError: undefined };
}

export function GeneralSettings() {
  const { state, ready, loadError } = useSection("general");
  const options = state.data?.options;
  if (!ready) return loadError ? <p role="alert" className="text-danger">{loadError}</p> : <Spinner />;
  const values = state.values;
  return (
    <Card>
      <CardHeader><h2 className="text-base font-semibold text-ink">General</h2></CardHeader>
      <CardContent className="space-y-6">
        <div className="grid gap-5 md:grid-cols-2">
          <TextRow
            label="Workspace label"
            hint="Display label only. The product name stays Hephaestus: SEO Engine."
            value={String(values.workspace_label ?? "")}
            maxLength={60}
            onChange={(value) => state.setField("workspace_label", value)}
          />
          <SelectRow
            label="Time zone"
            hint="Used for date interpretation and labels."
            value={String(values.time_zone ?? "")}
            options={options?.time_zone ?? []}
            onChange={(value) => state.setField("time_zone", value)}
          />
          <SelectRow
            label="Date format"
            value={String(values.date_format ?? "")}
            options={options?.date_format ?? []}
            onChange={(value) => state.setField("date_format", value)}
          />
          <SelectRow
            label="Week start"
            value={String(values.week_start ?? "")}
            options={options?.week_start ?? []}
            onChange={(value) => state.setField("week_start", value)}
          />
          <SelectRow
            label="Default landing page"
            value={String(values.landing_page ?? "")}
            options={options?.landing_page ?? []}
            onChange={(value) => state.setField("landing_page", value)}
          />
        </div>
        <SaveBar {...state} onSave={state.save} onReset={state.reset} />
      </CardContent>
    </Card>
  );
}

export function ReportingSettings() {
  const { state, ready, loadError } = useSection("reporting");
  const options = state.data?.options;
  const gscOptions = (state.data?.sources.find((source) => source.key === "gsc")?.connections ?? [])
    .map((connection) => connection.ref);
  const ga4Options = (state.data?.sources.find((source) => source.key === "ga4")?.connections ?? [])
    .map((connection) => connection.ref);
  if (!ready) return loadError ? <p role="alert" className="text-danger">{loadError}</p> : <Spinner />;
  const values = state.values;
  return (
    <Card>
      <CardHeader><h2 className="text-base font-semibold text-ink">Reporting defaults</h2></CardHeader>
      <CardContent className="space-y-6">
        <div className="grid gap-5 md:grid-cols-2">
          <SelectRow
            label="Default GSC property"
            hint="Exact siteUrl strings only; no blended rollups."
            value={String(values.gsc_property ?? "")}
            options={gscOptions.length ? gscOptions : [String(values.gsc_property ?? "")]}
            onChange={(value) => state.setField("gsc_property", value)}
          />
          <SelectRow
            label="Default GA4 property"
            hint="Numeric property IDs only."
            value={String(values.ga4_property ?? "")}
            options={ga4Options.length ? ga4Options : [String(values.ga4_property ?? "")]}
            onChange={(value) => state.setField("ga4_property", value)}
          />
          <SelectRow
            label="Default range"
            value={String(values.range_key ?? "")}
            options={options?.range_key ?? []}
            onChange={(value) => state.setField("range_key", value)}
          />
          <SelectRow
            label="Default GA4 tab"
            value={String(values.ga4_tab ?? "")}
            options={(options?.ga4_tab ?? []).map((value) => String(value))}
            onChange={(value) => state.setField("ga4_tab", value)}
          />
          <SelectRow
            label="Data state"
            hint="Final stops at D-3; provisional is labelled separately and never mixed with final."
            value={String(values.data_state ?? "")}
            options={options?.data_state ?? []}
            onChange={(value) => state.setField("data_state", value)}
          />
        </div>
        <p className="text-xs text-muted">
          Missing metrics always render as an em dash. Key events are counted but are not mapped to leads.
        </p>
        <SaveBar {...state} onSave={state.save} onReset={state.reset} />
      </CardContent>
    </Card>
  );
}

export function WorkflowSettings() {
  const { state, ready, loadError } = useSection("workflow");
  const options = state.data?.options;
  if (!ready) return loadError ? <p role="alert" className="text-danger">{loadError}</p> : <Spinner />;
  const values = state.values;
  return (
    <Card>
      <CardHeader><h2 className="text-base font-semibold text-ink">Writing workflow</h2></CardHeader>
      <CardContent className="space-y-6">
        <div className="grid gap-5 md:grid-cols-2">
          <SelectRow
            label="Default job mode"
            value={String(values.job_mode ?? "")}
            options={options?.job_mode ?? []}
            onChange={(value) => state.setField("job_mode", value)}
          />
          <SelectRow
            label="Doctrine search"
            value={String(values.doctrine_search ?? "")}
            options={options?.doctrine_search ?? []}
            onChange={(value) => state.setField("doctrine_search", value)}
          />
          <SelectRow
            label="Default tone"
            value={String(values.tone ?? "")}
            options={options?.tone ?? []}
            onChange={(value) => state.setField("tone", value)}
          />
          <NumberRow
            label="Target word count"
            value={Number(values.target_word_count ?? 1200)}
            min={300}
            max={6000}
            onChange={(value) => state.setField("target_word_count", value)}
          />
          <NumberRow
            label="Internal link target"
            value={Number(values.internal_link_target ?? 3)}
            min={0}
            max={12}
            onChange={(value) => state.setField("internal_link_target", value)}
          />
        </div>
        <dl className="grid gap-2 text-sm sm:grid-cols-2">
          <div><dt className="text-muted">Provider / model</dt><dd className="text-ink">{state.data?.runtime.llm_model ?? "—"}</dd></div>
          <div><dt className="text-muted">Embedding provider</dt><dd className="text-ink">{state.data?.runtime.embedding_provider ?? "—"}</dd></div>
        </dl>
        <p className="text-xs text-muted">
          Model and embedding provider are backend configuration, shown read-only. These values are defaults;
          individual jobs can still override them.
        </p>
        <SaveBar {...state} onSave={state.save} onReset={state.reset} />
      </CardContent>
    </Card>
  );
}
