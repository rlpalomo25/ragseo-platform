"use client";

import ReactMarkdown from "react-markdown";
import { Button } from "@/components/ui/Button";
import { ChatActionCard } from "@/components/chat/ChatActionCard";
import type {
  ChatCitation,
  ChatContextStatus,
  ChatMessage as ChatMessageType,
} from "@/types/chat";

function citationsOf(message: ChatMessageType): ChatCitation[] {
  return Array.isArray(message.citations) ? message.citations : [];
}

function brandLabel(brand: string): string {
  if (brand === "mastershield") return "MasterShield";
  if (brand === "kleangutter") return "Klean Gutter";
  if (brand === "mmgg") return "MMGG";
  return brand;
}

function ContextLine({ status }: { status: ChatContextStatus }) {
  const bits: string[] = [];
  if (status.brand) bits.push(`Scope: ${brandLabel(status.brand)}`);
  if (status.doctrine_docs && status.doctrine_docs.length > 0) {
    bits.push(
      `${status.doctrine_docs.length} doctrine doc${status.doctrine_docs.length === 1 ? "" : "s"}`
    );
  }
  if (status.market_data === false) bits.push("market data unavailable");
  if (typeof status.approved_plans === "number") {
    bits.push(
      `${status.approved_plans} approved plan${status.approved_plans === 1 ? "" : "s"}`
    );
  }
  if (bits.length === 0) return null;
  return <p className="mt-2 text-xs text-muted">{bits.join(" · ")}</p>;
}

function UnsupportedCitations({ numbers }: { numbers: string[] }) {
  if (numbers.length === 0) return null;
  return (
    <p className="mt-2 text-sm font-medium text-warning" role="status">
      Unverified citation{numbers.length === 1 ? "" : "s"}:{" "}
      {numbers.map((number) => `Doc ${number}`).join(", ")}. These were not in the
      retrieved doctrine, so treat those claims as unsupported.
    </p>
  );
}

interface Props {
  threadId: string;
  message: ChatMessageType;
  streaming?: boolean;
  canRegenerate?: boolean;
  onActionConfirmed: () => void;
  onRegenerate?: () => void;
}

export function ChatMessage({
  threadId,
  message,
  streaming,
  canRegenerate,
  onActionConfirmed,
  onRegenerate,
}: Props) {
  const isUser = message.role === "user";
  const citations = citationsOf(message);
  const status = message.context_status || {};
  const stopped = status.stopped === true;
  const unsupported = status.unsupported_citations ?? [];
  const flagged = new Set(unsupported);

  return (
    <article
      className={`rounded-card border p-4 ${
        isUser ? "border-line-soft bg-raised" : "border-line-soft bg-canvas"
      }`}
      aria-label={isUser ? "Your message" : "Assistant message"}
    >
      <p className="eyebrow">{isUser ? "You" : "Assistant"}</p>
      {isUser ? (
        <div className="mt-1 whitespace-pre-wrap break-words text-sm leading-6 text-ink">
          {message.content || (streaming ? "…" : "No answer was returned.")}
        </div>
      ) : (
        <div className="markdown mt-1 break-words">
          {message.content ? (
            <ReactMarkdown>{message.content}</ReactMarkdown>
          ) : (
            <p>{streaming ? "…" : "No answer was returned."}</p>
          )}
        </div>
      )}

      {message.error && !stopped && (
        <p className="mt-2 text-sm font-medium text-danger" role="alert">
          The assistant hit an error: {message.error}
        </p>
      )}

      {stopped && (
        <p className="mt-2 text-sm text-muted">
          This answer was stopped before it finished.
        </p>
      )}

      {status.insufficient_evidence && (
        <p className="mt-2 text-sm text-muted">
          No matching doctrine was found, so the assistant declined to guess.
        </p>
      )}

      {status.action_error && (
        <p className="mt-2 text-sm font-medium text-warning">
          Action unavailable: {status.action_error}
        </p>
      )}

      <UnsupportedCitations numbers={unsupported} />

      {citations.length > 0 && (
        <ul className="mt-3 flex flex-wrap gap-1.5" aria-label="Doctrine sources">
          {citations.map((citation) => {
            const verified = !flagged.has(citation.doc_number);
            return (
              <li key={`${citation.doc_number}-${citation.heading_path || "body"}`}>
                <span
                  className={`rounded-chip border px-2 py-1 text-xs ${
                    verified
                      ? "border-line-soft bg-surface text-muted"
                      : "border-warning bg-surface text-warning"
                  }`}
                  title={
                    verified
                      ? citation.doc_title
                      : `${citation.doc_title || "Not retrieved"}${
                          citation.doc_title ? " — " : ""
                        }not in this turn's retrieved doctrine`
                  }
                >
                  Doc {citation.doc_number}
                  {verified ? "" : " (unverified)"}
                </span>
              </li>
            );
          })}
        </ul>
      )}

      {!isUser && <ContextLine status={status} />}

      {message.action && (
        <ChatActionCard
          threadId={threadId}
          message={message}
          onConfirmed={onActionConfirmed}
        />
      )}

      {!isUser && canRegenerate && !streaming && onRegenerate && (
        <div className="mt-3">
          <Button type="button" size="sm" variant="secondary" onClick={onRegenerate}>
            Regenerate
          </Button>
        </div>
      )}
    </article>
  );
}
