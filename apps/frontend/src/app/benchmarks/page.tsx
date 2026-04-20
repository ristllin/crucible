"use client";

import { BarChart3 } from "lucide-react";

export default function BenchmarksPage() {
  return (
    <div className="p-8">
      <h1 className="mb-8 text-2xl font-bold text-foreground">Benchmarks</h1>

      <div className="flex flex-col items-center justify-center rounded-lg border border-border bg-card p-12 text-center">
        <BarChart3 className="mb-4 h-12 w-12 text-muted-foreground" />
        <h2 className="mb-2 text-lg font-semibold text-card-foreground">
          Benchmark Runner
        </h2>
        <p className="max-w-md text-sm text-muted-foreground">
          Run detection and patching accuracy tests against the CVE dataset.
          Compare model performance with scored results and coverage heatmaps.
        </p>
        <p className="mt-4 text-xs text-muted-foreground">
          Coming in Phase 2
        </p>
      </div>
    </div>
  );
}
