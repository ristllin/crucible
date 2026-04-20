"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Shield, Database, AlertTriangle, CheckCircle } from "lucide-react";

export default function DashboardPage() {
  const { data: stats } = useQuery({
    queryKey: ["cve-stats"],
    queryFn: () => api.cves.stats(),
  });

  const { data: health } = useQuery({
    queryKey: ["health"],
    queryFn: () => api.health(),
  });

  return (
    <div className="p-8">
      <h1 className="mb-8 text-2xl font-bold text-foreground">Dashboard</h1>

      <div className="mb-8 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          icon={<Shield className="h-5 w-5 text-accent" />}
          label="Service Status"
          value={health?.status === "ok" ? "Online" : "Offline"}
          color={health?.status === "ok" ? "text-success" : "text-destructive"}
        />
        <StatCard
          icon={<Database className="h-5 w-5 text-accent" />}
          label="Total CVEs"
          value={stats?.total ?? 0}
        />
        <StatCard
          icon={<CheckCircle className="h-5 w-5 text-success" />}
          label="With Code"
          value={stats?.with_code ?? 0}
        />
        <StatCard
          icon={<AlertTriangle className="h-5 w-5 text-warning" />}
          label="Coverage"
          value={
            stats && stats.total > 0
              ? `${Math.round((stats.with_code / stats.total) * 100)}%`
              : "N/A"
          }
        />
      </div>

      {stats && Object.keys(stats.by_severity).length > 0 && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <DistributionCard
            title="By Severity"
            data={stats.by_severity}
            colorMap={{
              CRITICAL: "bg-severity-critical",
              HIGH: "bg-severity-high",
              MEDIUM: "bg-severity-medium",
              LOW: "bg-severity-low",
            }}
          />
          <DistributionCard
            title="By Language"
            data={stats.by_language}
          />
        </div>
      )}

      {stats && stats.total === 0 && (
        <div className="rounded-lg border border-border bg-card p-8 text-center">
          <Database className="mx-auto mb-4 h-12 w-12 text-muted-foreground" />
          <h2 className="mb-2 text-lg font-semibold text-card-foreground">
            No CVE Data Yet
          </h2>
          <p className="text-muted-foreground">
            Head to the CVE Browser and sync your first batch of CVEs to get
            started.
          </p>
        </div>
      )}
    </div>
  );
}

function StatCard({
  icon,
  label,
  value,
  color,
}: {
  icon: React.ReactNode;
  label: string;
  value: string | number;
  color?: string;
}) {
  return (
    <div className="rounded-lg border border-border bg-card p-4">
      <div className="mb-2 flex items-center gap-2">
        {icon}
        <span className="text-sm text-muted-foreground">{label}</span>
      </div>
      <div className={cn("text-2xl font-bold", color ?? "text-card-foreground")}>
        {value}
      </div>
    </div>
  );
}

function DistributionCard({
  title,
  data,
  colorMap,
}: {
  title: string;
  data: Record<string, number>;
  colorMap?: Record<string, string>;
}) {
  const total = Object.values(data).reduce((s, v) => s + v, 0);
  const sorted = Object.entries(data).sort(([, a], [, b]) => b - a);

  return (
    <div className="rounded-lg border border-border bg-card p-4">
      <h3 className="mb-4 text-sm font-semibold text-card-foreground">
        {title}
      </h3>
      <div className="space-y-3">
        {sorted.map(([key, count]) => {
          const pct = total > 0 ? (count / total) * 100 : 0;
          return (
            <div key={key}>
              <div className="mb-1 flex items-center justify-between text-xs">
                <span className="text-muted-foreground">{key}</span>
                <span className="text-card-foreground">
                  {count} ({pct.toFixed(0)}%)
                </span>
              </div>
              <div className="h-2 overflow-hidden rounded-full bg-muted">
                <div
                  className={cn(
                    "h-full rounded-full transition-all",
                    colorMap?.[key] ?? "bg-accent"
                  )}
                  style={{ width: `${pct}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function cn(...classes: (string | undefined | false)[]) {
  return classes.filter(Boolean).join(" ");
}
