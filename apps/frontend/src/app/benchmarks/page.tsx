"use client";

import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api, type BenchmarkResult, type BenchmarkScore } from "@/lib/api";
import { cn } from "@/lib/utils";
import { toast } from "sonner";
import {
  BarChart3,
  Plus,
  RefreshCw,
  CheckCircle,
  XCircle,
  Clock,
  Target,
} from "lucide-react";

export default function BenchmarksPage() {
  const [showNewForm, setShowNewForm] = useState(false);
  const queryClient = useQueryClient();

  const { data: benchmarks, isLoading } = useQuery({
    queryKey: ["benchmarks"],
    queryFn: () => api.benchmarks.list(),
    refetchInterval: 5000,
  });

  const createMutation = useMutation({
    mutationFn: (config: Record<string, unknown>) =>
      api.benchmarks.create(config),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["benchmarks"] });
      setShowNewForm(false);
      toast.success("Benchmark started");
    },
    onError: (err) => toast.error(`Failed: ${err.message}`),
  });

  return (
    <div className="flex h-full flex-col overflow-auto">
      <div className="flex items-center justify-between border-b border-border px-6 py-4">
        <div>
          <h1 className="text-xl font-bold text-foreground">Benchmarks</h1>
          <p className="text-sm text-muted-foreground">
            Test detection and patching accuracy against the CVE dataset
          </p>
        </div>
        <button
          onClick={() => setShowNewForm(!showNewForm)}
          className="flex items-center gap-2 rounded-lg bg-accent px-4 py-2 text-sm font-medium text-accent-foreground hover:bg-accent/90"
        >
          <Plus className="h-4 w-4" />
          New Benchmark
        </button>
      </div>

      {showNewForm && (
        <NewBenchmarkForm
          onSubmit={(config) => createMutation.mutate(config)}
          onCancel={() => setShowNewForm(false)}
          isPending={createMutation.isPending}
        />
      )}

      <div className="flex-1 p-6">
        {isLoading ? (
          <div className="flex items-center justify-center p-12">
            <RefreshCw className="h-6 w-6 animate-spin text-muted-foreground" />
          </div>
        ) : !benchmarks?.length ? (
          <div className="flex flex-col items-center justify-center rounded-lg border border-border bg-card p-12 text-center">
            <BarChart3 className="mb-4 h-12 w-12 text-muted-foreground" />
            <h2 className="mb-2 text-lg font-semibold text-card-foreground">
              No Benchmarks Yet
            </h2>
            <p className="max-w-md text-sm text-muted-foreground">
              Start a benchmark to test detection accuracy against the CVE
              dataset.
            </p>
          </div>
        ) : (
          <div className="space-y-6">
            {benchmarks.map((b) => (
              <BenchmarkCard key={b.id} benchmark={b} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function NewBenchmarkForm({
  onSubmit,
  onCancel,
  isPending,
}: {
  onSubmit: (config: Record<string, unknown>) => void;
  onCancel: () => void;
  isPending: boolean;
}) {
  const [maxCves, setMaxCves] = useState(20);
  const [severities, setSeverities] = useState(["CRITICAL", "HIGH", "MEDIUM"]);
  const [timeout, setTimeout] = useState(120);

  return (
    <div className="border-b border-border bg-card/50 px-6 py-4">
      <div className="mx-auto max-w-xl space-y-4">
        <div className="flex items-center justify-between">
          <label className="text-sm text-muted-foreground">Max CVEs</label>
          <input
            type="number"
            value={maxCves}
            onChange={(e) => setMaxCves(parseInt(e.target.value) || 10)}
            min={1}
            max={500}
            className="w-24 rounded border border-border bg-background px-3 py-1.5 text-right text-sm text-card-foreground"
          />
        </div>
        <div className="flex items-center justify-between">
          <label className="text-sm text-muted-foreground">
            Timeout per CVE (s)
          </label>
          <input
            type="number"
            value={timeout}
            onChange={(e) => setTimeout(parseInt(e.target.value) || 60)}
            min={10}
            max={600}
            className="w-24 rounded border border-border bg-background px-3 py-1.5 text-right text-sm text-card-foreground"
          />
        </div>
        <div>
          <label className="mb-2 block text-sm text-muted-foreground">
            Severities
          </label>
          <div className="flex gap-2">
            {["CRITICAL", "HIGH", "MEDIUM", "LOW"].map((s) => {
              const active = severities.includes(s);
              return (
                <button
                  key={s}
                  type="button"
                  onClick={() =>
                    setSeverities(
                      active
                        ? severities.filter((x) => x !== s)
                        : [...severities, s]
                    )
                  }
                  className={cn(
                    "rounded border px-3 py-1 text-xs font-medium",
                    active
                      ? "border-accent bg-accent/10 text-accent"
                      : "border-border text-muted-foreground"
                  )}
                >
                  {s}
                </button>
              );
            })}
          </div>
        </div>
        <div className="flex justify-end gap-2">
          <button
            onClick={onCancel}
            className="rounded px-4 py-2 text-sm text-muted-foreground hover:text-card-foreground"
          >
            Cancel
          </button>
          <button
            onClick={() =>
              onSubmit({
                max_cves: maxCves,
                severity_filter: severities,
                timeout_per_cve_seconds: timeout,
              })
            }
            disabled={isPending}
            className="flex items-center gap-2 rounded bg-accent px-4 py-2 text-sm font-medium text-accent-foreground disabled:opacity-50"
          >
            {isPending && <RefreshCw className="h-3 w-3 animate-spin" />}
            Start Benchmark
          </button>
        </div>
      </div>
    </div>
  );
}

function BenchmarkCard({ benchmark: b }: { benchmark: BenchmarkResult }) {
  const isRunning = b.status === "running";
  const progress =
    b.total_cves > 0
      ? Math.round((b.cve_scores.length / b.total_cves) * 100)
      : 0;

  return (
    <div className="rounded-lg border border-border bg-card">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-border px-5 py-3">
        <div className="flex items-center gap-3">
          <span className="font-mono text-sm font-bold text-card-foreground">
            {b.id}
          </span>
          <StatusBadge status={b.status} />
          <span className="text-xs text-muted-foreground">
            {b.red_team_model}
          </span>
        </div>
        <div className="flex items-center gap-4 text-xs text-muted-foreground">
          <span>{b.cve_scores.length}/{b.total_cves} CVEs</span>
          <span>{new Date(b.started_at).toLocaleString()}</span>
        </div>
      </div>

      {/* Progress bar for running benchmarks */}
      {isRunning && (
        <div className="h-1 bg-muted">
          <div
            className="h-full bg-accent transition-all duration-500"
            style={{ width: `${progress}%` }}
          />
        </div>
      )}

      {/* Scorecard */}
      {b.aggregate && <Scorecard score={b.aggregate} />}

      {/* CVE Results table */}
      {b.cve_scores.length > 0 && (
        <CVEResultsTable scores={b.cve_scores} />
      )}
    </div>
  );
}

function Scorecard({ score }: { score: BenchmarkScore }) {
  return (
    <div className="border-b border-border p-5">
      <div className="mb-4 grid grid-cols-2 gap-4 sm:grid-cols-4">
        <MetricCard
          icon={<Target className="h-4 w-4 text-accent" />}
          label="Detection Rate"
          value={`${(score.detection_rate * 100).toFixed(1)}%`}
          color={score.detection_rate > 0.7 ? "text-success" : score.detection_rate > 0.4 ? "text-warning" : "text-destructive"}
        />
        <MetricCard
          icon={<XCircle className="h-4 w-4 text-destructive" />}
          label="False Positive Rate"
          value={score.false_positive_rate.toFixed(1)}
          color={score.false_positive_rate < 1 ? "text-success" : "text-warning"}
        />
        <MetricCard
          icon={<CheckCircle className="h-4 w-4 text-success" />}
          label="Patch Accuracy"
          value={`${(score.patch_accuracy * 100).toFixed(1)}%`}
          color="text-card-foreground"
        />
        <MetricCard
          icon={<Clock className="h-4 w-4 text-muted-foreground" />}
          label="Avg Detection Time"
          value={
            score.avg_detection_time_seconds
              ? `${score.avg_detection_time_seconds.toFixed(1)}s`
              : "N/A"
          }
          color="text-card-foreground"
        />
      </div>

      {/* Breakdown bars */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {Object.keys(score.detection_by_severity).length > 0 && (
          <BreakdownBars
            title="Detection by Severity"
            data={score.detection_by_severity}
            colorMap={{
              CRITICAL: "bg-severity-critical",
              HIGH: "bg-severity-high",
              MEDIUM: "bg-severity-medium",
              LOW: "bg-severity-low",
            }}
          />
        )}
        {Object.keys(score.detection_by_cwe).length > 0 && (
          <BreakdownBars
            title="Detection by CWE"
            data={score.detection_by_cwe}
          />
        )}
      </div>
    </div>
  );
}

function MetricCard({
  icon,
  label,
  value,
  color,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
  color: string;
}) {
  return (
    <div className="rounded-lg border border-border/50 bg-background p-3">
      <div className="mb-1 flex items-center gap-2">
        {icon}
        <span className="text-xs text-muted-foreground">{label}</span>
      </div>
      <div className={cn("text-lg font-bold", color)}>{value}</div>
    </div>
  );
}

function BreakdownBars({
  title,
  data,
  colorMap,
}: {
  title: string;
  data: Record<string, number>;
  colorMap?: Record<string, string>;
}) {
  const sorted = Object.entries(data).sort(([, a], [, b]) => b - a);

  return (
    <div>
      <h4 className="mb-2 text-xs font-semibold text-card-foreground">
        {title}
      </h4>
      <div className="space-y-2">
        {sorted.map(([key, rate]) => (
          <div key={key}>
            <div className="mb-0.5 flex justify-between text-[11px]">
              <span className="text-muted-foreground">{key}</span>
              <span className="text-card-foreground">
                {(rate * 100).toFixed(0)}%
              </span>
            </div>
            <div className="h-1.5 overflow-hidden rounded-full bg-muted">
              <div
                className={cn(
                  "h-full rounded-full",
                  colorMap?.[key] ?? "bg-accent"
                )}
                style={{ width: `${rate * 100}%` }}
              />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function CVEResultsTable({ scores }: { scores: Array<{ cve_id: string; detected: boolean; detection_time_seconds: number | null; false_positives: number }> }) {
  const [expanded, setExpanded] = useState(false);
  const visible = expanded ? scores : scores.slice(0, 10);

  return (
    <div className="px-5 pb-4 pt-3">
      <h4 className="mb-2 text-xs font-semibold text-card-foreground">
        CVE Results ({scores.length})
      </h4>
      <table className="w-full text-xs">
        <thead>
          <tr className="border-b border-border/50 text-left text-muted-foreground">
            <th className="pb-1.5 font-medium">CVE</th>
            <th className="pb-1.5 font-medium">Detected</th>
            <th className="pb-1.5 font-medium">Time</th>
            <th className="pb-1.5 font-medium">FPs</th>
          </tr>
        </thead>
        <tbody>
          {visible.map((s) => (
            <tr key={s.cve_id} className="border-b border-border/30">
              <td className="py-1.5 font-mono text-card-foreground">
                {s.cve_id}
              </td>
              <td className="py-1.5">
                {s.detected ? (
                  <CheckCircle className="h-3.5 w-3.5 text-success" />
                ) : (
                  <XCircle className="h-3.5 w-3.5 text-destructive" />
                )}
              </td>
              <td className="py-1.5 text-muted-foreground">
                {s.detection_time_seconds
                  ? `${s.detection_time_seconds.toFixed(1)}s`
                  : "-"}
              </td>
              <td className="py-1.5 text-muted-foreground">
                {s.false_positives}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {scores.length > 10 && (
        <button
          onClick={() => setExpanded(!expanded)}
          className="mt-2 text-xs text-accent hover:underline"
        >
          {expanded ? "Show less" : `Show all ${scores.length} results`}
        </button>
      )}
    </div>
  );
}

function StatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    running: "bg-accent/10 text-accent border-accent/30",
    completed: "bg-success/10 text-success border-success/30",
    failed: "bg-destructive/10 text-destructive border-destructive/30",
    cancelled: "bg-muted text-muted-foreground border-border",
  };

  return (
    <span
      className={cn(
        "rounded-md border px-2 py-0.5 text-xs font-medium",
        styles[status] ?? "bg-muted text-muted-foreground border-border"
      )}
    >
      {status}
    </span>
  );
}
