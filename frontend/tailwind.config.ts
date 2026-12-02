import type { Config } from "tailwindcss";

/** Semantic tokens resolve to CSS variables in globals.css so light/dark flip in one place. */
const token = (name: string) => `rgb(var(${name}) / <alpha-value>)`;

const config: Config = {
  darkMode: "class",
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        canvas: token("--canvas"),
        surface: token("--surface"),
        raised: token("--raised"),
        line: token("--line"),
        "line-soft": token("--line-soft"),
        ink: token("--ink"),
        muted: token("--muted"),
        accent: token("--accent"),
        "accent-ink": token("--accent-ink"),
        "danger-ink": token("--danger-ink"),
        info: token("--info"),
        success: token("--success"),
        warning: token("--warning"),
        danger: token("--danger"),
      },
      fontFamily: {
        sans: ["ui-sans-serif", "system-ui", "-apple-system", "Segoe UI", "Roboto", "sans-serif"],
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "Consolas", "monospace"],
      },
      borderRadius: {
        card: "6px",
        chip: "4px",
      },
    },
  },
  plugins: [],
};

export default config;
