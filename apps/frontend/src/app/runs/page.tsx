"use client";

import Link from "next/link";
import { Play, Plus } from "lucide-react";

export default function RunsPage() {
  return (
    <div className="p-8">
      <div className="mb-8 flex items-center justify-between">
        <h1 className="text-2xl font-bold text-foreground">Adversarial Runs</h1>
        <Link
          href="/runs/new/"
          className="flex items-center gap-2 rounded-lg bg-accent px-4 py-2 text-sm font-medium text-accent-foreground hover:bg-accent/90"
        >
          <Plus className="h-4 w-4" />
          New Run
        </Link>
      </div>

      <div className="flex flex-col items-center justify-center rounded-lg border border-border bg-card p-12 text-center">
        <Play className="mb-4 h-12 w-12 text-muted-foreground" />
        <h2 className="mb-2 text-lg font-semibold text-card-foreground">
          No Runs Yet
        </h2>
        <p className="mb-6 max-w-md text-sm text-muted-foreground">
          Start an adversarial hardening run to pit the red team against the CISO
          agent. Configure iterations, models, severity filters, and more.
        </p>
        <Link
          href="/runs/new/"
          className="flex items-center gap-2 rounded-lg bg-accent px-4 py-2 text-sm font-medium text-accent-foreground hover:bg-accent/90"
        >
          <Plus className="h-4 w-4" />
          Configure Run
        </Link>
      </div>
    </div>
  );
}
