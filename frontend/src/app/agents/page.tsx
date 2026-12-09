"use client";

import useSWR from "swr";
import { useState, useCallback, useId } from "react";
import { apiFetch } from "@/lib/api";
import { AppShell } from "@/components/layout/AppShell";
import { ChatPanel } from "@/components/chat/ChatPanel";
import { Spinner } from "@/components/ui/Spinner";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Modal } from "@/components/ui/Modal";

interface Agent {
  name: string;
  display_name: string;
  status: string;
}

interface AgentTask {
  id: string;
  agent_type: string;
  status: string;
  input_data: Record<string, unknown>;
  output_data: Record<string, unknown> | null;
  error_message: string | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
}

const fetcher = (url: string) => apiFetch<{ agents: Agent[] }>(url);
const tasksFetcher = (url: string) => apiFetch<{ tasks: AgentTask[] }>(url);

export default function AgentsPage() {
  return (
    <AppShell
      eyebrow="Automation"
      title="Agents"
      description="Ask an agent about doctrine, or run an agent against your doctrine library."
    >
      <AgentsContent />
    </AppShell>
  );
}

function AgentsContent() {
  const { data, isLoading } = useSWR("/api/agents", fetcher);
  const { data: tasksData, mutate: mutateTasks } = useSWR("/api/agents/tasks?limit=20", tasksFetcher);
  const [runAgent, setRunAgent] = useState<string | null>(null);

  return (
    <div>
      <section aria-labelledby="chat-heading" className="mb-10">
        <h2 id="chat-heading" className="mb-3 text-lg font-semibold text-ink">
          Chat with an agent
        </h2>
        <ChatPanel />
      </section>

      <section aria-labelledby="available-agents-heading">
        <h2 id="available-agents-heading" className="eyebrow mb-3">Available Agents</h2>
        <div className="mb-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {isLoading ? (
            <div className="col-span-full flex justify-center py-8">
              <Spinner size="lg" />
            </div>
          ) : (
            data?.agents.map((agent) => (
              <div key={agent.name} className="panel p-5">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <h3 className="text-lg font-semibold text-ink">
                      {agent.display_name}
                    </h3>
                    <p className="mt-1 break-words text-sm text-muted">{agent.name}</p>
                  </div>
                  <Badge variant="success">{agent.status}</Badge>
                </div>
                <Button
                  variant="secondary"
                  onClick={() => setRunAgent(agent.name)}
                  className="mt-4 w-full"
                >
                  Run Agent
                </Button>
              </div>
            ))
          )}
        </div>
      </section>

      <section aria-labelledby="recent-tasks-heading">
        <h2 id="recent-tasks-heading" className="mb-4 text-lg font-semibold text-ink">Recent Tasks</h2>
        {tasksData && tasksData.tasks.length === 0 && (
          <p className="text-sm text-muted">No tasks run yet.</p>
        )}
        <div className="space-y-3">
          {tasksData?.tasks.map((task) => (
            <TaskRow key={task.id} task={task} />
          ))}
        </div>
      </section>

      {runAgent && (
        <RunAgentModal
          agentType={runAgent}
          onClose={() => setRunAgent(null)}
          onRun={() => {
            setRunAgent(null);
            mutateTasks();
          }}
        />
      )}
    </div>
  );
}

function statusVariant(status: string): "success" | "warning" | "danger" | "info" | "default" {
  switch (status) {
    case "completed": return "success";
    case "running": return "info";
    case "pending": return "warning";
    case "failed": return "danger";
    default: return "default";
  }
}

function TaskRow({ task }: { task: AgentTask }) {
  const [expanded, setExpanded] = useState(false);
  const detailsId = useId();

  return (
    <div className="panel">
      <button
        type="button"
        onClick={() => setExpanded(!expanded)}
        aria-expanded={expanded}
        aria-controls={detailsId}
        className="flex min-h-11 w-full items-center justify-between gap-3 p-4 text-left"
      >
        <div className="flex flex-wrap items-center gap-3">
          <span className="text-sm font-medium text-ink">{task.agent_type}</span>
          <Badge variant={statusVariant(task.status)}>{task.status}</Badge>
        </div>
        <span className="text-xs text-muted">
          {new Intl.DateTimeFormat("en-US", {
            dateStyle: "medium",
            timeStyle: "short",
          }).format(new Date(task.created_at))}
        </span>
      </button>
      <div id={detailsId} hidden={!expanded} className="border-t border-line-soft px-4 pb-4">
        {expanded && (
          <>
            <div className="mt-3">
              <h3 className="eyebrow">Input</h3>
              <pre className="scroll-region mt-1 rounded-chip border border-line-soft bg-canvas p-3 text-xs text-ink">
                {JSON.stringify(task.input_data, null, 2)}
              </pre>
            </div>
            {task.output_data && (
              <div className="mt-3">
                <h3 className="eyebrow">Output</h3>
                <pre className="scroll-region mt-1 rounded-chip border border-line-soft bg-canvas p-3 text-xs text-ink">
                  {JSON.stringify(task.output_data, null, 2)}
                </pre>
              </div>
            )}
            {task.error_message && (
              <div className="mt-3">
                <h3 className="eyebrow text-danger">Error</h3>
                <pre className="scroll-region mt-1 rounded-chip border border-line-soft bg-canvas p-3 text-xs text-danger">
                  {task.error_message}
                </pre>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}

function RunAgentModal({
  agentType,
  onClose,
  onRun,
}: {
  agentType: string;
  onClose: () => void;
  onRun: () => void;
}) {
  const [request, setRequest] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const requestError = error && !error.startsWith("Request / Content Brief")
    ? `Request / Content Brief: ${error}`
    : error;

  const handleSubmit = useCallback(async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      await apiFetch("/api/agents/run", {
        method: "POST",
        body: JSON.stringify({
          agent_type: agentType,
          input_data: { request },
        }),
      });
      onRun();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run agent");
    } finally {
      setLoading(false);
    }
  }, [agentType, request, onRun]);

  return (
    <Modal open={true} onClose={onClose} title={`Run ${agentType}`}>
      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label htmlFor="request" className="block text-sm font-medium text-ink">
            Request / Content Brief
            <span className="ml-1 text-danger" aria-hidden="true">*</span>
            <span className="sr-only"> (required)</span>
          </label>
          <textarea
            id="request"
            rows={5}
            value={request}
            onChange={(e) => setRequest(e.target.value)}
            placeholder="Describe the content request you want the agent to process…"
            className="mt-1 block min-h-11 w-full rounded-chip border border-line bg-canvas px-3 py-2 text-sm text-ink placeholder:text-muted focus:border-accent"
            aria-invalid={Boolean(requestError) || undefined}
            aria-describedby={requestError ? "request-error" : undefined}
            required
          />
        </div>
        {requestError && (
          <p id="request-error" className="text-sm font-medium text-danger" role="alert">
            {requestError}
          </p>
        )}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={loading}>Run</Button>
        </div>
      </form>
    </Modal>
  );
}
