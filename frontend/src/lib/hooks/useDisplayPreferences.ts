"use client";

import { useCallback, useEffect, useState } from "react";

const STORAGE_KEY = "hephaestus-display-preferences";

export type DisplayPreferences = {
  theme: "dark" | "light";
  density: "comfortable" | "compact";
  font_scale: 100 | 110 | 125;
  motion: "system" | "reduce";
};

const DEFAULTS: DisplayPreferences = {
  theme: "dark",
  density: "comfortable",
  font_scale: 100,
  motion: "system",
};

function load(): DisplayPreferences {
  if (typeof window === "undefined") return DEFAULTS;
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return DEFAULTS;
    const parsed = JSON.parse(raw) as Partial<DisplayPreferences>;
    return { ...DEFAULTS, ...parsed };
  } catch {
    return DEFAULTS;
  }
}

/** Per-admin-browser display preferences. No server write and no new colours. */
export function useDisplayPreferences() {
  const [preferences, setPreferences] = useState<DisplayPreferences>(load);

  useEffect(() => {
    const root = document.documentElement;
    root.dataset.density = preferences.density;
    root.dataset.fontScale = String(preferences.font_scale);
    root.dataset.motion = preferences.motion;
    root.classList.toggle("dark", preferences.theme === "dark");
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(preferences));
    window.localStorage.setItem("ragseo-theme", preferences.theme);
  }, [preferences]);

  const update = useCallback((patch: Partial<DisplayPreferences>) => {
    setPreferences((current) => ({ ...current, ...patch }));
  }, []);

  const reset = useCallback(() => setPreferences(DEFAULTS), []);

  return { preferences, update, reset };
}
