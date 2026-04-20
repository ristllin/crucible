"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api, type CVEQueryParams } from "@/lib/api";

export function useCVEList(params?: CVEQueryParams) {
  return useQuery({
    queryKey: ["cves", params],
    queryFn: () => api.cves.list(params),
  });
}

export function useCVE(cveId: string) {
  return useQuery({
    queryKey: ["cves", cveId],
    queryFn: () => api.cves.get(cveId),
    enabled: !!cveId,
  });
}

export function useCVEStats() {
  return useQuery({
    queryKey: ["cve-stats"],
    queryFn: () => api.cves.stats(),
  });
}

export function useCVESync() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => api.cves.sync(),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["cves"] });
      queryClient.invalidateQueries({ queryKey: ["cve-stats"] });
    },
  });
}
