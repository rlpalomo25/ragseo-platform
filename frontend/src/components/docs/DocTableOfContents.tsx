"use client";

import { useState, useMemo } from "react";

interface Heading {
  id: string;
  text: string;
  level: number;
}

export function DocTableOfContents({ content }: { content: string }) {
  const headings = useMemo(() => {
    const result: Heading[] = [];
    const lines = content.split("\n");
    for (const line of lines) {
      const match = line.match(/^(#{1,6})\s+(.+)/);
      if (match) {
        const level = match[1].length;
        const text = match[2].trim();
        const id = text
          .toLowerCase()
          .replace(/[^a-z0-9]+/g, "-")
          .replace(/(^-|-$)/g, "");
        result.push({ id, text, level });
      }
    }
    return result;
  }, [content]);

  if (headings.length === 0) return null;

  return (
    <nav aria-label="Table of contents" className="scroll-region sticky top-20 max-h-[70vh]">
      <h2 className="eyebrow mb-2">
        On this page
      </h2>
      <ul className="space-y-1 text-sm">
        {headings.map((h) => (
          <li key={h.id} style={{ paddingLeft: `${(h.level - 1) * 12}px` }}>
            <a
              href={`#${h.id}`}
              className="flex min-h-11 items-center truncate rounded-chip px-2 text-sm text-muted hover:bg-raised hover:text-accent hover:underline"
            >
              {h.text}
            </a>
          </li>
        ))}
      </ul>
    </nav>
  );
}
