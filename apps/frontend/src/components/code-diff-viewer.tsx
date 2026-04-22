"use client";

import { useState } from "react";
import { cn } from "@/lib/utils";

interface DiffLine {
  type: "added" | "removed" | "context" | "header";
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
      result.push({
        type: "header",
        content: line,
        oldLine: null,
        newLine: null,
      });
    } else if (line.startsWith("+") && !line.startsWith("+++")) {
      newLine++;
      result.push({
        type: "added",
        content: line.slice(1),
        oldLine: null,
        newLine,
      });
    } else if (line.startsWith("-") && !line.startsWith("---")) {
      oldLine++;
      result.push({
        type: "removed",
        content: line.slice(1),
        oldLine,
        newLine: null,
      });
    } else if (
      !line.startsWith("diff ") &&
      !line.startsWith("index ") &&
      !line.startsWith("---") &&
      !line.startsWith("+++")
    ) {
      oldLine++;
      newLine++;
      result.push({
        type: "context",
        content: line.startsWith(" ") ? line.slice(1) : line,
        oldLine,
        newLine,
      });
    }
  }

  return result;
}

type ViewMode = "unified" | "split" | "vulnerable" | "patched";

export interface FindingHighlight {
  file: string;
  line: number;
  severity: string;
  title: string;
}

export function CodeDiffViewer({
  diff,
  vulnerableCode,
  patchedCode,
  fileName,
  highlights,
  maxHeight,
}: {
  diff: string | null;
  vulnerableCode?: string;
  patchedCode?: string;
  fileName?: string;
  highlights?: FindingHighlight[];
  maxHeight?: string;
}) {
  const [mode, setMode] = useState<ViewMode>(diff ? "unified" : "vulnerable");

  const modes: { value: ViewMode; label: string; available: boolean }[] = [
    { value: "unified", label: "Unified Diff", available: !!diff },
    {
      value: "split",
      label: "Split View",
      available: !!(vulnerableCode && patchedCode),
    },
    { value: "vulnerable", label: "Vulnerable", available: !!vulnerableCode },
    { value: "patched", label: "Patched", available: !!patchedCode },
  ];

  const highlightLines = new Set(
    (highlights ?? [])
      .filter((h) => !fileName || h.file === fileName)
      .map((h) => h.line)
  );

  return (
    <div className="overflow-hidden rounded-lg border border-border">
      <div className="flex items-center justify-between border-b border-border bg-card px-3 py-2">
        <div className="flex items-center gap-1">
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
        {fileName && (
          <span className="font-mono text-xs text-muted-foreground">
            {fileName}
          </span>
        )}
      </div>
      <div
        className="overflow-auto bg-[#0d1117] p-0 font-mono text-xs"
        style={{ maxHeight: maxHeight ?? "24rem" }}
      >
        {mode === "unified" && diff ? (
          <UnifiedDiffView diff={diff} highlightLines={highlightLines} />
        ) : mode === "split" && vulnerableCode && patchedCode ? (
          <SplitView
            left={vulnerableCode}
            right={patchedCode}
            highlightLines={highlightLines}
          />
        ) : (
          <PlainCodeView
            code={
              mode === "patched"
                ? (patchedCode ?? "")
                : (vulnerableCode ?? "")
            }
            highlightLines={highlightLines}
          />
        )}
      </div>
    </div>
  );
}

function UnifiedDiffView({
  diff,
  highlightLines,
}: {
  diff: string;
  highlightLines: Set<number>;
}) {
  const lines = parseDiff(diff);

  return (
    <table className="w-full border-collapse">
      <tbody>
        {lines.map((line, i) => {
          const isHighlighted =
            (line.oldLine && highlightLines.has(line.oldLine)) ||
            (line.newLine && highlightLines.has(line.newLine));
          return (
            <tr
              key={i}
              className={cn(
                line.type === "added" && "bg-green-500/10",
                line.type === "removed" && "bg-red-500/10",
                line.type === "header" && "bg-blue-500/8",
                isHighlighted && "ring-1 ring-inset ring-warning/50 bg-warning/10"
              )}
            >
              <td className="w-10 select-none px-2 text-right text-muted-foreground/50">
                {line.oldLine ?? ""}
              </td>
              <td className="w-10 select-none px-2 text-right text-muted-foreground/50">
                {line.newLine ?? ""}
              </td>
              <td className="w-4 select-none px-1 text-center">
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
                    line.type === "context" && "text-gray-300",
                    line.type === "header" && "text-blue-300 italic"
                  )}
                >
                  {line.content}
                </span>
                {isHighlighted && (
                  <span className="ml-2 rounded bg-warning/20 px-1.5 py-0.5 text-[10px] text-warning">
                    finding
                  </span>
                )}
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

function SplitView({
  left,
  right,
  highlightLines,
}: {
  left: string;
  right: string;
  highlightLines: Set<number>;
}) {
  const leftLines = left.split("\n");
  const rightLines = right.split("\n");
  const maxLines = Math.max(leftLines.length, rightLines.length);

  return (
    <div className="flex">
      <div className="flex-1 border-r border-border/30">
        <div className="border-b border-border/30 px-3 py-1 text-[10px] text-red-400/70">
          Vulnerable
        </div>
        <table className="w-full border-collapse">
          <tbody>
            {Array.from({ length: maxLines }, (_, i) => (
              <tr
                key={i}
                className={cn(
                  highlightLines.has(i + 1) &&
                    "ring-1 ring-inset ring-warning/50 bg-warning/10"
                )}
              >
                <td className="w-10 select-none px-2 text-right text-muted-foreground/50">
                  {i + 1}
                </td>
                <td className="whitespace-pre px-3 py-0.5 text-gray-300">
                  {leftLines[i] ?? ""}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="flex-1">
        <div className="border-b border-border/30 px-3 py-1 text-[10px] text-green-400/70">
          Patched
        </div>
        <table className="w-full border-collapse">
          <tbody>
            {Array.from({ length: maxLines }, (_, i) => (
              <tr key={i}>
                <td className="w-10 select-none px-2 text-right text-muted-foreground/50">
                  {i + 1}
                </td>
                <td className="whitespace-pre px-3 py-0.5 text-gray-300">
                  {rightLines[i] ?? ""}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function PlainCodeView({
  code,
  highlightLines,
}: {
  code: string;
  highlightLines: Set<number>;
}) {
  const lines = code.split("\n");
  return (
    <table className="w-full border-collapse">
      <tbody>
        {lines.map((line, i) => (
          <tr
            key={i}
            className={cn(
              highlightLines.has(i + 1) &&
                "ring-1 ring-inset ring-warning/50 bg-warning/10"
            )}
          >
            <td className="w-10 select-none px-3 text-right text-muted-foreground/50">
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
