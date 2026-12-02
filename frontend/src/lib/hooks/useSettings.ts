"use client";

import { useCallback, useEffect, useState } from "react";
import useSWR from "swr";
import { apiFetch } from "@/lib/api";
import type { SettingsDocument, SettingsSection } from "@/types/settings";

type FieldValue = string | number;
type SectionValues = Record<string, FieldValue>;

/** One admin settings document; source/status data is read-only in the UI. */
export function useSettings() {
  return useSWR<SettingsDocument>(
    "/api/settings",
    (url: string) => apiFetch<SettingsDocument>(url),
    { revalidateOnFocus: false }
  );
}

export async function saveSettings(
  section: SettingsSection,
  values: SectionValues
): Promise<{ section: SettingsSection; values: SectionValues }> {
  return apiFetch("/api/settings", {
    method: "PATCH",
    body: JSON.stringify({ section, values }),
  });
}

/** Local form state for one section with explicit dirty state and beforeunload guard. */
export function useSettingsSection(section: SettingsSection) {
  const { data, isLoading, error: loadError, mutate } = useSettings();
  const initial = data?.values[section] as SectionValues | undefined;
  const [values, setValues] = useState<SectionValues>(initial ?? {});
  const [dirty, setDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  const [actionError, setActionError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (initial) {
      setValues(initial);
      setDirty(false);
    }
  }, [initial]);

  useEffect(() => {
    if (!dirty) return;
    const warn = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  const setField = useCallback((key: string, value: FieldValue) => {
    setValues((current) => ({ ...current, [key]: value }));
    setDirty(true);
    setMessage("");
    setActionError("");
  }, []);

  const save = useCallback(async () => {
    setSaving(true);
    setActionError("");
    setMessage("");
    try {
      await saveSettings(section, values);
      await mutate();
      setDirty(false);
      setMessage("Settings saved and recorded in the audit log.");
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not save settings");
    } finally {
      setSaving(false);
    }
  }, [mutate, section, values]);

  const reset = useCallback(() => {
    if (initial) setValues(initial);
    setDirty(false);
    setMessage("");
    setActionError("");
  }, [initial]);

  return {
    data,
    isLoading,
    loadError,
    values,
    setField,
    save,
    saving,
    dirty,
    reset,
    actionError,
    message,
  };
}
