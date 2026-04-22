"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import {
  ArrowLeft,
  AlertTriangle,
  Info,
  GitBranch,
  Upload,
  Globe,
  ChevronDown,
} from "lucide-react";
import Link from "next/link";

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

type SourceType = "upload" | "git_repo" | "live_url";
type ScanMode = "static_only" | "static_dynamic" | "dynamic_only";
type InteractionMode = "auto" | "interactive" | "supervised";
type Provider = "mistral" | "anthropic" | "openai" | "azure" | "custom";

interface AgentConfig {
  provider: Provider;
  model: string;
  base_url: string; // only for "custom"
}

interface FormState {
  // Target
  source_type: SourceType;
  git_repo_url: string;
  git_branch: string;
  target_url: string;
  upload_path: string; // path returned from /api/v1/upload

  // Scan method
  scan_mode: ScanMode;

  // Scope
  severity_filter: string[];

  // Loop control
  max_iterations: number;
  convergence_threshold: number;
  max_time_minutes: number;
  auto_patch: boolean;

  // Agents
  red_team: AgentConfig;
  ciso: AgentConfig;

  // Interaction
  interaction_mode: InteractionMode;
}

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const MODELS_BY_PROVIDER: Record<Provider, string[]> = {
  mistral: ["devstral-2", "mistral-large-latest", "codestral-latest"],
  anthropic: ["claude-opus-4-6", "claude-sonnet-4-6", "claude-haiku-4-5-20251001"],
  openai: ["gpt-5.4", "gpt-4.1", "o3", "o4-mini"],
  azure: ["gpt-5.3-codex", "gpt-4.1"],
  custom: [],
};

const SCAN_MODE_INFO: Record<ScanMode, { label: string; description: string }> = {
  static_only: {
    label: "Static Analysis",
    description:
      "Analyzes source files without running them. Uses Semgrep, Bandit, and AI-powered pattern matching. Works with any language. Fast and safe — no code is executed.",
  },
  static_dynamic: {
    label: "Static + Dynamic",
    description:
      "Combines code analysis with live runtime testing. Deploys the app in an isolated sandbox and runs active exploit probes against it. More thorough but requires a target URL.",
  },
  dynamic_only: {
    label: "Dynamic / Runtime",
    description:
      "Skips code analysis. Runs active attacks against a live URL — injection, auth bypass, path traversal, fuzzing. Use this when you have a deployed service but no source access.",
  },
};

const INTERACTION_MODE_INFO: Record<
  InteractionMode,
  { label: string; description: string }
> = {
  auto: {
    label: "Autonomous",
    description:
      "Agents run fully unattended. Results appear when complete. Best for overnight or batch scans.",
  },
  interactive: {
    label: "Interactive",
    description:
      "Pauses after each iteration. You review findings and can redirect agents before the next cycle starts.",
  },
  supervised: {
    label: "Supervised",
    description:
      "Maximum control. Requires your explicit approval before any patch is applied.",
  },
};

const TIME_PRESETS = [
  { label: "15 min", value: 15 },
  { label: "30 min", value: 30 },
  { label: "1 hour", value: 60 },
  { label: "2 hours", value: 120 },
  { label: "4 hours", value: 240 },
];

const SEVERITIES = ["CRITICAL", "HIGH", "MEDIUM", "LOW"] as const;

const DEFAULTS: FormState = {
  source_type: "git_repo",
  git_repo_url: "",
  git_branch: "",
  target_url: "",
  upload_path: "",
  scan_mode: "static_only",
  severity_filter: ["CRITICAL", "HIGH"],
  max_iterations: 5,
  convergence_threshold: 2,
  max_time_minutes: 60,
  auto_patch: true,
  red_team: { provider: "anthropic", model: "claude-opus-4-6", base_url: "" },
  ciso: { provider: "anthropic", model: "claude-sonnet-4-6", base_url: "" },
  interaction_mode: "auto",
};

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function needsTargetUrl(mode: ScanMode) {
  return mode === "dynamic_only" || mode === "static_dynamic";
}

function severityBadgeColor(s: string) {
  switch (s) {
    case "CRITICAL":
      return "border-red-500 bg-red-500/10 text-red-400";
    case "HIGH":
      return "border-orange-500 bg-orange-500/10 text-orange-400";
    case "MEDIUM":
      return "border-amber-500 bg-amber-500/10 text-amber-400";
    case "LOW":
      return "border-blue-500 bg-blue-500/10 text-blue-400";
    default:
      return "border-border text-muted-foreground";
  }
}

// ---------------------------------------------------------------------------
// Tooltip component
// ---------------------------------------------------------------------------

function Tip({ text }: { text: string }) {
  return (
    <span className="group relative ml-1.5 inline-flex">
      <Info className="h-3.5 w-3.5 cursor-help text-muted-foreground" />
      <span className="pointer-events-none absolute bottom-full left-1/2 z-50 mb-2 w-64 -translate-x-1/2 rounded-lg border border-border bg-card p-2.5 text-xs text-card-foreground opacity-0 shadow-lg transition-opacity group-hover:opacity-100">
        {text}
      </span>
    </span>
  );
}

// ---------------------------------------------------------------------------
// Section wrapper
// ---------------------------------------------------------------------------

function Section({
  step,
  title,
  subtitle,
  children,
}: {
  step: number;
  title: string;
  subtitle: string;
  children: React.ReactNode;
}) {
  return (
    <div className="rounded-xl border border-border bg-card">
      <div className="flex items-start gap-3 border-b border-border px-5 py-4">
        <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent text-xs font-bold text-accent-foreground">
          {step}
        </span>
        <div>
          <h2 className="text-sm font-semibold text-card-foreground">{title}</h2>
          <p className="mt-0.5 text-xs text-muted-foreground">{subtitle}</p>
        </div>
      </div>
      <div className="space-y-4 p-5">{children}</div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Field primitives
// ---------------------------------------------------------------------------

function Label({
  htmlFor,
  children,
}: {
  htmlFor?: string;
  children: React.ReactNode;
}) {
  return (
    <label
      htmlFor={htmlFor}
      className="block text-xs font-medium text-muted-foreground"
    >
      {children}
    </label>
  );
}

function Input({
  id,
  value,
  onChange,
  placeholder,
  type = "text",
  required,
  min,
  max,
}: {
  id?: string;
  value: string | number;
  onChange: (v: string) => void;
  placeholder?: string;
  type?: string;
  required?: boolean;
  min?: number;
  max?: number;
}) {
  return (
    <input
      id={id}
      type={type}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      placeholder={placeholder}
      required={required}
      min={min}
      max={max}
      className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-card-foreground placeholder:text-muted-foreground/50 focus:border-accent focus:outline-none"
    />
  );
}

function Select<T extends string>({
  id,
  value,
  options,
  onChange,
}: {
  id?: string;
  value: T;
  options: ReadonlyArray<{ value: T; label: string }>;
  onChange: (v: T) => void;
}) {
  return (
    <div className="relative">
      <select
        id={id}
        value={value}
        onChange={(e) => onChange(e.target.value as T)}
        className="w-full appearance-none rounded-lg border border-border bg-background px-3 py-2 pr-8 text-sm text-card-foreground focus:border-accent focus:outline-none"
      >
        {options.map((opt) => (
          <option key={opt.value} value={opt.value}>
            {opt.label}
          </option>
        ))}
      </select>
      <ChevronDown className="pointer-events-none absolute right-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" />
    </div>
  );
}

// ---------------------------------------------------------------------------
// Source type segmented control
// ---------------------------------------------------------------------------

function SourceTypeSelector({
  value,
  onChange,
}: {
  value: SourceType;
  onChange: (v: SourceType) => void;
}) {
  const opts: Array<{ value: SourceType; label: string; icon: React.ReactNode }> =
    [
      { value: "git_repo", label: "Git Repository", icon: <GitBranch className="h-3.5 w-3.5" /> },
      { value: "upload", label: "Upload Files", icon: <Upload className="h-3.5 w-3.5" /> },
      { value: "live_url", label: "Live URL", icon: <Globe className="h-3.5 w-3.5" /> },
    ];
  return (
    <div className="flex gap-1 rounded-lg border border-border bg-background p-1">
      {opts.map((o) => (
        <button
          key={o.value}
          type="button"
          onClick={() => onChange(o.value)}
          className={`flex flex-1 items-center justify-center gap-1.5 rounded-md px-3 py-2 text-xs font-medium transition-colors ${
            value === o.value
              ? "bg-accent text-accent-foreground"
              : "text-muted-foreground hover:text-card-foreground"
          }`}
        >
          {o.icon}
          {o.label}
        </button>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Agent config block
// ---------------------------------------------------------------------------

function AgentBlock({
  title,
  description,
  config,
  onChange,
}: {
  title: string;
  description: string;
  config: AgentConfig;
  onChange: (c: AgentConfig) => void;
}) {
  const models = MODELS_BY_PROVIDER[config.provider];

  function setProvider(p: Provider) {
    const defaultModel = MODELS_BY_PROVIDER[p][0] ?? "";
    onChange({ ...config, provider: p, model: defaultModel });
  }

  return (
    <div className="space-y-3 rounded-lg border border-border/60 p-4">
      <div>
        <p className="text-xs font-semibold text-card-foreground">{title}</p>
        <p className="mt-0.5 text-xs text-muted-foreground">{description}</p>
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div className="space-y-1">
          <Label>Provider</Label>
          <Select
            value={config.provider}
            options={[
              { value: "mistral", label: "Mistral" },
              { value: "anthropic", label: "Anthropic" },
              { value: "openai", label: "OpenAI" },
              { value: "azure", label: "Azure OpenAI" },
              { value: "custom", label: "Custom endpoint" },
            ]}
            onChange={setProvider}
          />
        </div>
        <div className="space-y-1">
          <Label>Model</Label>
          {models.length > 0 ? (
            <Select
              value={config.model}
              options={models.map((m) => ({ value: m, label: m }))}
              onChange={(m) => onChange({ ...config, model: m })}
            />
          ) : (
            <Input
              value={config.model}
              onChange={(m) => onChange({ ...config, model: m })}
              placeholder="model-name"
            />
          )}
        </div>
      </div>
      {config.provider === "custom" && (
        <div className="space-y-1">
          <Label>Base URL</Label>
          <Input
            value={config.base_url}
            onChange={(v) => onChange({ ...config, base_url: v })}
            placeholder="http://localhost:11434/v1"
          />
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main page
// ---------------------------------------------------------------------------

export default function NewRunPage() {
  const [form, setForm] = useState<FormState>(DEFAULTS);
  const [submitting, setSubmitting] = useState(false);
  const router = useRouter();

  const update = <K extends keyof FormState>(k: K, v: FormState[K]) =>
    setForm((prev) => ({ ...prev, [k]: v }));

  // Severity toggles (include = checked)
  function toggleSeverity(s: string) {
    const active = form.severity_filter.includes(s);
    update(
      "severity_filter",
      active
        ? form.severity_filter.filter((x) => x !== s)
        : [...form.severity_filter, s]
    );
  }

  // Dynamic scan needs a live URL
  const dynamicNeedsUrl =
    needsTargetUrl(form.scan_mode) && form.source_type !== "live_url";

  // Build human-readable summary for submit button
  const sourceSummary =
    form.source_type === "git_repo"
      ? form.git_repo_url || "a git repository"
      : form.source_type === "live_url"
      ? form.target_url || "a live URL"
      : "uploaded files";
  const severitySummary =
    form.severity_filter.length === 0
      ? "all severities"
      : form.severity_filter.join(", ");
  const modeSummary = SCAN_MODE_INFO[form.scan_mode].label.toLowerCase();

  // Validate before submit
  function validate(): string | null {
    if (form.source_type === "git_repo" && !form.git_repo_url.trim())
      return "Git repository URL is required.";
    if (form.source_type === "live_url" && !form.target_url.trim())
      return "Target URL is required.";
    if (form.source_type === "upload" && !form.upload_path)
      return "Please upload a file before starting.";
    if (needsTargetUrl(form.scan_mode) && !form.target_url.trim())
      return "Dynamic scanning requires a target URL. Switch source to 'Live URL' or use Static Analysis.";
    return null;
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const err = validate();
    if (err) {
      toast.error(err);
      return;
    }
    setSubmitting(true);
    try {
      // Build properly shaped RunConfig matching backend schema
      const config: Record<string, unknown> = {
        source_type:
          form.source_type === "live_url" ? "gcp_deploy" : form.source_type,
        scan_mode: form.scan_mode,
        severity_filter:
          form.severity_filter.length > 0
            ? form.severity_filter
            : ["CRITICAL", "HIGH", "MEDIUM", "LOW"],
        max_iterations: form.max_iterations,
        convergence_threshold: form.convergence_threshold,
        max_time_seconds: form.max_time_minutes * 60,
        auto_patch: form.auto_patch,
        interaction_mode: form.interaction_mode,
        red_team: {
          provider: form.red_team.provider,
          model: form.red_team.model,
          ...(form.red_team.provider === "custom" && form.red_team.base_url
            ? { base_url: form.red_team.base_url }
            : {}),
        },
        ciso: {
          provider: form.ciso.provider,
          model: form.ciso.model,
          ...(form.ciso.provider === "custom" && form.ciso.base_url
            ? { base_url: form.ciso.base_url }
            : {}),
        },
      };

      if (form.source_type === "git_repo") {
        config.git_repo_url = form.git_repo_url;
        if (form.git_branch.trim()) config.git_branch = form.git_branch;
      } else if (form.source_type === "live_url") {
        config.target_url = form.target_url;
      } else if (form.source_type === "upload" && form.upload_path) {
        config.source_path = form.upload_path;
      }

      if (form.target_url.trim() && form.source_type !== "live_url") {
        config.target_url = form.target_url;
      }

      const res = await fetch("/api/v1/runs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ config }),
      });
      if (!res.ok) {
        const body = await res.text();
        throw new Error(body);
      }
      const data = await res.json();
      toast.success("Analysis started");
      router.push(`/runs/${data.id}/`);
    } catch (err) {
      toast.error(
        `Failed to start: ${err instanceof Error ? err.message : "Unknown error"}`
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto max-w-2xl p-8">
      <Link
        href="/runs/"
        className="mb-6 flex items-center gap-1 text-sm text-muted-foreground hover:text-card-foreground"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to Runs
      </Link>

      <div className="mb-8">
        <h1 className="text-2xl font-bold text-foreground">New Analysis Run</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Configure the adversarial loop. Red Team finds vulnerabilities, CISO
          patches them — automatically, in cycles.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-5">
        {/* ---------------------------------------------------------------- */}
        {/* 1. Target                                                        */}
        {/* ---------------------------------------------------------------- */}
        <Section
          step={1}
          title="Target"
          subtitle="What code or service should Crucible harden?"
        >
          <div className="space-y-1">
            <Label>Source type</Label>
            <SourceTypeSelector
              value={form.source_type}
              onChange={(v) => update("source_type", v)}
            />
          </div>

          {form.source_type === "git_repo" && (
            <>
              <div className="space-y-1">
                <Label htmlFor="git_repo_url">
                  Repository URL
                </Label>
                <Input
                  id="git_repo_url"
                  value={form.git_repo_url}
                  onChange={(v) => update("git_repo_url", v)}
                  placeholder="https://github.com/owner/repo"
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="git_branch">
                  Branch
                  <Tip text="Leave blank to use the repository default branch (usually main or master)." />
                </Label>
                <Input
                  id="git_branch"
                  value={form.git_branch}
                  onChange={(v) => update("git_branch", v)}
                  placeholder="main  (optional)"
                />
              </div>
            </>
          )}

          {form.source_type === "upload" && (
            <div className="space-y-2">
              <Label>Upload source code</Label>
              <UploadZone
                onUploaded={(path) => update("upload_path", path)}
                currentPath={form.upload_path}
              />
            </div>
          )}

          {form.source_type === "live_url" && (
            <div className="space-y-1">
              <Label htmlFor="target_url">
                Target URL
                <span className="ml-1 text-red-400">*</span>
                <Tip text="The URL of the deployed application to test. Crucible will run active exploit probes against this endpoint." />
              </Label>
              <Input
                id="target_url"
                value={form.target_url}
                onChange={(v) => update("target_url", v)}
                placeholder="https://app.example.com"
                required
              />
            </div>
          )}
        </Section>

        {/* ---------------------------------------------------------------- */}
        {/* 2. Analysis Method                                               */}
        {/* ---------------------------------------------------------------- */}
        <Section
          step={2}
          title="Analysis Method"
          subtitle="How should the Red Team look for vulnerabilities?"
        >
          <div className="space-y-1">
            <Label htmlFor="scan_mode">Scan mode</Label>
            <Select
              id="scan_mode"
              value={form.scan_mode}
              options={Object.entries(SCAN_MODE_INFO).map(([k, v]) => ({
                value: k as ScanMode,
                label: v.label,
              }))}
              onChange={(v) => update("scan_mode", v)}
            />
          </div>

          {/* Inline description of selected mode */}
          <div className="rounded-lg border border-border/50 bg-background px-4 py-3 text-xs text-muted-foreground">
            {SCAN_MODE_INFO[form.scan_mode].description}
          </div>

          {/* Warning if dynamic mode selected without live URL */}
          {dynamicNeedsUrl && (
            <div className="flex items-start gap-2 rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-3">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
              <p className="text-xs text-amber-300">
                <strong>Dynamic scanning requires a live target.</strong> Switch
                the Source to &ldquo;Live URL&rdquo; and enter your target URL, or
                change the scan mode to &ldquo;Static Analysis&rdquo;.
              </p>
            </div>
          )}

          {/* Show target_url field here too if dynamic mode + live_url is chosen */}
          {needsTargetUrl(form.scan_mode) && form.source_type !== "live_url" && (
            <div className="space-y-1">
              <Label htmlFor="target_url_dyn">
                Target URL (for runtime probes)
                <Tip text="Crucible will run active exploit attempts against this URL during dynamic phases." />
              </Label>
              <Input
                id="target_url_dyn"
                value={form.target_url}
                onChange={(v) => update("target_url", v)}
                placeholder="https://app.example.com"
              />
            </div>
          )}
        </Section>

        {/* ---------------------------------------------------------------- */}
        {/* 3. Scope                                                         */}
        {/* ---------------------------------------------------------------- */}
        <Section
          step={3}
          title="Scope"
          subtitle="Which findings should be reported and acted on?"
        >
          <div className="space-y-2">
            <div className="flex items-center gap-1.5">
              <Label>Severity filter</Label>
              <Tip text="Only findings at a checked severity level will be reported and used to drive patching. Toggle all to include everything." />
            </div>
            <p className="text-xs text-muted-foreground">
              Checked = included. Un-check a level to skip it entirely (e.g.,
              un-check LOW to focus only on what matters in production).
            </p>
            <div className="flex flex-wrap gap-2 pt-1">
              {SEVERITIES.map((s) => {
                const active = form.severity_filter.includes(s);
                return (
                  <button
                    key={s}
                    type="button"
                    onClick={() => toggleSeverity(s)}
                    className={`rounded-lg border px-3 py-1.5 text-xs font-semibold transition-colors ${
                      active
                        ? severityBadgeColor(s)
                        : "border-border text-muted-foreground opacity-40 hover:opacity-70"
                    }`}
                  >
                    {s}
                  </button>
                );
              })}
            </div>
          </div>
        </Section>

        {/* ---------------------------------------------------------------- */}
        {/* 4. Loop Control                                                  */}
        {/* ---------------------------------------------------------------- */}
        <Section
          step={4}
          title="Loop Control"
          subtitle="How long should the Red Team / CISO cycle run?"
        >
          <div className="space-y-4">
            <div className="space-y-1">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-1">
                  <Label>Max iterations</Label>
                  <Tip text="One iteration = Red Team scans → CISO patches → verify the fixes hold. After this many cycles, the run stops regardless of findings." />
                </div>
                <span className="text-sm font-semibold text-card-foreground">
                  {form.max_iterations}
                </span>
              </div>
              <input
                type="range"
                min={1}
                max={20}
                value={form.max_iterations}
                onChange={(e) =>
                  update("max_iterations", parseInt(e.target.value, 10))
                }
                className="w-full accent-accent"
              />
              <div className="flex justify-between text-xs text-muted-foreground/60">
                <span>1 (quick)</span>
                <span>20 (thorough)</span>
              </div>
            </div>

            <div className="space-y-1">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-1">
                  <Label>Stop after N quiet iterations</Label>
                  <Tip text='Early-exit condition. If the Red Team finds zero new vulnerabilities for this many cycles in a row, the loop stops — the code is considered "clean enough". Example: set to 2 and the run ends after 2 back-to-back iterations with no new findings.' />
                </div>
                <span className="text-sm font-semibold text-card-foreground">
                  {form.convergence_threshold}
                </span>
              </div>
              <input
                type="range"
                min={1}
                max={10}
                value={form.convergence_threshold}
                onChange={(e) =>
                  update("convergence_threshold", parseInt(e.target.value, 10))
                }
                className="w-full accent-accent"
              />
              <div className="flex justify-between text-xs text-muted-foreground/60">
                <span>1 (stop immediately)</span>
                <span>10 (very persistent)</span>
              </div>
            </div>

            <div className="space-y-2">
              <div className="flex items-center gap-1">
                <Label>Time limit</Label>
                <Tip text="Hard wall-clock timeout. The run stops when this time is reached, regardless of how many iterations have completed." />
              </div>
              <div className="flex gap-2">
                {TIME_PRESETS.map((p) => (
                  <button
                    key={p.value}
                    type="button"
                    onClick={() => update("max_time_minutes", p.value)}
                    className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                      form.max_time_minutes === p.value
                        ? "border-accent bg-accent/10 text-accent"
                        : "border-border text-muted-foreground hover:border-accent/50"
                    }`}
                  >
                    {p.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex items-start gap-3 rounded-lg border border-border/50 bg-background px-4 py-3">
              <input
                type="checkbox"
                id="auto_patch"
                checked={form.auto_patch}
                onChange={(e) => update("auto_patch", e.target.checked)}
                className="mt-0.5 rounded border-border accent-accent"
              />
              <div>
                <label
                  htmlFor="auto_patch"
                  className="text-xs font-medium text-card-foreground"
                >
                  Auto-apply patches
                </label>
                <p className="mt-0.5 text-xs text-muted-foreground">
                  CISO patches are applied automatically without human review.
                  Fastest option. Uncheck to receive patch recommendations only.
                </p>
              </div>
            </div>
          </div>
        </Section>

        {/* ---------------------------------------------------------------- */}
        {/* 5. Agents                                                        */}
        {/* ---------------------------------------------------------------- */}
        <Section
          step={5}
          title="Agents"
          subtitle="Which AI models power the Red Team and CISO?"
        >
          <AgentBlock
            title="Red Team Agent"
            description="Offensive agent. Scans for vulnerabilities, generates proof-of-concept exploits, and proposes attack vectors."
            config={form.red_team}
            onChange={(c) => update("red_team", c)}
          />
          <AgentBlock
            title="CISO Agent"
            description="Defensive agent. Analyzes red team findings, generates patches, and verifies fixes don't introduce regressions."
            config={form.ciso}
            onChange={(c) => update("ciso", c)}
          />
        </Section>

        {/* ---------------------------------------------------------------- */}
        {/* 6. Interaction Mode                                              */}
        {/* ---------------------------------------------------------------- */}
        <Section
          step={6}
          title="Interaction Mode"
          subtitle="How involved do you want to be during the run?"
        >
          <div className="space-y-2">
            {(Object.entries(INTERACTION_MODE_INFO) as Array<[InteractionMode, { label: string; description: string }]>).map(
              ([mode, info]) => (
                <label
                  key={mode}
                  className={`flex cursor-pointer items-start gap-3 rounded-lg border px-4 py-3 transition-colors ${
                    form.interaction_mode === mode
                      ? "border-accent bg-accent/5"
                      : "border-border hover:border-accent/40"
                  }`}
                >
                  <input
                    type="radio"
                    name="interaction_mode"
                    value={mode}
                    checked={form.interaction_mode === mode}
                    onChange={() => update("interaction_mode", mode)}
                    className="mt-0.5 accent-accent"
                  />
                  <div>
                    <p className="text-xs font-semibold text-card-foreground">
                      {info.label}
                    </p>
                    <p className="mt-0.5 text-xs text-muted-foreground">
                      {info.description}
                    </p>
                  </div>
                </label>
              )
            )}
          </div>
        </Section>

        {/* ---------------------------------------------------------------- */}
        {/* Submit                                                           */}
        {/* ---------------------------------------------------------------- */}
        <div className="rounded-xl border border-accent/30 bg-accent/5 p-5">
          <p className="mb-1 text-xs text-muted-foreground">
            Ready to launch? Crucible will:
          </p>
          <p className="mb-4 text-sm text-card-foreground">
            Scan <strong>{sourceSummary}</strong> for{" "}
            <strong>{severitySummary}</strong> findings using{" "}
            <strong>{modeSummary}</strong>, up to{" "}
            <strong>{form.max_iterations} iterations</strong>.
          </p>
          <button
            type="submit"
            disabled={submitting || dynamicNeedsUrl}
            className="w-full rounded-lg bg-accent py-3 text-sm font-semibold text-accent-foreground transition-opacity hover:bg-accent/90 disabled:opacity-50"
          >
            {submitting ? "Starting…" : "Start Analysis"}
          </button>
          {dynamicNeedsUrl && (
            <p className="mt-2 text-center text-xs text-amber-400">
              Fix the dynamic scanning configuration above before starting.
            </p>
          )}
        </div>
      </form>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Upload zone component
// ---------------------------------------------------------------------------

function UploadZone({
  onUploaded,
  currentPath,
}: {
  onUploaded: (path: string) => void;
  currentPath: string;
}) {
  const [uploading, setUploading] = useState(false);
  const [filename, setFilename] = useState("");

  async function handleFile(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await fetch("/api/v1/upload", { method: "POST", body: fd });
      if (!res.ok) throw new Error(await res.text());
      const data = await res.json();
      onUploaded(data.path ?? data.upload_path ?? data.file_path ?? "");
      setFilename(file.name);
      toast.success(`Uploaded ${file.name}`);
    } catch (err) {
      toast.error(
        `Upload failed: ${err instanceof Error ? err.message : "error"}`
      );
    } finally {
      setUploading(false);
    }
  }

  return (
    <label className="flex cursor-pointer flex-col items-center gap-2 rounded-lg border-2 border-dashed border-border px-4 py-8 text-center transition-colors hover:border-accent/50">
      <Upload className="h-6 w-6 text-muted-foreground" />
      {currentPath ? (
        <span className="text-xs text-accent">{filename || "File uploaded"}</span>
      ) : uploading ? (
        <span className="text-xs text-muted-foreground">Uploading…</span>
      ) : (
        <>
          <span className="text-xs font-medium text-card-foreground">
            Drop a zip or tar archive here
          </span>
          <span className="text-xs text-muted-foreground">
            or click to browse
          </span>
        </>
      )}
      <input
        type="file"
        accept=".zip,.tar,.tar.gz,.tgz"
        onChange={handleFile}
        className="sr-only"
      />
    </label>
  );
}
