"use client";

import { Clock } from "lucide-react";

export default function HistoryPage() {
  return (
    <div className="p-8">
      <h1 className="mb-8 text-2xl font-bold text-foreground">Run History</h1>

      <div className="flex flex-col items-center justify-center rounded-lg border border-border bg-card p-12 text-center">
        <Clock className="mb-4 h-12 w-12 text-muted-foreground" />
        <h2 className="mb-2 text-lg font-semibold text-card-foreground">
          Run History & Comparison
        </h2>
        <p className="max-w-md text-sm text-muted-foreground">
          View past adversarial runs and compare metrics across runs and models.
          Overlay detection rates, patch accuracy, and coverage over time.
        </p>
        <p className="mt-4 text-xs text-muted-foreground">
          Coming in Phase 4
        </p>
      </div>
    </div>
  );
}
