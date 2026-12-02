import { InputHTMLAttributes, forwardRef, useId } from "react";

interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
  error?: string;
  hint?: string;
}

const Input = forwardRef<HTMLInputElement, InputProps>(
  ({ className = "", label, error, hint, id: externalId, required, ...props }, ref) => {
    const autoId = useId();
    const id = externalId || autoId;
    const errorId = `${id}-error`;
    const hintId = `${id}-hint`;
    const describedBy = [hint ? hintId : null, error ? errorId : null].filter(Boolean).join(" ") || undefined;
    const message = error && !error.startsWith(label) ? `${label}: ${error}` : error;

    return (
      <div className="space-y-1.5">
        <label htmlFor={id} className="block text-sm font-medium text-ink">
          {label}
          {required && <span className="ml-1 text-danger" aria-hidden="true">*</span>}
          {required && <span className="sr-only"> (required)</span>}
        </label>
        {hint && <p id={hintId} className="text-xs text-muted">{hint}</p>}
        <input
          ref={ref}
          id={id}
          required={required}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          className={`block w-full rounded-chip border bg-canvas px-3 py-2.5 text-sm text-ink placeholder:text-muted transition-colors duration-150 focus:border-accent motion-reduce:transition-none ${
            error ? "border-danger" : "border-line"
          } ${className}`}
          {...props}
        />
        {error && (
          <p id={errorId} className="text-sm font-medium text-danger" role="alert">
            {message}
          </p>
        )}
      </div>
    );
  }
);

Input.displayName = "Input";
export { Input };
