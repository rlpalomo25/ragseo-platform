import type { SVGProps } from "react";

export type IconName =
  | "dashboard"
  | "docs"
  | "exports"
  | "pipeline"
  | "learning"
  | "agents"
  | "ingest"
  | "users"
  | "sun"
  | "moon"
  | "plus"
  | "check"
  | "x"
  | "retry"
  | "search"
  | "chevron-down"
  | "chevron-right"
  | "arrow-left"
  | "external"
  | "menu"
  | "alert"
  | "info"
  | "clock"
  | "stop"
  | "download"
  | "link"
  | "write"
  | "rewrite"
  | "eye"
  | "edit"
  | "trash"
  | "settings";

interface IconProps extends Omit<SVGProps<SVGSVGElement>, "name"> {
  name: IconName;
  className?: string;
}

/** Decorative by default; callers must supply aria-label on icon-only controls. */
export function Icon({ name, className = "h-5 w-5", ...props }: IconProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.75}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
      focusable="false"
      {...props}
    >
      {paths[name]}
    </svg>
  );
}

const paths: Record<IconName, React.ReactNode> = {
  dashboard: <><rect x="3" y="3" width="7" height="7" rx="1" /><rect x="14" y="3" width="7" height="7" rx="1" /><rect x="3" y="14" width="7" height="7" rx="1" /><rect x="14" y="14" width="7" height="7" rx="1" /></>,
  docs: <><path d="M4 4h11l5 5v11H4z" /><path d="M15 4v5h5" /><path d="M8 13h8M8 17h5" /></>,
  exports: <><path d="M12 3v12" /><path d="m7 10 5 5 5-5" /><path d="M4 19h16" /></>,
  pipeline: <><circle cx="5" cy="12" r="2" /><circle cx="12" cy="12" r="2" /><circle cx="19" cy="12" r="2" /><path d="M7 12h3M14 12h3" /></>,
  learning: <><path d="M4 19V9m5 10V5m5 14v-7m5 7V8" /><path d="M3 21h18" /></>,
  agents: <><rect x="4" y="8" width="16" height="12" rx="2" /><path d="M12 4v4" /><circle cx="12" cy="3" r="1" /><circle cx="9" cy="14" r="1" /><circle cx="15" cy="14" r="1" /></>,
  ingest: <><path d="M12 3v12" /><path d="m7 10 5 5 5-5" /><path d="M5 20h14" /></>,
  users: <><circle cx="9" cy="8" r="3" /><path d="M3 20c0-3 2.7-5 6-5s6 2 6 5" /><path d="M16 5a3 3 0 010 6m2 3c2 .7 3 2.2 3 4" /></>,
  sun: <><circle cx="12" cy="12" r="4" /><path d="M12 2v2m0 16v2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4M2 12h2m16 0h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></>,
  moon: <path d="M21 12.8A9 9 0 1111.2 3 7 7 0 0021 12.8z" />,
  plus: <path d="M12 5v14M5 12h14" />,
  check: <path d="m5 12 4 4 10-10" />,
  x: <path d="M6 6l12 12M18 6 6 18" />,
  retry: <><path d="M20 11a8 8 0 10-2 6" /><path d="M20 4v7h-7" /></>,
  search: <><circle cx="11" cy="11" r="6" /><path d="m16 16 5 5" /></>,
  "chevron-down": <path d="m6 9 6 6 6-6" />,
  "chevron-right": <path d="m9 6 6 6-6 6" />,
  "arrow-left": <><path d="M20 12H4" /><path d="m10 6-6 6 6 6" /></>,
  external: <><path d="M14 4h6v6" /><path d="M20 4 10 14" /><path d="M18 14v6H4V6h6" /></>,
  menu: <path d="M4 7h16M4 12h16M4 17h16" />,
  alert: <><path d="M12 3 2 20h20L12 3z" /><path d="M12 9v5m0 3h.01" /></>,
  info: <><circle cx="12" cy="12" r="9" /><path d="M12 11v6m0-9h.01" /></>,
  clock: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>,
  stop: <rect x="6" y="6" width="12" height="12" rx="1" />,
  download: <><path d="M12 3v12" /><path d="m7 10 5 5 5-5" /><path d="M4 19h16" /></>,
  link: <><path d="M10 13a4 4 0 000 6l2 2a4 4 0 006-6l-1-1" /><path d="M14 11a4 4 0 000-6l-2-2a4 4 0 00-6 6l1 1" /></>,
  write: <><path d="M12 20h9" /><path d="M16.5 3.5a2.1 2.1 0 013 3L7 19l-4 1 1-4Z" /></>,
  rewrite: <><path d="M4 12a8 8 0 0113.7-5.6L20 9" /><path d="M20 4v5h-5" /><path d="M20 12a8 8 0 01-13.7 5.6L4 15" /><path d="M4 20v-5h5" /></>,
  eye: <><path d="M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6-10-6-10-6Z" /><circle cx="12" cy="12" r="2.5" /></>,
  edit: <><path d="M4 20h4l11-11a2 2 0 00-3-3L5 17v3Z" /><path d="M14 7l3 3" /></>,
  trash: <><path d="M4 7h16" /><path d="M10 11v6m4-6v6" /><path d="M6 7l1 13h10l1-13" /><path d="M9 7V4h6v3" /></>,
  settings: <><path d="M4 7h9m4 0h3M4 17h3m4 0h9" /><circle cx="15" cy="7" r="2" /><circle cx="9" cy="17" r="2" /></>,
};
