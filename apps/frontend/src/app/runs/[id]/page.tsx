"use client";

import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { ArrowLeft, RefreshCw } from "lucide-react";
import { SeverityBadge } from "@/components/severity-badge";

interface RunState {
  run_id: string;
  status: string;
  current_iteration: number;
  config: Record<string, unknown>;
  findings: Array<{
    id: string;
    title: string;
    severity: string;
    category: string;
    status: string;
    description: string;
  }>;
  iterations: Array<{
    iteration: number;
    phase: string;
    new_findings: number;
    resolved_findings: number;
    started_at: string;
  }>;
  created_at: string;
}

const PHASE_COLORS: Record<string, string> = {
  IDLE: "text-muted-foreground",
  RED_TEAM_RUNNING: "text-destructive",
  CISO_ANALYZING: "text-warning",
  CISO_PATCHING: "text-accent",
  VERIFYING: "text-accent",
  CONVERGED: "text-success",
  COMPLETE: "text-success",
  FAILED: "text-destructive",
};

export default function RunDetailPage() {
  const params = useParams();
  const runId = params.id as string;

  const { data: run, isLoading } = useQuery<RunState>({
    queryKey: ["run", runId],
    queryFn: async () => {
      const res = await fetch(`/api/v1/runs/${runId}`);
      if (!res.ok) throw new Error("Failed to fetch run");
      return res.json();
    },
    refetchInterval: 5000,
  });

  if (isLoading) {
    return (
      <div className="flex items-center justify-center p-12">
        <RefreshCw className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (!run) {
    return (
      <div className="p-8 text-center text-muted-foreground">Run not found</div>
    );
  }

  return (
    <div className="flex h-full flex-col">
      {/* Header */}
      <div className="flex items-center gap-4 border-b border-border px-6 py-4">
        <Link
          href="/runs/"
          className="text-muted-foreground hover:text-card-foreground"
        >
          <ArrowLeft className="h-5 w-5" />
        </Link>
        <div className="flex-1">
          <div className="flex items-center gap-3">
            <h1 className="font-mono text-lg font-bold text-foreground">
              {run.run_id.slice(0, 8)}
            </h1>
            <span
              className={`text-sm font-medium ${PHASE_COLORS[run.status] ?? "text-muted-foreground"}`}
            >
              {run.status}
            </span>
          </div>
          <p className="text-xs text-muted-foreground">
            Iteration {run.current_iteration} | Started{" "}
            {new Date(run.created_at).toLocaleString()}
          </p>
        </div>
      </div>

      <div className="flex flex-1 overflow-hidden">
        {/* Iteration Timeline */}
        <div className="w-80 overflow-auto border-r border-border p-4">
          <h2 className="mb-4 text-sm font-semibold text-card-foreground">
            Iterations
          </h2>
          {run.iterations.length === 0 ? (
            <p className="text-sm text-muted-foreground">No iterations yet</p>
          ) : (
            <div className="space-y-2">
              {run.iterations.map((iter) => (
                <div
                  key={iter.iteration}
                  className="rounded-lg border border-border bg-card p-3"
                >
                  <div className="mb-1 flex items-center justify-between">
                    <span className="text-sm font-medium text-card-foreground">
                      Iteration {iter.iteration}
                    </span>
                    <span
                      className={`text-xs ${PHASE_COLORS[iter.phase] ?? "text-muted-foreground"}`}
                    >
                      {iter.phase}
                    </span>
                  </div>
                  <div className="flex gap-4 text-xs text-muted-foreground">
                    <span className="text-destructive">
                      +{iter.new_findings} new
                    </span>
                    <span className="text-success">
                      {iter.resolved_findings} resolved
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Findings */}
        <div className="flex-1 overflow-auto p-4">
          <h2 className="mb-4 text-sm font-semibold text-card-foreground">
            Findings ({run.findings.length})
          </h2>
          {run.findings.length === 0 ? (
            <p className="text-sm text-muted-foreground">No findings yet</p>
          ) : (
            <div className="space-y-2">
              {run.findings.map((f) => (
                <div
                  key={f.id}
                  className="rounded-lg border border-border bg-card p-4"
                >
                  <div className="mb-1 flex items-center gap-2">
                    <span className="font-mono text-xs text-muted-foreground">
                      {f.id}
                    </span>
                    <SeverityBadge severity={f.severity} />
                    <span className="rounded bg-muted px-1.5 py-0.5 text-xs text-muted-foreground">
                      {f.status}
                    </span>
                  </div>
                  <h3 className="text-sm font-medium text-card-foreground">
                    {f.title}
                  </h3>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {f.description}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
