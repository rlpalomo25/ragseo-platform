"use client";

import { useState, useCallback } from "react";
import { apiFetch } from "@/lib/api";
import type { User } from "@/types/auth";
import useSWR from "swr";
import { AppShell } from "@/components/layout/AppShell";
import { Spinner } from "@/components/ui/Spinner";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Modal } from "@/components/ui/Modal";
import { Icon } from "@/components/ui/Icon";

const fetcher = (url: string) => apiFetch<{ users: User[]; total: number }>(url);
const selectClass = "h-11 w-full rounded-chip border border-line bg-canvas px-3 text-sm text-ink";
const errorClass = "flex items-center gap-2 rounded-chip border border-danger bg-raised px-3 py-2 text-sm font-medium text-danger";

/** Associate an API message with the field it names; generic failures stay form-level. */
function fieldError(message: string, field: string) {
  if (!message.toLowerCase().includes(field.toLowerCase())) return undefined;
  return message.toLowerCase().startsWith(field.toLowerCase()) ? message : `${field}: ${message}`;
}

export default function AdminUsersPage() {
  return (
    <AppShell
      requireAdmin
      eyebrow="Administration"
      title="Users"
      description="Create accounts, reset access and manage who can approve content."
    >
      <UsersContent />
    </AppShell>
  );
}

function UsersContent() {
  const { data, isLoading, mutate } = useSWR("/api/users", fetcher);
  const [showCreate, setShowCreate] = useState(false);
  const [editUser, setEditUser] = useState<User | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [actionError, setActionError] = useState("");

  const deactivate = useCallback(
    async (user: User) => {
      if (!window.confirm(`Deactivate ${user.username}? They will be signed out and cannot log in again.`)) return;
      setBusyId(user.id);
      setActionError("");
      try {
        await apiFetch(`/api/users/${user.id}`, { method: "DELETE" });
        await mutate();
      } catch (err) {
        setActionError(err instanceof Error ? err.message : "Failed to deactivate user");
      } finally {
        setBusyId(null);
      }
    },
    [mutate]
  );

  const restore = useCallback(
    async (user: User) => {
      setBusyId(user.id);
      setActionError("");
      try {
        await apiFetch(`/api/users/${user.id}/restore`, { method: "POST" });
        await mutate();
      } catch (err) {
        setActionError(err instanceof Error ? err.message : "Failed to restore user");
      } finally {
        setBusyId(null);
      }
    },
    [mutate]
  );

  if (isLoading) {
    return (
      <div className="flex justify-center py-12">
        <Spinner size="lg" />
      </div>
    );
  }

  return (
    <div>
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h2 className="text-xl font-semibold tracking-tight text-ink">Users</h2>
          <p className="mt-1 text-sm text-muted">
            Manage user accounts & access.
          </p>
        </div>
        <Button onClick={() => setShowCreate(true)}><Icon name="plus" className="h-4 w-4" /> Create User</Button>
      </div>

      {actionError && (
        <p className={`mb-4 ${errorClass}`} role="alert">
          <Icon name="alert" className="h-4 w-4 shrink-0" />
          {actionError}
        </p>
      )}

      <div className="panel scroll-region overflow-hidden">
        <table className="min-w-full divide-y divide-line">
          <caption className="sr-only">User accounts and access</caption>
          <thead className="bg-raised">
            <tr>
              <th scope="col" className="eyebrow px-4 py-3 text-left">Username</th>
              <th scope="col" className="eyebrow px-4 py-3 text-left">Role</th>
              <th scope="col" className="eyebrow px-4 py-3 text-left">Status</th>
              <th scope="col" className="eyebrow px-4 py-3 text-left">Last Login</th>
              <th scope="col" className="eyebrow px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {data?.users.map((user) => (
              <tr key={user.id}>
                <td className="whitespace-nowrap px-4 py-3 text-sm font-medium text-ink">{user.username}</td>
                <td className="whitespace-nowrap px-4 py-3 text-sm">
                  <Badge variant={user.role === "admin" ? "info" : "default"}>{user.role}</Badge>
                </td>
                <td className="whitespace-nowrap px-4 py-3 text-sm">
                  {user.deleted_at ? (
                    <Badge variant="danger">Deleted</Badge>
                  ) : (
                    <Badge variant={user.is_active ? "success" : "warning"}>
                      {user.is_active ? "Active" : "Inactive"}
                    </Badge>
                  )}
                </td>
                <td className="whitespace-nowrap px-4 py-3 text-sm text-muted">
                  {user.last_login
                    ? new Intl.DateTimeFormat("en-US", { dateStyle: "medium", timeStyle: "short" }).format(new Date(user.last_login))
                    : "Never"}
                </td>
                <td className="whitespace-nowrap px-4 py-3 text-right text-sm">
                  <div className="flex items-center justify-end gap-3">
                    {user.deleted_at ? (
                      <Button size="sm" loading={busyId === user.id} onClick={() => restore(user)}>
                        Restore
                      </Button>
                    ) : (
                      <>
                        <button
                          type="button"
                          onClick={() => setEditUser(user)}
                          className="min-h-11 text-sm font-semibold text-accent hover:underline"
                        >
                          Edit
                        </button>
                        {user.is_active && (
                          <button
                            type="button"
                            onClick={() => deactivate(user)}
                            disabled={busyId === user.id}
                            className="min-h-11 text-sm font-semibold text-danger hover:underline disabled:opacity-50"
                          >
                            Deactivate
                          </button>
                        )}
                      </>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <CreateUserModal open={showCreate} onClose={() => setShowCreate(false)} onCreated={() => mutate()} />
      {editUser && (
        <EditUserModal user={editUser} onClose={() => setEditUser(null)} onUpdated={() => mutate()} />
      )}
    </div>
  );
}

function CreateUserModal({ open, onClose, onCreated }: { open: boolean; onClose: () => void; onCreated: () => void }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("writer");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const usernameError = fieldError(error, "username");
  const passwordError = fieldError(error, "password");
  const roleError = fieldError(error, "role");
  const generalError = error && !usernameError && !passwordError && !roleError ? error : "";

  const handleSubmit = useCallback(async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      await apiFetch("/api/users", {
        method: "POST",
        body: JSON.stringify({ username, password, role }),
      });
      onCreated();
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed");
    } finally {
      setLoading(false);
    }
  }, [username, password, role, onCreated, onClose]);

  return (
    <Modal open={open} onClose={onClose} title="Create User">
      <form onSubmit={handleSubmit} className="space-y-4">
        <Input
          label="Username"
          name="username"
          autoComplete="off"
          spellCheck={false}
          value={username}
          onChange={(e) => setUsername(e.target.value)}
          error={usernameError}
          required
        />
        <Input
          label="Password"
          name="password"
          type="password"
          autoComplete="new-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          error={passwordError}
          required
        />
        <div className="space-y-1.5">
          <label htmlFor="role" className="block text-sm font-medium text-ink">Role</label>
          <select
            id="role"
            value={role}
            onChange={(e) => setRole(e.target.value)}
            aria-invalid={roleError ? true : undefined}
            aria-describedby={roleError ? "create-role-error" : undefined}
            className={`${selectClass} ${roleError ? "border-danger" : ""}`}
          >
            <option value="writer">Writer</option>
            <option value="admin">Admin</option>
          </select>
          {roleError && (
            <p id="create-role-error" className={errorClass} role="alert">
              <Icon name="alert" className="h-4 w-4 shrink-0" />{roleError}
            </p>
          )}
        </div>
        {generalError && <p className={errorClass} role="alert"><Icon name="alert" className="h-4 w-4 shrink-0" />{generalError}</p>}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={loading}>Create</Button>
        </div>
      </form>
    </Modal>
  );
}

function EditUserModal({ user, onClose, onUpdated }: { user: User; onClose: () => void; onUpdated: () => void }) {
  const [role, setRole] = useState(user.role);
  const [isActive, setIsActive] = useState(user.is_active);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const roleError = fieldError(error ?? "", "role");
  const generalError = error && !roleError ? error : "";

  const handleSubmit = useCallback(async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      await apiFetch(`/api/users/${user.id}`, {
        method: "PUT",
        body: JSON.stringify({ role, is_active: isActive }),
      });
      onUpdated();
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update user");
    } finally {
      setLoading(false);
    }
  }, [user.id, role, isActive, onUpdated, onClose]);

  return (
    <Modal open={true} onClose={onClose} title={`Edit ${user.username}`}>
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="space-y-1.5">
          <label htmlFor="edit-role" className="block text-sm font-medium text-ink">Role</label>
          <select
            id="edit-role"
            value={role}
            onChange={(e) => setRole(e.target.value as "admin" | "writer")}
            aria-invalid={roleError ? true : undefined}
            aria-describedby={roleError ? "edit-role-error" : undefined}
            className={`${selectClass} ${roleError ? "border-danger" : ""}`}
          >
            <option value="writer">Writer</option>
            <option value="admin">Admin</option>
          </select>
          {roleError && (
            <p id="edit-role-error" className={errorClass} role="alert">
              <Icon name="alert" className="h-4 w-4 shrink-0" />{roleError}
            </p>
          )}
        </div>
        <div className="flex min-h-11 items-center gap-2">
          <input
            id="edit-active"
            type="checkbox"
            checked={isActive}
            onChange={(e) => setIsActive(e.target.checked)}
            className="h-5 w-5 min-h-0 rounded-chip border-line accent-accent"
          />
          <label htmlFor="edit-active" className="text-sm font-medium text-ink">Active</label>
        </div>
        {generalError && <p className={errorClass} role="alert"><Icon name="alert" className="h-4 w-4 shrink-0" />{generalError}</p>}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={loading}>Save</Button>
        </div>
      </form>
    </Modal>
  );
}
