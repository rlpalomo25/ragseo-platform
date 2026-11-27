"use client";

const TYPES = [
  { value: "", label: "All types" },
  { value: "doctrine", label: "Doctrine" },
  { value: "agent", label: "Agents" },
  { value: "playbook", label: "Playbooks" },
  { value: "brand_module", label: "Brand" },
  { value: "system", label: "System" },
  { value: "schema", label: "Schema" },
  { value: "sop", label: "SOP" },
  { value: "misc", label: "Other" },
];

interface DocTypeProps {
  value: string;
  onChange: (value: string) => void;
}

export function DocType({ value, onChange }: DocTypeProps) {
  return (
    <div className="flex items-center gap-2 text-sm text-muted">
      <label htmlFor="doc-type" className="shrink-0 text-xs font-medium text-muted">Type</label>
      <select
        id="doc-type"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="h-11 rounded-chip border border-line bg-canvas px-3 text-xs font-medium text-ink transition-colors focus:border-accent focus:outline-none focus:ring-1 focus:ring-accent"
      >
        {TYPES.map((t) => (
          <option key={t.value} value={t.value}>
            {t.label}
          </option>
        ))}
      </select>
    </div>
  );
}