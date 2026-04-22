"use client";

import { useState } from "react";
import { useParams } from "next/navigation";
import { useQuery, useMutation } from "@tanstack/react-query";
import Link from "next/link";
import {
  ArrowLeft,
  RefreshCw,
  Send,
  StopCircle,
  MessageSquare,
  Shield,
  ShieldAlert,
  ChevronDown,
  ChevronRight,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { api, type RunState, type Finding, type IterationSummary } from "@/lib/api";
import { useRunEvents } from "@/hooks/use-run-events";
import { SeverityBadge } from "@/components/severity-badge";
import { toast } from "sonner";

const PHASE_CONFIG: Record<string, { color: string; label: string }> = {
  IDLE: { color: "text-muted-foreground", label: "Idle" },
  RED_TEAM_RUNNING: { color: "text-destructive", label: "Red Team Scanning" },
  CISO_ANALYZING: { color: "text-warning", label: "CISO Analyzing" },
  CISO_PATCHING: { color: "text-accent", label: "CISO Patching" },
  VERIFYING: { color: "text-accent", label: "Verifying" },
  WAITING_FOR_HUMAN: { color: "text-warning", label: "Waiting for Input" },
  CONVERGED: { color: "text-success", label: "Converged" },
  REPORTING: { color: "text-accent", label: "Generating Report" },
  COMPLETE: { color: "text-success", label: "Complete" },
  FAILED: { color: "text-destructive", label: "Failed" },
  CANCELLED: { color: "text-muted-foreground", label: "Cancelled" },
  created: { color: "text-muted-foreground", label: "Created" },
  running: { color: "text-accent", label: "Running" },
};

export default function RunDetailPage() {
  const params = useParams();
  const runId = params.id as string;
  const [activeTab, setActiveTab] = useState<"findings" | "events" | "chat">(
    "findings"
  );

  const {
    data: run,
    isLoading,
    refetch,
  } = useQuery<RunState>({
    queryKey: ["run", runId],
    queryFn: () => api.runs.get(runId),
    refetchInterval: 3000,
  });

  const { events } = useRunEvents(
    run?.status === "running" || run?.status === "RED_TEAM_RUNNING" || run?.status === "CISO_ANALYZING" || run?.status === "CISO_PATCHING" || run?.status === "VERIFYING"
      ? runId
      : null
  );

  const cancelMutation = useMutation({
    mutationFn: () => api.runs.cancel(runId),
    onSuccess: () => {
      toast.success("Run cancelled");
      refetch();
    },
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

  const phase = PHASE_CONFIG[run.status] ?? {
    color: "text-muted-foreground",
    label: run.status,
  };
  const isActive = !["COMPLETE", "FAILED", "CANCELLED", "created"].includes(
    run.status
  );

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
              Run {run.id}
            </h1>
            <span className={cn("text-sm font-medium", phase.color)}>
              {phase.label}
            </span>
            {isActive && (
              <RefreshCw className="h-3.5 w-3.5 animate-spin text-accent" />
            )}
          </div>
          <p className="text-xs text-muted-foreground">
            Iteration {run.current_iteration}/{run.config.max_iterations} |{" "}
            {run.config.red_team.provider}:{run.config.red_team.model} vs{" "}
            {run.config.ciso.provider}:{run.config.ciso.model}
          </p>
        </div>
        {isActive && (
          <button
            onClick={() => cancelMutation.mutate()}
            className="flex items-center gap-2 rounded-lg border border-destructive/30 px-3 py-1.5 text-sm text-destructive hover:bg-destructive/10"
          >
            <StopCircle className="h-4 w-4" />
            Cancel
          </button>
        )}
      </div>

      {/* Loop Visualizer */}
      <LoopVisualizer status={run.status} iteration={run.current_iteration} />

      <div className="flex flex-1 overflow-hidden">
        {/* Left: Iteration Timeline */}
        <div className="w-72 overflow-auto border-r border-border">
          <div className="border-b border-border px-4 py-2">
            <h2 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              Iterations
            </h2>
          </div>
          {run.iterations.length === 0 ? (
            <p className="p-4 text-sm text-muted-foreground">
              No iterations yet
            </p>
          ) : (
            <div className="divide-y divide-border">
              {run.iterations.map((iter) => (
                <IterationCard key={iter.iteration} iteration={iter} />
              ))}
            </div>
          )}
        </div>

        {/* Center: Tabs */}
        <div className="flex flex-1 flex-col overflow-hidden">
          <div className="flex border-b border-border">
            {(
              [
                {
                  key: "findings" as const,
                  label: `Findings (${run.findings.length})`,
                },
                { key: "events" as const, label: `Events (${events.length})` },
                { key: "chat" as const, label: "Agent Chat" },
              ] as const
            ).map((tab) => (
              <button
                key={tab.key}
                onClick={() => setActiveTab(tab.key)}
                className={cn(
                  "border-b-2 px-4 py-2.5 text-sm font-medium transition-colors",
                  activeTab === tab.key
                    ? "border-accent text-accent"
                    : "border-transparent text-muted-foreground hover:text-card-foreground"
                )}
              >
                {tab.label}
              </button>
            ))}
          </div>

          <div className="flex-1 overflow-auto p-4">
            {activeTab === "findings" && (
              <FindingsPanel findings={run.findings} />
            )}
            {activeTab === "events" && <EventsPanel events={events} />}
            {activeTab === "chat" && (
              <ChatPanel runId={runId} isActive={isActive} />
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

function LoopVisualizer({
  status,
  iteration,
}: {
  status: string;
  iteration: number;
}) {
  const phases = [
    { key: "RED_TEAM_RUNNING", label: "Red Team", icon: ShieldAlert },
    { key: "CISO_ANALYZING", label: "Analyze", icon: Shield },
    { key: "CISO_PATCHING", label: "Patch", icon: Shield },
    { key: "VERIFYING", label: "Verify", icon: Shield },
  ];

  return (
    <div className="flex items-center gap-2 border-b border-border bg-card/50 px-6 py-3">
      <span className="mr-2 text-xs text-muted-foreground">
        Iter {iteration}
      </span>
      {phases.map((p, i) => {
        const active = status === p.key;
        const completed =
          phases.findIndex((x) => x.key === status) > i ||
          ["CONVERGED", "COMPLETE", "REPORTING"].includes(status);
        return (
          <div key={p.key} className="flex items-center gap-2">
            {i > 0 && (
              <div
                className={cn(
                  "h-px w-6",
                  completed ? "bg-success" : "bg-border"
                )}
              />
            )}
            <div
              className={cn(
                "flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium transition-all",
                active &&
                  "border-accent bg-accent/10 text-accent shadow-sm shadow-accent/20",
                completed && !active && "border-success/30 bg-success/5 text-success",
                !active && !completed && "border-border text-muted-foreground"
              )}
            >
              <p.icon className="h-3 w-3" />
              {p.label}
            </div>
          </div>
        );
      })}
      {["CONVERGED", "COMPLETE"].includes(status) && (
        <>
          <div className="h-px w-6 bg-success" />
          <div className="rounded-full border border-success/30 bg-success/5 px-3 py-1 text-xs font-medium text-success">
            Done
          </div>
        </>
      )}
    </div>
  );
}

function IterationCard({ iteration: iter }: { iteration: IterationSummary }) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div className="px-4 py-3">
      <button
        onClick={() => setExpanded(!expanded)}
        className="flex w-full items-center justify-between text-left"
      >
        <div>
          <span className="text-sm font-medium text-card-foreground">
            Iteration {iter.iteration}
          </span>
          <div className="mt-0.5 flex gap-3 text-xs">
            <span className="text-destructive">
              +{iter.delta.new_findings.length} new
            </span>
            <span className="text-success">
              {iter.delta.resolved_findings.length} fixed
            </span>
            {iter.delta.regressed_findings.length > 0 && (
              <span className="text-warning">
                {iter.delta.regressed_findings.length} regressed
              </span>
            )}
          </div>
        </div>
        {expanded ? (
          <ChevronDown className="h-4 w-4 text-muted-foreground" />
        ) : (
          <ChevronRight className="h-4 w-4 text-muted-foreground" />
        )}
      </button>

      {expanded && (
        <div className="mt-2 space-y-1 text-xs text-muted-foreground">
          <div className="flex justify-between">
            <span>Red team findings:</span>
            <span>{iter.red_team_findings_count}</span>
          </div>
          <div className="flex justify-between">
            <span>Exploited:</span>
            <span>{iter.red_team_exploited_count}</span>
          </div>
          <div className="flex justify-between">
            <span>Patches proposed:</span>
            <span>{iter.ciso_patches_proposed}</span>
          </div>
          <div className="flex justify-between">
            <span>Patches applied:</span>
            <span>{iter.ciso_patches_applied}</span>
          </div>
          {iter.duration_seconds && (
            <div className="flex justify-between">
              <span>Duration:</span>
              <span>{iter.duration_seconds.toFixed(1)}s</span>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function FindingsPanel({ findings }: { findings: Finding[] }) {
  const [statusFilter, setStatusFilter] = useState<string | null>(null);

  const filtered = statusFilter
    ? findings.filter((f) => f.status === statusFilter)
    : findings;

  const statuses = [...new Set(findings.map((f) => f.status))];

  return (
    <div>
      {statuses.length > 1 && (
        <div className="mb-3 flex gap-1">
          <button
            onClick={() => setStatusFilter(null)}
            className={cn(
              "rounded px-2 py-1 text-xs",
              !statusFilter
                ? "bg-accent/10 text-accent"
                : "text-muted-foreground hover:bg-muted"
            )}
          >
            All ({findings.length})
          </button>
          {statuses.map((s) => (
            <button
              key={s}
              onClick={() => setStatusFilter(s)}
              className={cn(
                "rounded px-2 py-1 text-xs",
                statusFilter === s
                  ? "bg-accent/10 text-accent"
                  : "text-muted-foreground hover:bg-muted"
              )}
            >
              {s} ({findings.filter((f) => f.status === s).length})
            </button>
          ))}
        </div>
      )}

      {filtered.length === 0 ? (
        <p className="text-sm text-muted-foreground">No findings</p>
      ) : (
        <div className="space-y-2">
          {filtered.map((f) => (
            <FindingCard key={f.id} finding={f} />
          ))}
        </div>
      )}
    </div>
  );
}

function FindingCard({ finding: f }: { finding: Finding }) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div className="rounded-lg border border-border bg-card">
      <button
        onClick={() => setExpanded(!expanded)}
        className="flex w-full items-start gap-3 p-4 text-left"
      >
        <div className="flex-1">
          <div className="mb-1 flex items-center gap-2">
            <span className="font-mono text-xs text-muted-foreground">
              {f.id}
            </span>
            <SeverityBadge severity={f.severity} />
            <span
              className={cn(
                "rounded px-1.5 py-0.5 text-xs",
                f.status === "open" && "bg-destructive/10 text-destructive",
                f.status === "patched" && "bg-success/10 text-success",
                f.status === "verified" && "bg-success/10 text-success",
                f.status === "regressed" && "bg-warning/10 text-warning"
              )}
            >
              {f.status}
            </span>
            {f.exploited && (
              <span className="rounded bg-destructive/10 px-1.5 py-0.5 text-xs text-destructive">
                exploited
              </span>
            )}
          </div>
          <h3 className="text-sm font-medium text-card-foreground">
            {f.title}
          </h3>
          <p className="mt-1 text-xs text-muted-foreground">{f.description}</p>
        </div>
        {expanded ? (
          <ChevronDown className="h-4 w-4 text-muted-foreground" />
        ) : (
          <ChevronRight className="h-4 w-4 text-muted-foreground" />
        )}
      </button>

      {expanded && (
        <div className="border-t border-border px-4 py-3 text-xs">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <span className="text-muted-foreground">Category:</span>{" "}
              <span className="text-card-foreground">{f.category}</span>
            </div>
            <div>
              <span className="text-muted-foreground">Phase:</span>{" "}
              <span className="text-card-foreground">{f.phase}</span>
            </div>
            {f.source_file && (
              <div>
                <span className="text-muted-foreground">File:</span>{" "}
                <span className="font-mono text-card-foreground">
                  {f.source_file}
                  {f.source_line ? `:${f.source_line}` : ""}
                </span>
              </div>
            )}
            {f.matched_cve && (
              <div>
                <span className="text-muted-foreground">CVE:</span>{" "}
                <span className="font-mono text-accent">{f.matched_cve}</span>
              </div>
            )}
            <div>
              <span className="text-muted-foreground">Iteration:</span>{" "}
              <span className="text-card-foreground">
                {f.discovered_in_iteration}
                {f.patched_in_iteration
                  ? ` (patched in ${f.patched_in_iteration})`
                  : ""}
              </span>
            </div>
          </div>
          {f.remediation && (
            <div className="mt-3">
              <span className="text-muted-foreground">Remediation:</span>
              <p className="mt-1 text-card-foreground">{f.remediation}</p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function EventsPanel({
  events,
}: {
  events: Array<{
    event_type: string;
    timestamp: string;
    message: string;
    agent: string | null;
    iteration: number | null;
  }>;
}) {
  const reversed = [...events].reverse();

  return (
    <div className="space-y-1">
      {reversed.length === 0 ? (
        <p className="text-sm text-muted-foreground">No events yet</p>
      ) : (
        reversed.map((e, i) => (
          <div
            key={i}
            className="flex items-start gap-3 rounded px-2 py-1.5 text-xs hover:bg-muted/30"
          >
            <span className="w-16 shrink-0 text-muted-foreground">
              {new Date(e.timestamp).toLocaleTimeString()}
            </span>
            {e.agent && (
              <span
                className={cn(
                  "w-16 shrink-0 font-medium",
                  e.agent === "red_team" ? "text-destructive" : "text-accent"
                )}
              >
                {e.agent === "red_team" ? "Red" : "CISO"}
              </span>
            )}
            <span className="text-card-foreground">
              {e.message || e.event_type}
            </span>
          </div>
        ))
      )}
    </div>
  );
}

function ChatPanel({
  runId,
  isActive,
}: {
  runId: string;
  isActive: boolean;
}) {
  const [message, setMessage] = useState("");
  const [target, setTarget] = useState<"red_team" | "ciso">("red_team");
  const [chatHistory, setChatHistory] = useState<
    Array<{ agent: string; message: string; from: "human" | "system" }>
  >([]);

  const sendMutation = useMutation({
    mutationFn: () => api.runs.sendMessage(runId, target, message),
    onSuccess: () => {
      setChatHistory((prev) => [
        ...prev,
        { agent: target, message, from: "human" },
      ]);
      setMessage("");
      toast.success(`Message sent to ${target === "red_team" ? "Red Team" : "CISO"}`);
    },
    onError: (err) => toast.error(err.message),
  });

  return (
    <div className="flex h-full flex-col">
      <div className="flex-1 space-y-2 overflow-auto">
        {chatHistory.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-12 text-center">
            <MessageSquare className="mb-3 h-8 w-8 text-muted-foreground" />
            <p className="text-sm text-muted-foreground">
              Send messages to guide the red team or CISO during the run.
            </p>
          </div>
        ) : (
          chatHistory.map((msg, i) => (
            <div
              key={i}
              className={cn(
                "rounded-lg px-4 py-2 text-sm",
                msg.from === "human"
                  ? "ml-8 bg-accent/10 text-card-foreground"
                  : "mr-8 bg-muted text-card-foreground"
              )}
            >
              <span
                className={cn(
                  "text-xs font-medium",
                  msg.agent === "red_team"
                    ? "text-destructive"
                    : "text-accent"
                )}
              >
                {msg.from === "human" ? "You" : msg.agent} →{" "}
                {msg.from === "human"
                  ? msg.agent === "red_team"
                    ? "Red Team"
                    : "CISO"
                  : "You"}
              </span>
              <p className="mt-1">{msg.message}</p>
            </div>
          ))
        )}
      </div>

      {isActive && (
        <div className="mt-4 flex gap-2">
          <select
            value={target}
            onChange={(e) => setTarget(e.target.value as "red_team" | "ciso")}
            className="rounded-lg border border-border bg-card px-3 py-2 text-sm text-card-foreground"
          >
            <option value="red_team">Red Team</option>
            <option value="ciso">CISO</option>
          </select>
          <input
            type="text"
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && message.trim()) sendMutation.mutate();
            }}
            placeholder="Type a message..."
            className="flex-1 rounded-lg border border-border bg-card px-3 py-2 text-sm text-card-foreground placeholder:text-muted-foreground"
          />
          <button
            onClick={() => sendMutation.mutate()}
            disabled={!message.trim() || sendMutation.isPending}
            className="rounded-lg bg-accent px-3 py-2 text-accent-foreground disabled:opacity-50"
          >
            <Send className="h-4 w-4" />
          </button>
        </div>
      )}
    </div>
  );
}
