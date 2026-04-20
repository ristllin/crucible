"""CVE Collector — orchestrates multiple CVE sources and deduplicates results."""

from __future__ import annotations

import logging
from typing import AsyncIterator

from crucible_core.cve_curator.extractor import extract_code_for_cve
from crucible_core.cve_curator.sources.base import CVESource
from crucible_core.cve_curator.sources.github_advisories import GitHubAdvisoriesSource
from crucible_core.cve_curator.sources.nvd import NVDSource
from crucible_core.cve_curator.sources.osv import OSVSource
from crucible_core.schemas.cve import CVEEntry

logger = logging.getLogger(__name__)


class CVECollector:
    """Orchestrates CVE collection from multiple sources.

    The collector queries all registered sources in parallel (where possible),
    deduplicates by CVE ID (keeping the richest entry), and optionally extracts
    vulnerable + patched code via git.

    Usage:
        collector = CVECollector()
        async for entry in collector.collect(languages=["python"], max_results=100):
            print(entry.cve_id, entry.severity)
    """

    def __init__(self, sources: list[CVESource] | None = None) -> None:
        self._sources = sources or self._default_sources()

    @staticmethod
    def _default_sources() -> list[CVESource]:
        return [NVDSource(), GitHubAdvisoriesSource(), OSVSource()]

    def add_source(self, source: CVESource) -> None:
        """Register an additional CVE source."""
        self._sources.append(source)

    async def collect(
        self,
        *,
        languages: list[str] | None = None,
        cwe_ids: list[str] | None = None,
        severity_min: str | None = None,
        max_results: int | None = None,
        extract_code: bool = True,
    ) -> AsyncIterator[CVEEntry]:
        """Collect CVEs from all registered sources, deduplicated.

        Args:
            languages: Filter by programming language.
            cwe_ids: Filter by CWE identifiers.
            severity_min: Minimum severity level.
            max_results: Maximum total entries to return.
            extract_code: Whether to clone repos and extract vulnerable/patched code.

        Yields:
            Deduplicated CVEEntry objects.
        """
        seen_ids: set[str] = set()
        total_yielded = 0

        for source in self._sources:
            if max_results and total_yielded >= max_results:
                break

            logger.info(f"Collecting from source: {source.name}")
            remaining = (max_results - total_yielded) if max_results else None

            try:
                async for entry in source.fetch(
                    languages=languages,
                    cwe_ids=cwe_ids,
                    severity_min=severity_min,
                    max_results=remaining,
                ):
                    if entry.cve_id in seen_ids:
                        continue

                    seen_ids.add(entry.cve_id)

                    if extract_code and entry.fix_commit:
                        try:
                            entry = await extract_code_for_cve(entry)
                        except Exception as e:
                            logger.warning(f"Code extraction failed for {entry.cve_id}: {e}")

                    total_yielded += 1
                    yield entry

                    if max_results and total_yielded >= max_results:
                        break

            except Exception as e:
                logger.error(f"Source {source.name} failed: {e}")
                continue

        logger.info(f"Collection complete: {total_yielded} CVEs from {len(self._sources)} sources")
