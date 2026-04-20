"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { ArrowLeft } from "lucide-react";
import Link from "next/link";

interface RunConfigForm {
  max_iterations: number;
  max_time_seconds: number;
  convergence_threshold: number;
  scan_mode: string;
  auto_patch: boolean;
  interaction_mode: string;
  severity_filter: string[];
  red_team_provider: string;
  red_team_model: string;
  ciso_provider: string;
  ciso_model: string;
}

const DEFAULTS: RunConfigForm = {
  max_iterations: 5,
  max_time_seconds: 3600,
  convergence_threshold: 2,
  scan_mode: "static_only",
  auto_patch: true,
  interaction_mode: "auto",
  severity_filter: [],
  red_team_provider: "anthropic",
  red_team_model: "claude-opus-4-6",
  ciso_provider: "anthropic",
  ciso_model: "claude-sonnet-4-6",
};

const PROVIDERS = ["mistral", "anthropic", "openai", "azure", "custom"] as const;
const SCAN_MODES = [
  { value: "static_only", label: "Static Only" },
  { value: "static_dynamic", label: "Static + Dynamic" },
  { value: "dynamic_only", label: "Dynamic Only" },
] as const;
const INTERACTION_MODES = [
  { value: "auto", label: "Autonomous" },
  { value: "interactive", label: "Interactive" },
  { value: "supervised", label: "Supervised" },
] as const;
const SEVERITIES = ["CRITICAL", "HIGH", "MEDIUM", "LOW"] as const;

export default function NewRunPage() {
  const [config, setConfig] = useState<RunConfigForm>(DEFAULTS);
  const router = useRouter();

  const update = <K extends keyof RunConfigForm>(
    key: K,
    value: RunConfigForm[K]
  ) => {
    setConfig((prev) => ({ ...prev, [key]: value }));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await fetch("/api/v1/runs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(config),
      });
      if (!res.ok) throw new Error(await res.text());
      const data = await res.json();
      toast.success("Run started");
      router.push(`/runs/${data.run_id}/`);
    } catch (err) {
      toast.error(`Failed to start run: ${err instanceof Error ? err.message : "Unknown error"}`);
    }
  };

  return (
    <div className="mx-auto max-w-2xl p-8">
      <Link
        href="/runs/"
        className="mb-6 flex items-center gap-1 text-sm text-muted-foreground hover:text-card-foreground"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to Runs
      </Link>

      <h1 className="mb-8 text-2xl font-bold text-foreground">
        Configure Run
      </h1>

      <form onSubmit={handleSubmit} className="space-y-8">
        {/* Loop Settings */}
        <Section title="Loop Settings">
          <NumberField
            label="Max Iterations"
            value={config.max_iterations}
            onChange={(v) => update("max_iterations", v)}
            min={1}
            max={50}
          />
          <NumberField
            label="Max Time (seconds)"
            value={config.max_time_seconds}
            onChange={(v) => update("max_time_seconds", v)}
            min={60}
            max={86400}
          />
          <NumberField
            label="Convergence Threshold"
            value={config.convergence_threshold}
            onChange={(v) => update("convergence_threshold", v)}
            min={1}
            max={10}
          />
        </Section>

        {/* Mode Settings */}
        <Section title="Mode">
          <SelectField
            label="Scan Mode"
            value={config.scan_mode}
            options={SCAN_MODES}
            onChange={(v) => update("scan_mode", v)}
          />
          <SelectField
            label="Interaction Mode"
            value={config.interaction_mode}
            options={INTERACTION_MODES}
            onChange={(v) => update("interaction_mode", v)}
          />
          <div className="flex items-center gap-3">
            <input
              type="checkbox"
              id="auto_patch"
              checked={config.auto_patch}
              onChange={(e) => update("auto_patch", e.target.checked)}
              className="rounded border-border"
            />
            <label htmlFor="auto_patch" className="text-sm text-card-foreground">
              Auto-apply patches
            </label>
          </div>
        </Section>

        {/* Severity Filter */}
        <Section title="Severity Filter">
          <div className="flex flex-wrap gap-2">
            {SEVERITIES.map((s) => {
              const active = config.severity_filter.includes(s);
              return (
                <button
                  key={s}
                  type="button"
                  onClick={() =>
                    update(
                      "severity_filter",
                      active
                        ? config.severity_filter.filter((x) => x !== s)
                        : [...config.severity_filter, s]
                    )
                  }
                  className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                    active
                      ? "border-accent bg-accent/10 text-accent"
                      : "border-border text-muted-foreground hover:border-accent/50"
                  }`}
                >
                  {s}
                </button>
              );
            })}
          </div>
          <p className="text-xs text-muted-foreground">
            Leave empty to include all severities.
          </p>
        </Section>

        {/* Agent Config */}
        <Section title="Red Team Agent">
          <SelectField
            label="Provider"
            value={config.red_team_provider}
            options={PROVIDERS.map((p) => ({ value: p, label: p }))}
            onChange={(v) => update("red_team_provider", v)}
          />
          <TextField
            label="Model"
            value={config.red_team_model}
            onChange={(v) => update("red_team_model", v)}
          />
        </Section>

        <Section title="CISO Agent">
          <SelectField
            label="Provider"
            value={config.ciso_provider}
            options={PROVIDERS.map((p) => ({ value: p, label: p }))}
            onChange={(v) => update("ciso_provider", v)}
          />
          <TextField
            label="Model"
            value={config.ciso_model}
            onChange={(v) => update("ciso_model", v)}
          />
        </Section>

        <button
          type="submit"
          className="w-full rounded-lg bg-accent py-3 text-sm font-semibold text-accent-foreground hover:bg-accent/90"
        >
          Start Run
        </button>
      </form>
    </div>
  );
}

function Section({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <div className="space-y-4 rounded-lg border border-border bg-card p-5">
      <h2 className="text-sm font-semibold text-card-foreground">{title}</h2>
      {children}
    </div>
  );
}

function NumberField({
  label,
  value,
  onChange,
  min,
  max,
}: {
  label: string;
  value: number;
  onChange: (v: number) => void;
  min?: number;
  max?: number;
}) {
  return (
    <div className="flex items-center justify-between">
      <label className="text-sm text-muted-foreground">{label}</label>
      <input
        type="number"
        value={value}
        onChange={(e) => onChange(parseInt(e.target.value, 10) || 0)}
        min={min}
        max={max}
        className="w-24 rounded-lg border border-border bg-background px-3 py-1.5 text-right text-sm text-card-foreground focus:border-accent focus:outline-none"
      />
    </div>
  );
}

function TextField({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
}) {
  return (
    <div className="flex items-center justify-between gap-4">
      <label className="shrink-0 text-sm text-muted-foreground">{label}</label>
      <input
        type="text"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="flex-1 rounded-lg border border-border bg-background px-3 py-1.5 text-sm text-card-foreground focus:border-accent focus:outline-none"
      />
    </div>
  );
}

function SelectField({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: string;
  options: ReadonlyArray<{ value: string; label: string }>;
  onChange: (v: string) => void;
}) {
  return (
    <div className="flex items-center justify-between">
      <label className="text-sm text-muted-foreground">{label}</label>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="rounded-lg border border-border bg-background px-3 py-1.5 text-sm text-card-foreground focus:border-accent focus:outline-none"
      >
        {options.map((opt) => (
          <option key={opt.value} value={opt.value}>
            {opt.label}
          </option>
        ))}
      </select>
    </div>
  );
}
