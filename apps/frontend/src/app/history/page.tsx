"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { api, type RunState } from "@/lib/api";
import { cn } from "@/lib/utils";
import { Clock, RefreshCw, ArrowRight, GitCompare } from "lucide-react";

export default function HistoryPage() {
  const [compareIds, setCompareIds] = useState<string[]>([]);

  const { data: runs, isLoading } = useQuery({
    queryKey: ["runs"],
    queryFn: () => api.runs.list(),
    refetchInterval: 10000,
  });

  const toggleCompare = (id: string) => {
    setCompareIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id].slice(-2)
    );
  };

  const completedRuns = runs?.filter(
    (r) => r.status === "COMPLETE" || r.status === "CONVERGED" || r.status === "FAILED"
  );

  const compareRuns =
    compareIds.length === 2
      ? completedRuns?.filter((r) => compareIds.includes(r.id))
      : null;

  return (
    <div className="flex h-full flex-col overflow-auto">
      <div className="flex items-center justify-between border-b border-border px-6 py-4">
        <div>
          <h1 className="text-xl font-bold text-foreground">Run History</h1>
          <p className="text-sm text-muted-foreground">
            {completedRuns?.length ?? 0} completed runs
          </p>
        </div>
        {compareIds.length > 0 && (
          <div className="flex items-center gap-2">
            <span className="text-xs text-muted-foreground">
              {compareIds.length}/2 selected for comparison
            </span>
            <button
              onClick={() => setCompareIds([])}
              className="rounded px-3 py-1 text-xs text-muted-foreground hover:bg-muted"
            >
              Clear
            </button>
          </div>
        )}
      </div>

      {/* Comparison view */}
      {compareRuns && compareRuns.length === 2 && (
        <ComparisonView runs={compareRuns as [RunState, RunState]} />
      )}

      <div className="flex-1 p-6">
        {isLoading ? (
          <div className="flex items-center justify-center p-12">
            <RefreshCw className="h-6 w-6 animate-spin text-muted-foreground" />
          </div>
        ) : !completedRuns?.length ? (
          <div className="flex flex-col items-center justify-center rounded-lg border border-border bg-card p-12 text-center">
            <Clock className="mb-4 h-12 w-12 text-muted-foreground" />
            <h2 className="mb-2 text-lg font-semibold text-card-foreground">
              No Completed Runs
            </h2>
            <p className="max-w-md text-sm text-muted-foreground">
              Complete an adversarial run to see it here. You can then compare
              metrics across runs and models.
            </p>
          </div>
        ) : (
          <div className="space-y-2">
            {completedRuns.map((run) => (
              <RunHistoryRow
                key={run.id}
                run={run}
                selected={compareIds.includes(run.id)}
                onToggleCompare={() => toggleCompare(run.id)}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function RunHistoryRow({
  run,
  selected,
  onToggleCompare,
}: {
  run: RunState;
  selected: boolean;
  onToggleCompare: () => void;
}) {
  const duration =
    run.started_at && run.completed_at
      ? (
          (new Date(run.completed_at).getTime() -
            new Date(run.started_at).getTime()) /
          1000
        ).toFixed(0)
      : null;

  return (
    <div
      className={cn(
        "flex items-center gap-4 rounded-lg border bg-card px-5 py-3 transition-colors",
        selected ? "border-accent/50 bg-accent/5" : "border-border"
      )}
    >
      <button
        onClick={onToggleCompare}
        className={cn(
          "flex h-5 w-5 items-center justify-center rounded border text-xs",
          selected
            ? "border-accent bg-accent text-accent-foreground"
            : "border-border text-transparent hover:border-accent/50"
        )}
      >
        {selected && "✓"}
      </button>

      <div className="flex-1">
        <div className="flex items-center gap-2">
          <span className="font-mono text-sm font-medium text-card-foreground">
            {run.id}
          </span>
          <span
            className={cn(
              "text-xs",
              run.status === "COMPLETE"
                ? "text-success"
                : run.status === "FAILED"
                  ? "text-destructive"
                  : "text-muted-foreground"
            )}
          >
            {run.status}
          </span>
        </div>
        <div className="mt-0.5 flex gap-4 text-xs text-muted-foreground">
          <span>
            {run.config.red_team.provider}:{run.config.red_team.model}
          </span>
          <span>{run.current_iteration} iterations</span>
          <span>{run.total_findings} findings</span>
          {duration && <span>{duration}s</span>}
        </div>
      </div>

      <span className="text-xs text-muted-foreground">
        {new Date(run.created_at).toLocaleDateString()}
      </span>

      <Link
        href={`/runs/${run.id}/`}
        className="flex items-center gap-1 text-xs text-accent hover:underline"
      >
        View <ArrowRight className="h-3 w-3" />
      </Link>
    </div>
  );
}

function ComparisonView({ runs }: { runs: [RunState, RunState] }) {
  const [a, b] = runs;

  const metrics = [
    {
      label: "Total Findings",
      a: a.total_findings,
      b: b.total_findings,
      better: "lower",
    },
    {
      label: "Iterations",
      a: a.current_iteration,
      b: b.current_iteration,
      better: "lower",
    },
    {
      label: "Open Findings",
      a: a.findings.filter((f) => f.status === "open").length,
      b: b.findings.filter((f) => f.status === "open").length,
      better: "lower",
    },
    {
      label: "Patched",
      a: a.findings.filter((f) => f.status === "patched" || f.status === "verified").length,
      b: b.findings.filter((f) => f.status === "patched" || f.status === "verified").length,
      better: "higher",
    },
  ] as const;

  return (
    <div className="border-b border-border bg-card/50 px-6 py-4">
      <div className="mb-3 flex items-center gap-2 text-xs text-muted-foreground">
        <GitCompare className="h-4 w-4" />
        Comparing{" "}
        <span className="font-mono text-card-foreground">{a.id}</span>
        vs
        <span className="font-mono text-card-foreground">{b.id}</span>
      </div>
      <div className="grid grid-cols-4 gap-4">
        {metrics.map((m) => {
          const aWins =
            m.better === "lower" ? m.a < m.b : m.a > m.b;
          const bWins =
            m.better === "lower" ? m.b < m.a : m.b > m.a;
          return (
            <div
              key={m.label}
              className="rounded-lg border border-border/50 bg-background p-3"
            >
              <div className="mb-2 text-xs text-muted-foreground">
                {m.label}
              </div>
              <div className="flex items-end justify-between">
                <span
                  className={cn(
                    "text-lg font-bold",
                    aWins ? "text-success" : bWins ? "text-destructive" : "text-card-foreground"
                  )}
                >
                  {m.a}
                </span>
                <span className="text-xs text-muted-foreground">vs</span>
                <span
                  className={cn(
                    "text-lg font-bold",
                    bWins ? "text-success" : aWins ? "text-destructive" : "text-card-foreground"
                  )}
                >
                  {m.b}
                </span>
              </div>
              <div className="mt-1 flex justify-between text-[10px] text-muted-foreground">
                <span>{a.id}</span>
                <span>{b.id}</span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
