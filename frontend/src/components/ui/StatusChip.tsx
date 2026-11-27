import { Icon, type IconName } from "@/components/ui/Icon";

export type ChipVariant = "neutral" | "accent" | "info" | "success" | "warning" | "danger";

interface StatusChipProps {
  children: React.ReactNode;
  variant?: ChipVariant;
  icon?: IconName;
  className?: string;
  title?: string;
}

const text: Record<ChipVariant, string> = {
  neutral: "text-muted",
  accent: "text-accent",
  info: "text-info",
  success: "text-success",
  warning: "text-warning",
  danger: "text-danger",
};

const defaultIcon: Record<ChipVariant, IconName> = {
  neutral: "info",
  accent: "chevron-right",
  info: "clock",
  success: "check",
  warning: "alert",
  danger: "x",
};

/** Text + icon + colour: status never depends on colour alone. */
export function StatusChip({ children, variant = "neutral", icon, className = "", title }: StatusChipProps) {
  return (
    <span
      title={title}
      className={`inline-flex min-h-7 items-center gap-1.5 rounded-chip border border-line bg-raised px-2 py-0.5 text-xs font-semibold ${text[variant]} ${className}`}
    >
      <Icon name={icon ?? defaultIcon[variant]} className="h-3.5 w-3.5 shrink-0" />
      <span>{children}</span>
    </span>
  );
}
