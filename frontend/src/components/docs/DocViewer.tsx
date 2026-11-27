"use client";

import ReactMarkdown from "react-markdown";

export function DocViewer({ content }: { content: string }) {
  return (
    <article aria-label="Document content" className="markdown">
      <ReactMarkdown
        components={{
          h1: ({ children, ...props }) => (
            <h2 {...props} id={slugify(children)} className="scroll-mt-20">{children}</h2>
          ),
          h2: ({ children, ...props }) => (
            <h3 {...props} id={slugify(children)} className="scroll-mt-20">{children}</h3>
          ),
          h3: ({ children, ...props }) => (
            <h4 {...props} id={slugify(children)} className="scroll-mt-20">{children}</h4>
          ),
        }}
      >
        {content}
      </ReactMarkdown>
    </article>
  );
}

function slugify(children: React.ReactNode): string {
  const text = extractText(children);
  return text
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/(^-|-$)/g, "");
}

function extractText(node: React.ReactNode): string {
  if (typeof node === "string") return node;
  if (typeof node === "number") return String(node);
  if (Array.isArray(node)) return node.map(extractText).join("");
  if (node && typeof node === "object" && "props" in node) {
    return extractText((node as React.ReactElement).props.children);
  }
  return "";
}
