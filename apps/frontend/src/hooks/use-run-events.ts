"use client";

import { useEffect, useRef, useState, useCallback } from "react";
import { api, type LoopEvent } from "@/lib/api";

export function useRunEvents(runId: string | null) {
  const [events, setEvents] = useState<LoopEvent[]>([]);
  const [connected, setConnected] = useState(false);
  const sourceRef = useRef<EventSource | null>(null);

  useEffect(() => {
    if (!runId) return;

    const url = api.runs.eventsUrl(runId);
    const source = new EventSource(url);
    sourceRef.current = source;

    source.onopen = () => setConnected(true);
    source.onerror = () => setConnected(false);

    const handler = (e: MessageEvent) => {
      try {
        const event: LoopEvent = JSON.parse(e.data);
        setEvents((prev) => [...prev, event]);
      } catch {
        // ignore parse errors
      }
    };

    // Listen for all event types
    const eventTypes = [
      "run_started",
      "run_completed",
      "run_failed",
      "run_cancelled",
      "iteration_started",
      "iteration_completed",
      "red_team_started",
      "red_team_completed",
      "ciso_started",
      "ciso_completed",
      "verification_started",
      "verification_completed",
      "convergence_reached",
      "finding_discovered",
      "finding_patched",
      "finding_verified",
      "finding_regressed",
      "agent_message_sent",
      "agent_message_received",
      "waiting_for_human",
      "human_input_received",
      "human_timeout",
      "scan_progress",
      "patch_proposed",
      "patch_applied",
    ];

    for (const type of eventTypes) {
      source.addEventListener(type, handler);
    }

    // Also listen on generic message
    source.onmessage = handler;

    return () => {
      source.close();
      sourceRef.current = null;
      setConnected(false);
    };
  }, [runId]);

  const clear = useCallback(() => setEvents([]), []);

  return { events, connected, clear };
}
