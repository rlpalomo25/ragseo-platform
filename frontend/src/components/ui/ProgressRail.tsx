import { Icon } from "@/components/ui/Icon";

export interface RailStage {
  label: string;
  state: "done" | "active" | "pending" | "failed";
}

interface ProgressRailProps {
  stages: RailStage[];
  summary: string;
  compact?: boolean;
}

const stateStyle = {
  done: "bg-success text-accent-ink",
  active: "bg-accent text-accent-ink",
  pending: "bg-raised text-muted",
  failed: "bg-danger text-danger-ink",
};

/** The text summary carries the meaning; the rail itself is decorative. */
export function ProgressRail({ stages, summary, compact = false }: ProgressRailProps) {
  return (
    <div className="flex items-center gap-3">
      <ol className="flex items-center" aria-hidden="true">
        {stages.map((stage, index) => (
          <li key={stage.label} className="flex items-center">
            <span
              className={`flex h-5 w-5 items-center justify-center rounded-full font-mono text-[10px] font-semibold ${stateStyle[stage.state]}`}
            >
              {stage.state === "done" ? <Icon name="check" className="h-3 w-3" /> : index + 1}
            </span>
            {index < stages.length - 1 && (
              <span className={`h-px w-4 ${stage.state === "done" ? "bg-success" : "bg-line-soft"}`} />
            )}
          </li>
        ))}
      </ol>
      <span className={compact ? "text-xs text-muted" : "text-xs font-medium text-muted"}>{summary}</span>
    </div>
  );
}
