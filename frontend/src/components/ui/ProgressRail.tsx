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
  done: "border-success bg-success text-success",
  active: "border-accent bg-accent text-accent-ink",
  pending: "border-line bg-canvas text-muted",
  failed: "border-danger bg-danger text-danger-ink",
};

/** The text summary carries the meaning; the rail itself is decorative. */
export function ProgressRail({ stages, summary, compact = false }: ProgressRailProps) {
  return (
    <div className="flex items-center gap-3">
      <ol className="flex items-center" aria-hidden="true">
        {stages.map((stage, index) => (
          <li key={stage.label} className="flex items-center">
            <span
              className={`flex h-5 w-5 items-center justify-center rounded-full border-2 font-mono text-[10px] font-bold ${stateStyle[stage.state]}`}
            >
              {stage.state === "done" ? <Icon name="check" className="h-3 w-3" /> : index + 1}
            </span>
            {index < stages.length - 1 && (
              <span className={`h-px w-4 ${stage.state === "done" ? "bg-success" : "bg-line"}`} />
            )}
          </li>
        ))}
      </ol>
      <span className={compact ? "text-xs text-muted" : "text-xs font-medium text-muted"}>{summary}</span>
    </div>
  );
}
