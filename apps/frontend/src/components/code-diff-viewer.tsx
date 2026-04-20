"use client";

import { useState } from "react";
import { cn } from "@/lib/utils";

interface DiffLine {
  type: "added" | "removed" | "context";
  content: string;
  oldLine: number | null;
  newLine: number | null;
}

function parseDiff(diff: string): DiffLine[] {
  const lines = diff.split("\n");
  const result: DiffLine[] = [];
  let oldLine = 0;
  let newLine = 0;

  for (const line of lines) {
    if (line.startsWith("@@")) {
      const match = line.match(/@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@/);
      if (match) {
        oldLine = parseInt(match[1], 10) - 1;
        newLine = parseInt(match[2], 10) - 1;
      }
      result.push({ type: "context", content: line, oldLine: null, newLine: null });
    } else if (line.startsWith("+") && !line.startsWith("+++")) {
      newLine++;
      result.push({ type: "added", content: line.slice(1), oldLine: null, newLine });
    } else if (line.startsWith("-") && !line.startsWith("---")) {
      oldLine++;
      result.push({ type: "removed", content: line.slice(1), oldLine, newLine: null });
    } else if (!line.startsWith("diff ") && !line.startsWith("index ") && !line.startsWith("---") && !line.startsWith("+++")) {
      oldLine++;
      newLine++;
      result.push({ type: "context", content: line.startsWith(" ") ? line.slice(1) : line, oldLine, newLine });
    }
  }

  return result;
}

type ViewMode = "diff" | "vulnerable" | "patched";

export function CodeDiffViewer({
  diff,
  vulnerableCode,
  patchedCode,
}: {
  diff: string | null;
  vulnerableCode?: string;
  patchedCode?: string;
}) {
  const [mode, setMode] = useState<ViewMode>(diff ? "diff" : "vulnerable");

  const modes: { value: ViewMode; label: string; available: boolean }[] = [
    { value: "diff", label: "Diff", available: !!diff },
    { value: "vulnerable", label: "Vulnerable", available: !!vulnerableCode },
    { value: "patched", label: "Patched", available: !!patchedCode },
  ];

  return (
    <div className="overflow-hidden rounded-lg border border-border">
      <div className="flex items-center gap-1 border-b border-border bg-card px-3 py-2">
        {modes
          .filter((m) => m.available)
          .map((m) => (
            <button
              key={m.value}
              onClick={() => setMode(m.value)}
              className={cn(
                "rounded px-3 py-1 text-xs font-medium transition-colors",
                mode === m.value
                  ? "bg-accent text-accent-foreground"
                  : "text-muted-foreground hover:bg-muted hover:text-card-foreground"
              )}
            >
              {m.label}
            </button>
          ))}
      </div>
      <div className="max-h-96 overflow-auto bg-[#0d1117] p-0 font-mono text-xs">
        {mode === "diff" && diff ? (
          <DiffView diff={diff} />
        ) : (
          <PlainCodeView
            code={mode === "patched" ? patchedCode ?? "" : vulnerableCode ?? ""}
          />
        )}
      </div>
    </div>
  );
}

function DiffView({ diff }: { diff: string }) {
  const lines = parseDiff(diff);

  return (
    <table className="w-full border-collapse">
      <tbody>
        {lines.map((line, i) => (
          <tr
            key={i}
            className={cn(
              line.type === "added" && "bg-green-500/10",
              line.type === "removed" && "bg-red-500/10"
            )}
          >
            <td className="select-none px-2 text-right text-muted-foreground/50 w-10">
              {line.oldLine ?? ""}
            </td>
            <td className="select-none px-2 text-right text-muted-foreground/50 w-10">
              {line.newLine ?? ""}
            </td>
            <td className="select-none px-1 text-center w-4">
              {line.type === "added" && (
                <span className="text-green-400">+</span>
              )}
              {line.type === "removed" && (
                <span className="text-red-400">-</span>
              )}
            </td>
            <td className="whitespace-pre px-2 py-0.5">
              <span
                className={cn(
                  line.type === "added" && "text-green-300",
                  line.type === "removed" && "text-red-300",
                  line.type === "context" && "text-gray-300"
                )}
              >
                {line.content}
              </span>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function PlainCodeView({ code }: { code: string }) {
  const lines = code.split("\n");
  return (
    <table className="w-full border-collapse">
      <tbody>
        {lines.map((line, i) => (
          <tr key={i}>
            <td className="select-none px-3 text-right text-muted-foreground/50 w-10">
              {i + 1}
            </td>
            <td className="whitespace-pre px-3 py-0.5 text-gray-300">
              {line}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
