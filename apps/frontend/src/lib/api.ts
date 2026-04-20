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
  health(): Promise<{ status: string; service: string }> {
    return request("/health");
  },
};
