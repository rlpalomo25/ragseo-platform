import { ButtonHTMLAttributes, forwardRef } from "react";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "danger" | "ghost";
  size?: "sm" | "md" | "lg";
  loading?: boolean;
}

const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className = "", variant = "primary", size = "md", loading, disabled, children, ...props }, ref) => {
    const base =
      "inline-flex min-h-11 items-center justify-center gap-2 rounded-chip font-semibold transition-colors disabled:pointer-events-none disabled:opacity-50";

    const variants = {
      primary: "bg-accent text-accent-ink hover:brightness-110 active:brightness-95",
      secondary:
        "border border-line bg-raised text-ink hover:bg-surface active:bg-canvas",
      danger: "bg-danger text-danger-ink hover:brightness-110 active:brightness-95",
      ghost: "text-muted hover:bg-raised hover:text-ink",
    };

    const sizes = {
      sm: "h-11 px-3 text-xs",
      md: "h-11 px-4 text-sm",
      lg: "h-12 px-6 text-sm",
    };

    return (
      <button
        ref={ref}
        className={`${base} ${variants[variant]} ${sizes[size]} ${className}`}
        disabled={disabled || loading}
        aria-busy={loading || undefined}
        {...props}
      >
        {loading && (
          <svg
            className="h-4 w-4 animate-spin"
            xmlns="http://www.w3.org/2000/svg"
            fill="none"
            viewBox="0 0 24 24"
            aria-hidden="true"
          >
            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
          </svg>
        )}
        {children}
        {loading && <span className="sr-only" role="status">Working</span>}
      </button>
    );
  }
);

Button.displayName = "Button";
export { Button };
