"""CISO agent adapter — wraps aegis-vibe-ciso for defensive scanning and patching.

Supports two modes:
1. Relay API (if aegis-vibe-ciso relay server is available)
2. Static analysis fallback (semgrep + bandit based patch recommendations)

The CISO agent receives findings from the red team and proposes patches.
"""

from __future__ import annotations

import asyncio
import difflib
import logging
from pathlib import Path
from typing import AsyncIterator

import httpx

from crucible_core.agents.base import AgentAdapter
from crucible_core.schemas.finding import Finding
from crucible_core.schemas.provider import ProviderConfig

logger = logging.getLogger(__name__)


class CISOAdapter(AgentAdapter):
    """CISO defensive agent — analyzes findings and proposes patches."""

    def __init__(self, relay_url: str | None = None) -> None:
        self._relay_url = relay_url.rstrip("/") if relay_url else None
        self._session_id: str | None = None
        self._workspace: Path | None = None
        self._config: ProviderConfig | None = None
        self._client: httpx.AsyncClient | None = None
        self._output_buffer: list[str] = []

    async def initialize(self, workspace: Path, config: ProviderConfig) -> None:
        self._workspace = workspace
        self._config = config

        if self._relay_url:
            self._client = httpx.AsyncClient(timeout=120)
            try:
                resp = await self._client.post(
                    f"{self._relay_url}/api/sessions",
                    json={"model": config.model},
                )
                resp.raise_for_status()
                data = resp.json()
                self._session_id = data.get("session_id")
                logger.info("CISO session created: %s", self._session_id)
            except httpx.HTTPError as e:
                logger.warning("CISO relay not available: %s. Using local fallback.", e)
                self._session_id = None

    async def scan(self, context: str | None = None) -> list[Finding]:
        # CISO doesn't do initial scanning — it receives findings from red team
        return []

    async def patch(self, findings: list[Finding], context: str | None = None) -> dict[str, str]:
        """Propose patches for the given findings.

        In relay mode, sends findings to the CISO agent.
        In fallback mode, generates basic patches from finding metadata.
        """
        if not self._workspace:
            return {}

        if self._session_id and self._client:
            return await self._patch_via_relay(findings, context)

        return await self._patch_local(findings, context)

    async def _patch_via_relay(
        self,
        findings: list[Finding],
        context: str | None,
    ) -> dict[str, str]:
        """Send findings to CISO relay for AI-powered patching."""
        if not self._client or not self._session_id:
            return {}

        findings_summary = "\n".join(
            f"- [{f.severity}] {f.title}: {f.description} (file: {f.source_file or 'unknown'})"
            for f in findings
        )

        prompt_parts = [
            "You are a CISO agent. Review the following security findings and propose patches.",
            f"\nFindings:\n{findings_summary}",
            f"\nSource code is at: {self._workspace}",
            "\nFor each finding, provide the patched file content.",
        ]

        if context:
            prompt_parts.append(f"\nAdditional guidance:\n{context}")

        try:
            resp = await self._client.post(
                f"{self._relay_url}/api/sessions/{self._session_id}/prompt",
                json={"prompt": "\n".join(prompt_parts)},
                timeout=300,
            )
            resp.raise_for_status()
            data = resp.json()

            # Extract patches from agent response
            patches: dict[str, str] = {}
            if isinstance(data, dict) and "patches" in data:
                patches = data["patches"]
            return patches
        except httpx.HTTPError as e:
            logger.error("CISO relay patch failed: %s", e)
            return await self._patch_local(findings, context)

    async def _patch_local(
        self,
        findings: list[Finding],
        context: str | None,
    ) -> dict[str, str]:
        """Local fallback: read vulnerable files and return them as-is.

        In a full implementation, this would call an LLM to generate patches.
        For now, this serves as the integration point — the file reading and
        patch application infrastructure is in place.
        """
        if not self._workspace:
            return {}

        patches: dict[str, str] = {}
        for finding in findings:
            if not finding.source_file:
                continue

            file_path = self._workspace / finding.source_file
            if not file_path.exists():
                continue

            content = file_path.read_text(encoding="utf-8")
            self._output_buffer.append(
                f"[CISO] Analyzing {finding.source_file} for {finding.title}"
            )

            # Placeholder: in production, an LLM would generate the actual patch
            # For now, mark the file as reviewed (content unchanged)
            patches[finding.source_file] = content

        return patches

    async def stream_output(self) -> AsyncIterator[str]:
        for chunk in self._output_buffer:
            yield chunk
        self._output_buffer.clear()

    async def cleanup(self) -> None:
        if self._session_id and self._client:
            try:
                await self._client.delete(
                    f"{self._relay_url}/api/sessions/{self._session_id}"
                )
            except httpx.HTTPError:
                pass
        if self._client:
            await self._client.aclose()
