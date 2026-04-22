"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import { Play, Plus, RefreshCw } from "lucide-react";

const STATUS_STYLES: Record<string, { color: string; label: string }> = {
  created: { color: "text-muted-foreground", label: "Created" },
  running: { color: "text-accent", label: "Running" },
  RED_TEAM_RUNNING: { color: "text-destructive", label: "Red Team" },
  CISO_ANALYZING: { color: "text-warning", label: "Analyzing" },
  CISO_PATCHING: { color: "text-accent", label: "Patching" },
  VERIFYING: { color: "text-accent", label: "Verifying" },
  CONVERGED: { color: "text-success", label: "Converged" },
  COMPLETE: { color: "text-success", label: "Complete" },
  FAILED: { color: "text-destructive", label: "Failed" },
  CANCELLED: { color: "text-muted-foreground", label: "Cancelled" },
};

export default function RunsPage() {
  const { data: runs, isLoading } = useQuery({
    queryKey: ["runs"],
    queryFn: () => api.runs.list(),
    refetchInterval: 5000,
  });

  return (
    <div className="p-8">
      <div className="mb-8 flex items-center justify-between">
        <h1 className="text-2xl font-bold text-foreground">Adversarial Runs</h1>
        <Link
          href="/runs/new/"
          className="flex items-center gap-2 rounded-lg bg-accent px-4 py-2 text-sm font-medium text-accent-foreground hover:bg-accent/90"
        >
          <Plus className="h-4 w-4" />
          New Run
        </Link>
      </div>

      {isLoading ? (
        <div className="flex items-center justify-center p-12">
          <RefreshCw className="h-6 w-6 animate-spin text-muted-foreground" />
        </div>
      ) : !runs?.length ? (
        <div className="flex flex-col items-center justify-center rounded-lg border border-border bg-card p-12 text-center">
          <Play className="mb-4 h-12 w-12 text-muted-foreground" />
          <h2 className="mb-2 text-lg font-semibold text-card-foreground">
            No Runs Yet
          </h2>
          <p className="mb-6 max-w-md text-sm text-muted-foreground">
            Start an adversarial hardening run to pit the red team against the
            CISO agent.
          </p>
          <Link
            href="/runs/new/"
            className="flex items-center gap-2 rounded-lg bg-accent px-4 py-2 text-sm font-medium text-accent-foreground hover:bg-accent/90"
          >
            <Plus className="h-4 w-4" />
            Configure Run
          </Link>
        </div>
      ) : (
        <div className="space-y-2">
          {runs.map((run) => {
            const style = STATUS_STYLES[run.status] ?? {
              color: "text-muted-foreground",
              label: run.status,
            };
            const isActive = ![
              "COMPLETE",
              "FAILED",
              "CANCELLED",
              "created",
            ].includes(run.status);

            return (
              <Link
                key={run.id}
                href={`/runs/${run.id}/`}
                className="flex items-center gap-4 rounded-lg border border-border bg-card px-5 py-3 transition-colors hover:bg-muted/30"
              >
                <div className="flex-1">
                  <div className="flex items-center gap-3">
                    <span className="font-mono text-sm font-medium text-card-foreground">
                      {run.id}
                    </span>
                    <span className={cn("text-xs font-medium", style.color)}>
                      {style.label}
                    </span>
                    {isActive && (
                      <RefreshCw className="h-3 w-3 animate-spin text-accent" />
                    )}
                  </div>
                  <div className="mt-0.5 flex gap-4 text-xs text-muted-foreground">
                    <span>
                      {run.config.red_team.provider}:
                      {run.config.red_team.model}
                    </span>
                    <span>
                      Iter {run.current_iteration}/{run.config.max_iterations}
                    </span>
                    <span>{run.total_findings} findings</span>
                  </div>
                </div>
                <span className="text-xs text-muted-foreground">
                  {new Date(run.created_at).toLocaleString()}
                </span>
              </Link>
            );
          })}
        </div>
      )}
    </div>
  );
}
