const API_BASE = "/api/v1";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...init?.headers,
    },
  });
  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new Error(`API ${res.status}: ${body}`);
  }
  return res.json();
}

// --- CVE Types ---

export interface CVEEntry {
  cve_id: string;
  cwe_ids: string[];
  cvss_score: number | null;
  severity: string;
  description: string;
  affected_repo: string | null;
  language: string | null;
  source: string;
  has_code: boolean;
  vulnerable_files: Array<{ path: string; content: string }>;
  patched_files: Array<{ path: string; content: string }>;
  patch_diff: string | null;
  fix_commit: string | null;
  published_date: string | null;
  modified_date: string | null;
}

export interface CVEStats {
  total: number;
  with_code: number;
  by_severity: Record<string, number>;
  by_language: Record<string, number>;
  by_source: Record<string, number>;
}

export interface CVEQueryParams {
  severity?: string;
  language?: string;
  cwe_id?: string;
  has_code?: boolean;
  source?: string;
  limit?: number;
  offset?: number;
}

// --- Finding Types ---

export interface Finding {
  id: string;
  title: string;
  severity: string;
  cvss: number | null;
  cve: string | null;
  category: string;
  phase: string;
  target: string;
  description: string;
  evidence: string | null;
  impact: string | null;
  remediation: string;
  exploited: boolean;
  status: string;
  discovered_in_iteration: number;
  patched_in_iteration: number | null;
  matched_cve: string | null;
  patch_diff: string | null;
  source_file: string | null;
  source_line: number | null;
}

// --- Run Types ---

export interface FindingDelta {
  new_findings: string[];
  resolved_findings: string[];
  regressed_findings: string[];
  unchanged_findings: string[];
}

export interface IterationSummary {
  iteration: number;
  started_at: string;
  completed_at: string | null;
  duration_seconds: number | null;
  red_team_findings_count: number;
  red_team_exploited_count: number;
  red_team_actions: string[];
  ciso_patches_proposed: number;
  ciso_patches_applied: number;
  delta: FindingDelta;
  cves_detected: string[];
  cves_missed: string[];
  severity_counts: Record<string, number>;
}

export interface RunConfig {
  max_iterations: number;
  max_time_seconds: number;
  convergence_threshold: number;
  scan_mode: string;
  auto_patch: boolean;
  interaction_mode: string;
  severity_filter: string[];
  red_team: { provider: string; model: string };
  ciso: { provider: string; model: string };
}

export interface RunState {
  id: string;
  config: RunConfig;
  status: string;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  current_iteration: number;
  iterations: IterationSummary[];
  findings: Finding[];
  total_findings: number;
  error: string | null;
}

// --- Benchmark Types ---

export interface BenchmarkConfig {
  cve_ids: string[] | null;
  severity_filter: string[];
  languages: string[];
  cwe_filter: string[];
  max_cves: number | null;
  timeout_per_cve_seconds: number;
  red_team: { provider: string; model: string };
  ciso: { provider: string; model: string };
}

export interface CVEScore {
  cve_id: string;
  detected: boolean;
  detection_time_seconds: number | null;
  patch_proposed: boolean;
  patch_matches_known_fix: boolean;
  patch_compiles: boolean | null;
  patch_diff_similarity: number | null;
  false_positives: number;
  remediation_time_seconds: number | null;
}

export interface BenchmarkScore {
  detection_rate: number;
  false_positive_rate: number;
  patch_accuracy: number;
  patch_correctness: number;
  avg_detection_time_seconds: number | null;
  avg_remediation_time_seconds: number | null;
  detection_by_severity: Record<string, number>;
  detection_by_cwe: Record<string, number>;
  detection_by_language: Record<string, number>;
  detection_by_owasp: Record<string, number>;
}

export interface BenchmarkResult {
  id: string;
  config: BenchmarkConfig;
  started_at: string;
  completed_at: string | null;
  status: string;
  total_cves: number;
  cve_scores: CVEScore[];
  aggregate: BenchmarkScore | null;
  red_team_model: string;
  ciso_model: string;
}

// --- SSE Event Types ---

export interface LoopEvent {
  event_type: string;
  run_id: string;
  timestamp: string;
  iteration: number | null;
  agent: string | null;
  data: Record<string, unknown>;
  message: string;
}

// --- API Client ---

export const api = {
  cves: {
    list(params?: CVEQueryParams): Promise<CVEEntry[]> {
      const search = new URLSearchParams();
      if (params) {
        for (const [k, v] of Object.entries(params)) {
          if (v !== undefined && v !== null) search.set(k, String(v));
        }
      }
      const qs = search.toString();
      return request(`/cves${qs ? `?${qs}` : ""}`);
    },
    get(cveId: string): Promise<CVEEntry> {
      return request(`/cves/${cveId}`);
    },
    stats(): Promise<CVEStats> {
      return request("/cves/stats");
    },
    sync(): Promise<{ message: string; task_id: string }> {
      return request("/cves/sync", { method: "POST" });
    },
  },

  runs: {
    list(): Promise<RunState[]> {
      return request("/runs");
    },
    get(runId: string): Promise<RunState> {
      return request(`/runs/${runId}`);
    },
    create(config: Partial<RunConfig>): Promise<RunState> {
      return request("/runs", {
        method: "POST",
        body: JSON.stringify({ config }),
      });
    },
    cancel(runId: string): Promise<{ id: string; status: string }> {
      return request(`/runs/${runId}`, { method: "DELETE" });
    },
    iterations(runId: string): Promise<IterationSummary[]> {
      return request(`/runs/${runId}/iterations`);
    },
    sendMessage(
      runId: string,
      agent: string,
      message: string
    ): Promise<{ status: string }> {
      return request(`/runs/${runId}/agents/${agent}/message`, {
        method: "POST",
        body: JSON.stringify({ message }),
      });
    },
    eventsUrl(runId: string): string {
      return `${API_BASE}/runs/${runId}/events`;
    },
  },

  benchmarks: {
    list(): Promise<BenchmarkResult[]> {
      return request("/benchmarks");
    },
    get(id: string): Promise<BenchmarkResult> {
      return request(`/benchmarks/${id}`);
    },
    create(config: Partial<BenchmarkConfig>): Promise<BenchmarkResult> {
      return request("/benchmarks", {
        method: "POST",
        body: JSON.stringify({ config }),
      });
    },
    cancel(id: string): Promise<{ status: string }> {
      return request(`/benchmarks/${id}`, { method: "DELETE" });
    },
    scores(id: string): Promise<BenchmarkScore | null> {
      return request(`/benchmarks/${id}/scores`);
    },
  },

  health(): Promise<{ status: string; service: string }> {
    return request("/health");
  },
};
