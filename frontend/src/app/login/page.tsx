"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/hooks/useAuth";
import { Input } from "@/components/ui/Input";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { login } from "@/lib/auth";

export default function LoginPage() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [fieldErrors, setFieldErrors] = useState<{ username?: string; password?: string }>({});
  const [loading, setLoading] = useState(false);
  const { user, loading: authLoading, refresh } = useAuth();
  const router = useRouter();
  const errorRef = useRef<HTMLParagraphElement>(null);

  useEffect(() => {
    if (!authLoading && user) router.replace("/");
  }, [user, authLoading, router]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const errors: typeof fieldErrors = {};
    if (!username.trim()) errors.username = "Username is required.";
    if (!password) errors.password = "Password is required.";
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      setError("Sign in: correct the highlighted fields.");
      requestAnimationFrame(() => errorRef.current?.focus());
      return;
    }
    setFieldErrors({});
    setError("");
    setLoading(true);
    try {
      await login(username, password);
      await refresh();
      router.replace("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
      requestAnimationFrame(() => errorRef.current?.focus());
    } finally { setLoading(false); }
  };

  return (
    <main id="main-content" className="flex min-h-screen items-center justify-center bg-canvas px-4 py-10">
      <div className="login-frame">
        <div className="login-aside hidden lg:flex">
          <div>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/hephaestus-seo-engine-logo.jpg"
              alt=""
              aria-hidden="true"
              className="brand-mark"
            />
            <p className="mt-6 text-xl font-semibold tracking-tight text-ink">Hephaestus: SEO Engine</p>
            <p className="mt-1 text-sm text-muted">Control Room</p>
          </div>
          <p className="max-w-xs text-sm leading-6 text-muted">
            Doctrine-grounded content production: router, writer, auditor, and a human gate.
          </p>
        </div>
        <div className="p-8 sm:p-10">
          <h1 className="login-title">Sign in</h1>
          <p className="mt-2 text-sm text-muted">Use your platform credentials to continue.</p>
          {error && (
            <p ref={errorRef} tabIndex={-1} className="mt-5 rounded-chip border border-danger px-3 py-2 text-sm font-medium text-danger" role="alert">
              {error}
            </p>
          )}
          <form onSubmit={handleSubmit} className="mt-6 space-y-5" noValidate>
            <Input
              label="Username"
              name="username"
              autoComplete="username"
              spellCheck={false}
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="Enter username"
              error={fieldErrors.username}
              required
            />
            <Input
              label="Password"
              name="password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter password"
              error={fieldErrors.password}
              required
            />
            <Button type="submit" loading={loading} className="w-full">
              <Icon name="chevron-right" className="h-4 w-4" /> Sign in
            </Button>
          </form>
        </div>
      </div>
    </main>
  );
}
