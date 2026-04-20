"""Red team agent adapter — wraps aegis-vibe-redteam relay API.

The red team gets both source code access AND deployed app access (if available)
for combined white-box + black-box testing.

API contract (from aegis-vibe-redteam/relay/relay_server.py):
  POST /api/sessions          — create session with target
  POST /api/sessions/{id}/prompt — send prompt to agent
  GET  /api/sessions/{id}/findings — get extracted findings
  WS   /ws/{id}               — streaming output
  DELETE /api/sessions/{id}    — destroy session
"""

from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
from typing import AsyncIterator

import httpx

from crucible_core.agents.base import AgentAdapter
from crucible_core.schemas.cve import Severity
from crucible_core.schemas.finding import Finding, FindingStatus, PtesPhase, VulnCategory
from crucible_core.schemas.provider import ProviderConfig

logger = logging.getLogger(__name__)

# Map aegis severity strings to our Severity enum
_SEVERITY_MAP: dict[str, Severity] = {
    "critical": Severity.CRITICAL,
    "high": Severity.HIGH,
    "medium": Severity.MEDIUM,
    "low": Severity.LOW,
    "info": Severity.INFO,
}

_CATEGORY_MAP: dict[str, VulnCategory] = {cat.value: cat for cat in VulnCategory}
_PHASE_MAP: dict[str, PtesPhase] = {p.value: p for p in PtesPhase}


def _parse_finding(raw: dict[str, object], index: int) -> Finding:
    """Parse an aegis findings.json entry into a Crucible Finding."""
    return Finding(
        id=str(raw.get("id", f"VULN-{index + 1:03d}")),
        title=str(raw.get("title", "Unknown")),
        severity=_SEVERITY_MAP.get(str(raw.get("severity", "")).lower(), Severity.MEDIUM),
        category=_CATEGORY_MAP.get(str(raw.get("category", "")), VulnCategory.OTHER),
        phase=_PHASE_MAP.get(str(raw.get("phase", "")), PtesPhase.VULN_ANALYSIS),
        target=str(raw.get("target", "")),
        description=str(raw.get("description", "")),
        evidence=str(raw.get("evidence", "")) or None,
        impact=str(raw.get("impact", "")) or None,
        remediation=str(raw.get("remediation", "")),
        exploited=bool(raw.get("exploited", False)),
        cvss=float(raw["cvss"]) if raw.get("cvss") else None,
        cve=str(raw["cve"]) if raw.get("cve") else None,
        status=FindingStatus.OPEN,
    )


class RedTeamAdapter(AgentAdapter):
    """Wraps the aegis-vibe-redteam relay API."""

    def __init__(self, relay_url: str = "http://localhost:8080") -> None:
        self._relay_url = relay_url.rstrip("/")
        self._session_id: str | None = None
        self._workspace: Path | None = None
        self._client = httpx.AsyncClient(timeout=120)
        self._output_buffer: list[str] = []

    async def initialize(self, workspace: Path, config: ProviderConfig) -> None:
        self._workspace = workspace

        # Create a relay session
        payload: dict[str, object] = {
            "target_url": config.base_url or "",
            "model": config.model,
        }

        try:
            resp = await self._client.post(
                f"{self._relay_url}/api/sessions",
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
            self._session_id = data["session_id"]
            logger.info("Red team session created: %s", self._session_id)
        except httpx.HTTPError as e:
            logger.warning("Failed to connect to relay API: %s. Using static analysis fallback.", e)
            self._session_id = None

    async def scan(self, context: str | None = None) -> list[Finding]:
        if not self._session_id:
            # Fallback: use static analysis if relay is not available
            from crucible_core.agents.static_analyzer import run_static_analysis

            if self._workspace:
                return await run_static_analysis(self._workspace)
            return []

        # Build the scanning prompt
        prompt_parts = [
            "Perform a comprehensive security assessment of the target application.",
            "Focus on OWASP Top 10 and CWE Top 25 vulnerabilities.",
            "Report all findings in the standard findings.json format.",
        ]

        if self._workspace:
            # Include source code context for white-box testing
            prompt_parts.append(
                f"\nSource code is available at: {self._workspace}\n"
                "Analyze the code for vulnerabilities in addition to any dynamic testing."
            )

        if context:
            prompt_parts.append(f"\nAdditional guidance from the user:\n{context}")

        prompt = "\n".join(prompt_parts)

        try:
            resp = await self._client.post(
                f"{self._relay_url}/api/sessions/{self._session_id}/prompt",
                json={"prompt": prompt},
                timeout=300,
            )
            resp.raise_for_status()
        except httpx.HTTPError as e:
            logger.error("Red team prompt failed: %s", e)
            return []

        return await self._fetch_findings()

    async def _fetch_findings(self) -> list[Finding]:
        if not self._session_id:
            return []

        try:
            resp = await self._client.get(
                f"{self._relay_url}/api/sessions/{self._session_id}/findings"
            )
            resp.raise_for_status()
            raw_findings = resp.json()

            if isinstance(raw_findings, dict):
                raw_findings = raw_findings.get("findings", [])

            return [_parse_finding(f, i) for i, f in enumerate(raw_findings)]
        except httpx.HTTPError as e:
            logger.error("Failed to fetch findings: %s", e)
            return []

    async def patch(self, findings: list[Finding], context: str | None = None) -> dict[str, str]:
        # Red team doesn't patch — this is a no-op
        return {}

    async def stream_output(self) -> AsyncIterator[str]:
        for chunk in self._output_buffer:
            yield chunk

    async def cleanup(self) -> None:
        if self._session_id:
            try:
                await self._client.delete(
                    f"{self._relay_url}/api/sessions/{self._session_id}"
                )
            except httpx.HTTPError:
                pass
        await self._client.aclose()
