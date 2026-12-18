"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ChatMessage } from "@/components/chat/ChatMessage";
import { Button } from "@/components/ui/Button";
import { Spinner } from "@/components/ui/Spinner";
import {
  createChatThread,
  deleteChatThread,
  fetchChatThread,
  regenerateChatMessage,
  streamChatMessage,
  useChatThreads,
  useChatUsage,
} from "@/lib/hooks/useChat";
import type { ChatStreamHandlers } from "@/lib/hooks/useChat";
import type {
  ChatAgentType,
  ChatBrand,
  ChatContextStatus,
  ChatMessage as ChatMessageType,
  ChatThread,
} from "@/types/chat";

const AGENTS: Array<{ value: ChatAgentType; label: string }> = [
  { value: "analyst", label: "Analyst (Clio)" },
  { value: "router", label: "Router" },
  { value: "writer", label: "Writer" },
  { value: "auditor", label: "Auditor" },
];

const BRANDS: Array<{ value: ChatBrand | ""; label: string }> = [
  { value: "", label: "All brands" },
  { value: "mastershield", label: "MasterShield" },
  { value: "kleangutter", label: "Klean Gutter" },
  { value: "mmgg", label: "MMGG" },
];

const SUGGESTIONS: Record<ChatAgentType, string[]> = {
  analyst: [
    "Why did you rank this keyword where you did?",
    "Which evidence is strongest and weakest?",
  ],
  router: [
    "How should I classify a pricing page for MasterShield?",
    "Which doctrine applies to a comparison page?",
  ],
  writer: [
    "How should a gutter guard cost page be structured?",
    "What makes a page pass the zero-click defense?",
  ],
  auditor: [
    "What causes a critical audit failure?",
    "Which checks are content scope versus packaging scope?",
  ],
};

function updateMessage(
  messages: ChatMessageType[],
  id: string,
  update: (message: ChatMessageType) => ChatMessageType
): ChatMessageType[] {
  return messages.map((message) => (message.id === id ? update(message) : message));
}

function formatDate(value: string): string {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

function formatTokens(value: number): string {
  if (value >= 1_000_000) return `${(value / 1_000_000).toFixed(1)}m`;
  if (value >= 1_000) return `${(value / 1_000).toFixed(1)}k`;
  return String(value);
}

function readThreadParam(): string | null {
  if (typeof window === "undefined") return null;
  const id = new URLSearchParams(window.location.search).get("thread");
  return id && id.trim() ? id : null;
}

function setThreadUrl(id: string | null): void {
  if (typeof window === "undefined") return;
  const next = id ? `/agents?thread=${encodeURIComponent(id)}` : "/agents";
  const current = `${window.location.pathname}${window.location.search}`;
  if (current !== next) {
    window.history.replaceState(null, "", next);
  }
}

function isAbortError(error: unknown): boolean {
  return (
    typeof error === "object" &&
    error !== null &&
    (error as { name?: string }).name === "AbortError"
  );
}

export function ChatPanel() {
  const { data: threadsData, isLoading: threadsLoading, mutate: mutateThreads } =
    useChatThreads();
  const { data: usage, mutate: mutateUsage } = useChatUsage();
  const [agentType, setAgentType] = useState<ChatAgentType>("writer");
  const [brand, setBrand] = useState<ChatBrand | "">("");
  const [activeThreadId, setActiveThreadId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessageType[]>([]);
  const [loadingThread, setLoadingThread] = useState(false);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [error, setError] = useState("");
  const [announcement, setAnnouncement] = useState("");
  const [showJump, setShowJump] = useState(false);

  const listRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const pinnedRef = useRef(true);
  const abortRef = useRef<AbortController | null>(null);
  const streamingRef = useRef(false);

  const threads = useMemo<ChatThread[]>(
    () => threadsData?.threads ?? [],
    [threadsData]
  );

  useEffect(() => {
    streamingRef.current = streaming;
  }, [streaming]);

  // Pin to the newest message only while the user is already at the bottom.
  // The sentinel is the last child of the scroll region; when it leaves the
  // viewport the user has scrolled up and must not be yanked back.
  useEffect(() => {
    const root = listRef.current;
    const sentinel = endRef.current;
    if (!root || !sentinel || typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver(
      (entries) => {
        const entry = entries[0];
        if (!entry) return;
        pinnedRef.current = entry.isIntersecting;
        setShowJump(!entry.isIntersecting);
      },
      { root, rootMargin: "0px 0px 40px 0px" }
    );
    observer.observe(sentinel);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!pinnedRef.current) return;
    const node = listRef.current;
    if (node) node.scrollTop = node.scrollHeight;
  }, [messages]);

  const selectThread = useCallback(async (id: string, updateUrl = true) => {
    if (streamingRef.current) return;
    setError("");
    setLoadingThread(true);
    try {
      const detail = await fetchChatThread(id);
      setActiveThreadId(detail.thread.id);
      setAgentType(detail.thread.agent_type);
      setBrand((detail.thread.brand as ChatBrand) || "");
      pinnedRef.current = true;
      setShowJump(false);
      setMessages(detail.messages);
      if (updateUrl) setThreadUrl(detail.thread.id);
      setAnnouncement(`Opened chat ${detail.thread.title}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not open that chat.");
      // Drop a stale/deleted ?thread= id so a reload does not retry it.
      setThreadUrl(null);
    } finally {
      setLoadingThread(false);
    }
  }, []);

  const startNewChat = useCallback((updateUrl = true) => {
    if (streamingRef.current) return;
    setActiveThreadId(null);
    setMessages([]);
    setError("");
    setInput("");
    setShowJump(false);
    pinnedRef.current = true;
    if (updateUrl) setThreadUrl(null);
    setAnnouncement("New chat ready.");
    textareaRef.current?.focus();
  }, []);

  // Deep links and Back/Forward: ?thread=<id> is the source of truth on load,
  // and popstate restores the thread without a Next.js RSC round-trip.
  useEffect(() => {
    const initial = readThreadParam();
    if (initial) void selectThread(initial, false);

    const onPopState = () => {
      const id = readThreadParam();
      if (id) {
        void selectThread(id, false);
      } else {
        startNewChat(false);
      }
    };
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, [selectThread, startNewChat]);

  function changeAgent(value: ChatAgentType) {
    if (streaming) return;
    setAgentType(value);
    setActiveThreadId(null);
    setMessages([]);
    setError("");
    setThreadUrl(null);
    setAnnouncement(`Switched to the ${value} agent. This is a new chat.`);
  }

  function changeBrand(value: ChatBrand | "") {
    if (streaming) return;
    setBrand(value);
    setActiveThreadId(null);
    setMessages([]);
    setError("");
    setThreadUrl(null);
    setAnnouncement("Brand scope changed. This is a new chat.");
  }

  async function handleDelete(id: string) {
    if (streaming) return;
    try {
      await deleteChatThread(id);
      if (activeThreadId === id) {
        setActiveThreadId(null);
        setMessages([]);
        setThreadUrl(null);
      }
      await mutateThreads();
      setAnnouncement("Chat deleted.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete that chat.");
    }
  }

  function streamHandlers(assistantId: string): ChatStreamHandlers {
    return {
      onToken: (chunk) => {
        setMessages((previous) =>
          updateMessage(previous, assistantId, (message) => ({
            ...message,
            content: message.content + chunk,
          }))
        );
      },
      onDone: (payload) => {
        setMessages((previous) =>
          updateMessage(previous, assistantId, (message) => ({
            ...message,
            id: payload.message_id,
            content: payload.content || message.content,
            citations: payload.citations || [],
            context_status: (payload.context_status || {}) as ChatContextStatus,
            action: payload.action,
            error: payload.error,
          }))
        );
        setAnnouncement("Answer received.");
      },
      onError: (detail) => {
        setAnnouncement("The assistant failed to answer.");
        setError(detail);
        setMessages((previous) =>
          updateMessage(previous, assistantId, (message) => ({
            ...message,
            content: message.content || "The assistant could not finish that answer.",
            error: detail,
          }))
        );
      },
    };
  }

  async function settleAborted(threadId: string, assistantId: string) {
    setAnnouncement("Answer stopped.");
    setError("");
    setMessages((previous) =>
      updateMessage(previous, assistantId, (message) => ({
        ...message,
        context_status: { ...message.context_status, stopped: true },
      }))
    );
    // The server persists the partial answer in its generator teardown; give
    // it a beat, then reload the authoritative transcript.
    await new Promise((resolve) => setTimeout(resolve, 600));
    try {
      const detail = await fetchChatThread(threadId);
      setMessages(detail.messages);
    } catch {
      // keep the partial text already on screen
    }
    await mutateThreads();
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = input.trim();
    if (!text || streaming) return;

    setError("");
    setStreaming(true);
    setAnnouncement("Assistant is responding.");

    let threadId = activeThreadId;
    const assistantId = `streaming-${Date.now()}`;
    const controller = new AbortController();
    abortRef.current = controller;

    try {
      if (!threadId) {
        const thread = await createChatThread(agentType, brand || null);
        threadId = thread.id;
        setActiveThreadId(thread.id);
        setThreadUrl(thread.id);
        await mutateThreads();
      }

      const now = new Date().toISOString();
      const userMessage: ChatMessageType = {
        id: `local-user-${Date.now()}`,
        thread_id: threadId,
        role: "user",
        content: text,
        citations: [],
        context_status: {},
        action: null,
        created_at: now,
      };
      const assistantMessage: ChatMessageType = {
        id: assistantId,
        thread_id: threadId,
        role: "assistant",
        content: "",
        citations: [],
        context_status: {},
        action: null,
        created_at: now,
      };

      pinnedRef.current = true;
      setShowJump(false);
      setMessages((previous) => [...previous, userMessage, assistantMessage]);
      setInput("");

      await streamChatMessage(threadId, text, streamHandlers(assistantId), controller.signal);

      const detail = await fetchChatThread(threadId);
      setMessages(detail.messages);
      await mutateThreads();
      void mutateUsage();
    } catch (err) {
      if (isAbortError(err) && threadId) {
        await settleAborted(threadId, assistantId);
      } else {
        setError(err instanceof Error ? err.message : "The assistant could not answer.");
        await mutateThreads();
      }
    } finally {
      if (abortRef.current === controller) abortRef.current = null;
      setStreaming(false);
      textareaRef.current?.focus();
    }
  }

  async function handleRegenerate(message: ChatMessageType) {
    if (streaming || !activeThreadId) return;
    const threadId = activeThreadId;
    const assistantId = `streaming-${Date.now()}`;
    const controller = new AbortController();
    abortRef.current = controller;

    setError("");
    setStreaming(true);
    setAnnouncement("Regenerating answer.");
    pinnedRef.current = true;
    setShowJump(false);
    setMessages((previous) =>
      previous.map((item) =>
        item.id === message.id
          ? {
              ...item,
              id: assistantId,
              content: "",
              citations: [],
              context_status: {},
              action: null,
              error: null,
            }
          : item
      )
    );

    try {
      await regenerateChatMessage(
        threadId,
        message.id,
        streamHandlers(assistantId),
        controller.signal
      );
      const detail = await fetchChatThread(threadId);
      setMessages(detail.messages);
      await mutateThreads();
      void mutateUsage();
    } catch (err) {
      if (isAbortError(err)) {
        await settleAborted(threadId, assistantId);
      } else {
        setAnnouncement("The assistant failed to answer.");
        setError(err instanceof Error ? err.message : "The assistant could not answer.");
        try {
          const detail = await fetchChatThread(threadId);
          setMessages(detail.messages);
        } catch {
          // keep whatever is on screen
        }
      }
    } finally {
      if (abortRef.current === controller) abortRef.current = null;
      setStreaming(false);
      textareaRef.current?.focus();
    }
  }

  function stopStreaming() {
    abortRef.current?.abort();
  }

  function jumpToLatest() {
    pinnedRef.current = true;
    setShowJump(false);
    const node = listRef.current;
    if (node) node.scrollTo({ top: node.scrollHeight, behavior: "smooth" });
  }

  function applySuggestion(suggestion: string) {
    setInput(suggestion);
    textareaRef.current?.focus();
  }

  const activeThread = threads.find((thread) => thread.id === activeThreadId);
  const lastMessageId =
    messages.length > 0 ? messages[messages.length - 1].id : null;

  return (
    <div className="grid gap-4 lg:grid-cols-[260px_minmax(0,1fr)]">
      <aside aria-label="Saved chats" className="panel p-3">
        <div className="flex items-center justify-between gap-2">
          <h3 className="eyebrow">Saved chats</h3>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={() => startNewChat()}
            disabled={streaming}
          >
            New
          </Button>
        </div>

        {threadsLoading ? (
          <div className="flex justify-center py-6">
            <Spinner />
          </div>
        ) : threads.length === 0 ? (
          <p className="mt-3 text-sm text-muted">No saved chats yet.</p>
        ) : (
          <nav aria-label="Chat history" className="mt-2">
            <ul className="space-y-1">
              {threads.map((thread) => (
                <li key={thread.id} className="flex items-center gap-1">
                  <button
                    type="button"
                    onClick={() => selectThread(thread.id)}
                    aria-current={activeThreadId === thread.id ? "true" : undefined}
                    disabled={streaming}
                    className={`min-h-11 min-w-0 flex-1 rounded-chip px-2 py-2 text-left text-sm transition-colors hover:bg-raised disabled:opacity-50 ${
                      activeThreadId === thread.id
                        ? "bg-raised font-semibold text-ink"
                        : "text-muted"
                    }`}
                  >
                    <span className="block truncate text-ink">{thread.title}</span>
                    <span className="mt-0.5 block text-xs text-muted">
                      {thread.agent_type} · {thread.message_count ?? 0} messages ·{" "}
                      {formatDate(thread.updated_at)}
                    </span>
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDelete(thread.id)}
                    disabled={streaming}
                    aria-label={`Delete chat ${thread.title}`}
                    className="min-h-11 min-w-11 rounded-chip px-2 text-sm text-muted hover:bg-raised hover:text-danger disabled:opacity-50"
                  >
                    ×
                  </button>
                </li>
              ))}
            </ul>
          </nav>
        )}
      </aside>

      <div className="panel flex min-h-[520px] flex-col p-4">
        <div className="flex flex-wrap items-end gap-3 border-b border-line-soft pb-3">
          <div>
            <label htmlFor="chat-agent" className="block text-sm font-medium text-ink">
              Agent
            </label>
            <select
              id="chat-agent"
              value={agentType}
              onChange={(event) => changeAgent(event.target.value as ChatAgentType)}
              disabled={streaming}
              className="mt-1 min-h-11 rounded-chip border border-line bg-canvas px-3 py-2 text-sm text-ink disabled:opacity-50"
            >
              {AGENTS.map((agent) => (
                <option key={agent.value} value={agent.value}>
                  {agent.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="chat-brand" className="block text-sm font-medium text-ink">
              Brand
            </label>
            <select
              id="chat-brand"
              value={brand}
              onChange={(event) => changeBrand(event.target.value as ChatBrand | "")}
              disabled={streaming}
              className="mt-1 min-h-11 rounded-chip border border-line bg-canvas px-3 py-2 text-sm text-ink disabled:opacity-50"
            >
              {BRANDS.map((option) => (
                <option key={option.value || "all"} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
          <p className="ml-auto max-w-[34ch] text-xs text-muted">
            Read-only advice. The writer can propose a job from an approved plan; it
            starts only after you confirm.
          </p>
        </div>

        {usage && (
          <p className="mt-2 text-xs text-muted">
            Last {usage.days} days: {usage.totals.messages} message
            {usage.totals.messages === 1 ? "" : "s"} ·{" "}
            {formatTokens(usage.totals.input_tokens)} in /{" "}
            {formatTokens(usage.totals.output_tokens)} out
            {usage.prices_configured &&
            typeof usage.totals.estimated_cost_usd === "number"
              ? ` · $${usage.totals.estimated_cost_usd.toFixed(2)}`
              : ""}
            {usage.budget.enforced
              ? ` · today ${formatTokens(usage.budget.used_24h)} / ${formatTokens(
                  usage.budget.daily_tokens
                )} tokens`
              : ""}
          </p>
        )}

        <p className="sr-only" role="status" aria-live="polite">
          {announcement}
        </p>

        {error && (
          <p className="mt-3 text-sm font-medium text-danger" role="alert">
            {error}
          </p>
        )}

        <div
          ref={listRef}
          role="log"
          aria-label="Conversation"
          aria-live="off"
          aria-busy={streaming || loadingThread}
          className="scroll-region mt-3 min-h-[320px] flex-1 space-y-3 overflow-y-auto pr-1"
        >
          {loadingThread ? (
            <div className="flex justify-center py-10">
              <Spinner />
            </div>
          ) : messages.length === 0 ? (
            <div className="py-8">
              <h4 className="text-base font-semibold text-ink">
                Ask the {agentType} agent
              </h4>
              <p className="mt-1 max-w-[60ch] text-sm text-muted">
                Answers stay inside the retrieved doctrine. If the corpus has no
                evidence, the agent says so instead of guessing.
              </p>
              <div className="mt-4 flex flex-wrap gap-2">
                {SUGGESTIONS[agentType].map((suggestion) => (
                  <button
                    key={suggestion}
                    type="button"
                    onClick={() => applySuggestion(suggestion)}
                    className="min-h-11 rounded-chip border border-line-soft bg-canvas px-3 py-2 text-left text-sm text-ink hover:bg-raised"
                  >
                    {suggestion}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((message) => (
              <ChatMessage
                key={message.id}
                threadId={activeThreadId ?? message.thread_id}
                message={message}
                streaming={streaming && message.role === "assistant"}
                canRegenerate={
                  message.role === "assistant" &&
                  message.id === lastMessageId &&
                  message.action_status !== "created"
                }
                onRegenerate={() => handleRegenerate(message)}
                onActionConfirmed={async () => {
                  const detail = await fetchChatThread(
                    activeThreadId ?? message.thread_id
                  );
                  setMessages(detail.messages);
                  await mutateThreads();
                }}
              />
            ))
          )}
          <div ref={endRef} aria-hidden="true" className="h-px w-full" />
        </div>

        {showJump && messages.length > 0 && (
          <div className="mt-2 flex justify-center">
            <Button type="button" size="sm" variant="secondary" onClick={jumpToLatest}>
              Jump to latest
            </Button>
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-3 border-t border-line-soft pt-3">
          <label htmlFor="chat-input" className="sr-only">
            Message the {agentType} agent
          </label>
          <textarea
            id="chat-input"
            ref={textareaRef}
            rows={3}
            value={input}
            onChange={(event) => setInput(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                event.currentTarget.form?.requestSubmit();
              }
            }}
            placeholder={`Ask the ${agentType} agent…`}
            aria-describedby="chat-input-hint"
            className="block min-h-11 w-full rounded-chip border border-line bg-canvas px-3 py-2 text-sm text-ink placeholder:text-muted focus:border-accent"
          />
          <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
            <p id="chat-input-hint" className="text-xs text-muted">
              Enter sends. Shift+Enter adds a line.{" "}
              {activeThread
                ? `Chat: ${activeThread.title}`
                : "A new chat starts on your first message."}
            </p>
            <div className="flex items-center gap-2">
              {streaming && (
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={stopStreaming}
                >
                  Stop
                </Button>
              )}
              <Button
                type="submit"
                loading={streaming}
                disabled={!input.trim() || streaming}
              >
                Send
              </Button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
}
