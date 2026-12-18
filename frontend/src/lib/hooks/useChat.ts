"use client";

import useSWR from "swr";
import { API_URL, apiFetch } from "@/lib/api";
import type {
  ChatActionResponse,
  ChatAgentType,
  ChatBrand,
  ChatDonePayload,
  ChatThread,
  ChatThreadDetail,
  ChatUsage,
} from "@/types/chat";

const fetcher = <T,>(url: string) => apiFetch<T>(url);

export function useChatThreads() {
  return useSWR<{ threads: ChatThread[] }>("/api/chat/threads", fetcher, {
    refreshInterval: 15000,
    revalidateOnFocus: false,
  });
}

export function useChatUsage(days = 30) {
  return useSWR<ChatUsage>(`/api/chat/usage?days=${days}`, fetcher, {
    refreshInterval: 60000,
    revalidateOnFocus: false,
  });
}

export async function fetchChatThread(id: string): Promise<ChatThreadDetail> {
  return apiFetch<ChatThreadDetail>(`/api/chat/threads/${id}`);
}

export interface ChatRunScope {
  runId: string;
  keyword: string;
  domain?: string | null;
}

export async function createChatThread(
  agentType: ChatAgentType,
  brand?: ChatBrand | null,
  jobId?: string | null,
  runScope?: ChatRunScope | null
): Promise<ChatThread> {
  return apiFetch<ChatThread>("/api/chat/threads", {
    method: "POST",
    body: JSON.stringify({
      agent_type: agentType,
      brand: brand || null,
      job_id: jobId || null,
      run_id: runScope?.runId || null,
      keyword: runScope?.keyword || null,
      domain: runScope?.domain || null,
    }),
  });
}

export async function deleteChatThread(id: string): Promise<{ deleted: boolean }> {
  return apiFetch<{ deleted: boolean }>(`/api/chat/threads/${id}`, {
    method: "DELETE",
  });
}

export async function confirmChatAction(
  threadId: string,
  messageId: string
): Promise<ChatActionResponse> {
  return apiFetch<ChatActionResponse>(
    `/api/chat/threads/${threadId}/messages/${messageId}/confirm-action`,
    { method: "POST" }
  );
}

export interface ChatStreamHandlers {
  onToken: (text: string) => void;
  onDone: (payload: ChatDonePayload) => void;
  onError: (detail: string) => void;
}

function parseFrame(frame: string): { event: string; data: string } {
  let event = "message";
  const data: string[] = [];
  for (const line of frame.split("\n")) {
    if (line.startsWith("event:")) {
      event = line.slice("event:".length).trim();
    } else if (line.startsWith("data:")) {
      data.push(line.slice("data:".length).trim());
    }
  }
  return { event, data: data.join("\n") };
}

async function throwForResponse(res: Response): Promise<void> {
  if (res.status === 401) {
    if (typeof window !== "undefined") window.location.href = "/login";
    throw new Error("Unauthorized");
  }
  if (!res.ok) {
    let detail = `Request failed: ${res.status}`;
    try {
      const body = await res.json();
      if (body?.detail) detail = body.detail;
    } catch {
      // keep the status message
    }
    throw new Error(detail);
  }
}

async function consumeStream(res: Response, handlers: ChatStreamHandlers): Promise<void> {
  if (!res.body) {
    throw new Error("Streaming is not supported in this browser.");
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let finished = false;

  while (!finished) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let separator = buffer.indexOf("\n\n");
    while (separator !== -1) {
      const frame = buffer.slice(0, separator);
      buffer = buffer.slice(separator + 2);
      separator = buffer.indexOf("\n\n");
      if (!frame.trim()) continue;

      const { event, data } = parseFrame(frame);
      // SSE comment frames (": connected", ": keepalive") carry no data and
      // only exist to keep the connection open.
      if (!data) continue;

      let payload: unknown;
      try {
        payload = JSON.parse(data);
      } catch {
        continue;
      }

      if (event === "token") {
        handlers.onToken((payload as { text?: string }).text ?? "");
      } else if (event === "done") {
        finished = true;
        handlers.onDone(payload as ChatDonePayload);
      } else if (event === "error") {
        finished = true;
        handlers.onError((payload as { detail?: string }).detail ?? "The assistant failed.");
      }
    }
  }
}

export async function streamChatMessage(
  threadId: string,
  content: string,
  handlers: ChatStreamHandlers,
  signal?: AbortSignal
): Promise<void> {
  const res = await fetch(`${API_URL}/api/chat/threads/${threadId}/messages/stream`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ content }),
    signal,
  });

  await throwForResponse(res);
  await consumeStream(res, handlers);
}

export async function regenerateChatMessage(
  threadId: string,
  messageId: string,
  handlers: ChatStreamHandlers,
  signal?: AbortSignal
): Promise<void> {
  const res = await fetch(
    `${API_URL}/api/chat/threads/${threadId}/messages/${messageId}/regenerate`,
    {
      method: "POST",
      credentials: "include",
      signal,
    }
  );

  await throwForResponse(res);
  await consumeStream(res, handlers);
}
