"use client";

import { useState } from "react";
import { useCVEList, useCVEStats, useCVESync } from "@/hooks/use-cves";
import { SeverityBadge } from "@/components/severity-badge";
import { CodeDiffViewer } from "@/components/code-diff-viewer";
import { cn } from "@/lib/utils";
import type { CVEEntry, CVEQueryParams } from "@/lib/api";
import {
  Database,
  RefreshCw,
  Search,
  X,
  ChevronDown,
  Code,
  ExternalLink,
} from "lucide-react";
import { toast } from "sonner";

const SEVERITIES = ["CRITICAL", "HIGH", "MEDIUM", "LOW"] as const;
const LANGUAGES = ["python", "javascript", "typescript", "go", "java", "rust", "c", "cpp"] as const;

export default function CVEBrowserPage() {
  const [filters, setFilters] = useState<CVEQueryParams>({ limit: 50 });
  const [selectedCVE, setSelectedCVE] = useState<CVEEntry | null>(null);
  const [searchText, setSearchText] = useState("");

  const { data: cves, isLoading } = useCVEList(filters);
  const { data: stats } = useCVEStats();
  const sync = useCVESync();

  const handleSync = () => {
    sync.mutate(undefined, {
      onSuccess: (data) => toast.success(data.message),
      onError: (err) => toast.error(`Sync failed: ${err.message}`),
    });
  };

  const updateFilter = (key: keyof CVEQueryParams, value: string | boolean | undefined) => {
    setFilters((prev) => {
      const next = { ...prev, [key]: value || undefined };
      if (!value) delete next[key];
      return next;
    });
  };

  const filteredCVEs = cves?.filter((cve) => {
    if (!searchText) return true;
    const q = searchText.toLowerCase();
    return (
      cve.cve_id.toLowerCase().includes(q) ||
      cve.description.toLowerCase().includes(q) ||
      cve.cwe_ids.some((id) => id.toLowerCase().includes(q))
    );
  });

  return (
    <div className="flex h-full flex-col">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-border px-6 py-4">
        <div>
          <h1 className="text-xl font-bold text-foreground">CVE Browser</h1>
          <p className="text-sm text-muted-foreground">
            {stats
              ? `${stats.total} CVEs collected, ${stats.with_code} with code`
              : "Loading..."}
          </p>
        </div>
        <button
          onClick={handleSync}
          disabled={sync.isPending}
          className="flex items-center gap-2 rounded-lg bg-accent px-4 py-2 text-sm font-medium text-accent-foreground transition-colors hover:bg-accent/90 disabled:opacity-50"
        >
          <RefreshCw
            className={cn("h-4 w-4", sync.isPending && "animate-spin")}
          />
          {sync.isPending ? "Syncing..." : "Sync CVEs"}
        </button>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-3 border-b border-border px-6 py-3">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <input
            type="text"
            placeholder="Search CVE ID, description, CWE..."
            value={searchText}
            onChange={(e) => setSearchText(e.target.value)}
            className="w-full rounded-lg border border-border bg-card py-2 pl-9 pr-3 text-sm text-card-foreground placeholder:text-muted-foreground focus:border-accent focus:outline-none"
          />
          {searchText && (
            <button
              onClick={() => setSearchText("")}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-card-foreground"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>

        <FilterDropdown
          label="Severity"
          value={filters.severity}
          options={SEVERITIES.map((s) => ({ value: s, label: s }))}
          onChange={(v) => updateFilter("severity", v)}
        />
        <FilterDropdown
          label="Language"
          value={filters.language}
          options={LANGUAGES.map((l) => ({ value: l, label: l }))}
          onChange={(v) => updateFilter("language", v)}
        />
        <label className="flex items-center gap-2 text-sm text-muted-foreground">
          <input
            type="checkbox"
            checked={filters.has_code ?? false}
            onChange={(e) => updateFilter("has_code", e.target.checked || undefined)}
            className="rounded border-border"
          />
          Has code
        </label>
      </div>

      {/* Content */}
      <div className="flex flex-1 overflow-hidden">
        {/* CVE List */}
        <div
          className={cn(
            "flex-1 overflow-auto border-r border-border",
            selectedCVE && "max-w-md"
          )}
        >
          {isLoading ? (
            <div className="flex items-center justify-center p-12">
              <RefreshCw className="h-6 w-6 animate-spin text-muted-foreground" />
            </div>
          ) : !filteredCVEs?.length ? (
            <div className="flex flex-col items-center justify-center p-12 text-center">
              <Database className="mb-4 h-12 w-12 text-muted-foreground" />
              <p className="text-muted-foreground">
                No CVEs found. Try adjusting your filters or sync new data.
              </p>
            </div>
          ) : (
            <div className="divide-y divide-border">
              {filteredCVEs.map((cve) => (
                <CVERow
                  key={cve.cve_id}
                  cve={cve}
                  selected={selectedCVE?.cve_id === cve.cve_id}
                  onClick={() =>
                    setSelectedCVE(
                      selectedCVE?.cve_id === cve.cve_id ? null : cve
                    )
                  }
                />
              ))}
            </div>
          )}
        </div>

        {/* Detail Panel */}
        {selectedCVE && (
          <CVEDetail
            cve={selectedCVE}
            onClose={() => setSelectedCVE(null)}
          />
        )}
      </div>
    </div>
  );
}

function CVERow({
  cve,
  selected,
  onClick,
}: {
  cve: CVEEntry;
  selected: boolean;
  onClick: () => void;
}) {
  return (
    <button
      onClick={onClick}
      className={cn(
        "flex w-full items-start gap-3 px-6 py-3 text-left transition-colors",
        selected ? "bg-accent/5" : "hover:bg-muted/50"
      )}
    >
      <div className="flex-1 min-w-0">
        <div className="mb-1 flex items-center gap-2">
          <span className="font-mono text-sm font-medium text-card-foreground">
            {cve.cve_id}
          </span>
          <SeverityBadge severity={cve.severity} />
          {cve.has_code && <Code className="h-3.5 w-3.5 text-success" />}
        </div>
        <p className="line-clamp-2 text-xs text-muted-foreground">
          {cve.description}
        </p>
        <div className="mt-1 flex items-center gap-3 text-xs text-muted-foreground">
          {cve.cvss_score != null && <span>CVSS {cve.cvss_score}</span>}
          {cve.language && <span>{cve.language}</span>}
          {cve.cwe_ids.length > 0 && (
            <span>{cve.cwe_ids.slice(0, 2).join(", ")}</span>
          )}
        </div>
      </div>
    </button>
  );
}

function CVEDetail({
  cve,
  onClose,
}: {
  cve: CVEEntry;
  onClose: () => void;
}) {
  return (
    <div className="flex w-full flex-col overflow-auto">
      <div className="flex items-center justify-between border-b border-border px-6 py-3">
        <div className="flex items-center gap-3">
          <span className="font-mono text-lg font-bold text-card-foreground">
            {cve.cve_id}
          </span>
          <SeverityBadge severity={cve.severity} />
        </div>
        <button
          onClick={onClose}
          className="rounded p-1 text-muted-foreground hover:bg-muted hover:text-card-foreground"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <div className="space-y-6 p-6">
        {/* Metadata */}
        <div className="grid grid-cols-2 gap-4 text-sm">
          <MetaField label="CVSS Score" value={cve.cvss_score?.toFixed(1) ?? "N/A"} />
          <MetaField label="Severity" value={cve.severity} />
          <MetaField label="Language" value={cve.language ?? "Unknown"} />
          <MetaField label="Source" value={cve.source} />
          <MetaField
            label="CWE"
            value={cve.cwe_ids.length > 0 ? cve.cwe_ids.join(", ") : "N/A"}
          />
          <MetaField label="Fix Commit" value={cve.fix_commit?.slice(0, 12) ?? "N/A"} />
        </div>

        {/* Description */}
        <div>
          <h3 className="mb-2 text-sm font-semibold text-card-foreground">
            Description
          </h3>
          <p className="text-sm leading-relaxed text-muted-foreground">
            {cve.description}
          </p>
        </div>

        {/* Repo Link */}
        {cve.affected_repo && (
          <div className="flex items-center gap-2 text-sm">
            <ExternalLink className="h-4 w-4 text-muted-foreground" />
            <span className="font-mono text-accent">{cve.affected_repo}</span>
          </div>
        )}

        {/* Code Diff */}
        {(cve.patch_diff || cve.vulnerable_files.length > 0 || cve.patched_files.length > 0) && (
          <div>
            <h3 className="mb-3 text-sm font-semibold text-card-foreground">
              Code
            </h3>
            <CodeDiffViewer
              diff={cve.patch_diff}
              vulnerableCode={cve.vulnerable_files[0]?.content}
              patchedCode={cve.patched_files[0]?.content}
            />
            {cve.vulnerable_files.length > 1 && (
              <p className="mt-2 text-xs text-muted-foreground">
                + {cve.vulnerable_files.length - 1} more file(s)
              </p>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

function MetaField({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="mt-0.5 font-medium text-card-foreground">{value}</dd>
    </div>
  );
}

function FilterDropdown({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value?: string;
  options: Array<{ value: string; label: string }>;
  onChange: (value: string | undefined) => void;
}) {
  return (
    <div className="relative">
      <select
        value={value ?? ""}
        onChange={(e) => onChange(e.target.value || undefined)}
        className="appearance-none rounded-lg border border-border bg-card py-2 pl-3 pr-8 text-sm text-card-foreground focus:border-accent focus:outline-none"
      >
        <option value="">{label}</option>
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
