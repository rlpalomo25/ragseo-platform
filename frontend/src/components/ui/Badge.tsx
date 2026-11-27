import { StatusChip, type ChipVariant } from "@/components/ui/StatusChip";

interface BadgeProps {
  children: React.ReactNode;
  variant?: "default" | "success" | "warning" | "danger" | "info";
  className?: string;
}

const map: Record<NonNullable<BadgeProps["variant"]>, ChipVariant> = {
  default: "neutral",
  success: "success",
  warning: "warning",
  danger: "danger",
  info: "info",
};

/** Compatibility wrapper — all existing call sites now get icon + text + tokens. */
export function Badge({ children, variant = "default", className = "" }: BadgeProps) {
  return (
    <StatusChip variant={map[variant]} className={className}>
      {children}
    </StatusChip>
  );
}
