"use client";

import { useEffect, useId, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Icon } from "@/components/ui/Icon";
import { useDisplayPreferences, type DisplayPreferences } from "@/lib/hooks/useDisplayPreferences";
import { useTheme } from "@/lib/hooks/useTheme";

const controlClass = "h-11 w-full rounded-chip border border-line bg-canvas px-3 text-sm text-ink";

function SelectRow<T extends string | number>({
  label,
  hint,
  value,
  options,
  onChange,
}: {
  label: string;
  hint?: string;
  value: T;
  options: readonly T[];
  onChange: (value: T) => void;
}) {
  const id = useId();
  const hintId = hint ? `${id}-hint` : undefined;
  return (
    <div className="grid gap-1.5">
      <label htmlFor={id} className="field-label mb-0">{label}</label>
      <select
        id={id}
        aria-describedby={hintId}
        className={controlClass}
        value={value}
        onChange={(event) => {
          const match = options.find((option) => String(option) === event.target.value);
          if (match !== undefined) onChange(match);
        }}
      >
        {options.map((option) => (
          <option key={String(option)} value={String(option)}>{String(option)}</option>
        ))}
      </select>
      {hint && <p id={hintId} className="text-xs leading-relaxed text-muted">{hint}</p>}
    </div>
  );
}

/** Display preferences are per-admin-browser; they never mutate workspace data. */
export function AccessibilitySettings() {
  const { preferences, update, reset } = useDisplayPreferences();
  const { setTheme } = useTheme();
  const [draft, setDraft] = useState<DisplayPreferences>(preferences);
  const [message, setMessage] = useState("");

  useEffect(() => setDraft(preferences), [preferences]);

  const dirty = JSON.stringify(draft) !== JSON.stringify(preferences);

  useEffect(() => {
    if (!dirty) return;
    const warn = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  const save = () => {
    update(draft);
    setTheme(draft.theme === "dark");
    setMessage("Display preferences saved in this browser.");
  };

  return (
    <Card>
      <CardHeader><h2 className="text-base font-semibold text-ink">Accessibility & display</h2></CardHeader>
      <CardContent className="space-y-6">
        <div className="grid gap-5 md:grid-cols-2">
          <SelectRow
            label="Theme"
            value={draft.theme}
            options={["dark", "light"] as const}
            onChange={(theme) => setDraft((current) => ({ ...current, theme }))}
          />
          <SelectRow
            label="Density"
            value={draft.density}
            options={["comfortable", "compact"] as const}
            onChange={(density) => setDraft((current) => ({ ...current, density }))}
          />
          <SelectRow
            label="Text size"
            hint="Browser zoom remains the primary control; this applies a limited 100–125% scale."
            value={draft.font_scale}
            options={[100, 110, 125] as const}
            onChange={(font_scale) => setDraft((current) => ({ ...current, font_scale }))}
          />
          <SelectRow
            label="Motion"
            value={draft.motion}
            options={["system", "reduce"] as const}
            onChange={(motion) => setDraft((current) => ({ ...current, motion }))}
          />
        </div>
        <div className="flex flex-wrap items-center gap-3 border-t border-line-soft pt-4">
          <Button onClick={save} disabled={!dirty}>
            <Icon name="check" className="h-4 w-4" /> Save locally
          </Button>
          <Button
            variant="secondary"
            onClick={() => { reset(); setMessage("Display preferences reset."); }}
          >
            Reset
          </Button>
          {message && <p role="status" className="text-sm text-success">{message}</p>}
          {!message && <p className="text-xs text-muted">No colour or contrast overrides are available.</p>}
        </div>
      </CardContent>
    </Card>
  );
}
