"""Abstract base class for CVE data sources."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import AsyncIterator

from crucible_core.schemas.cve import CVEEntry


class CVESource(ABC):
    """Plugin interface for CVE data sources.

    Implement this to add new vulnerability databases. The collector
    orchestrates multiple sources and deduplicates by CVE ID.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique identifier for this source (e.g. 'nvd', 'github', 'osv')."""
        ...

    @abstractmethod
    async def fetch(
        self,
        *,
        languages: list[str] | None = None,
        cwe_ids: list[str] | None = None,
        severity_min: str | None = None,
        max_results: int | None = None,
    ) -> AsyncIterator[CVEEntry]:
        """Fetch CVE entries from this source.

        Args:
            languages: Filter by programming language.
            cwe_ids: Filter by CWE identifiers.
            severity_min: Minimum severity level (CRITICAL, HIGH, MEDIUM, LOW).
            max_results: Maximum number of entries to return.

        Yields:
            CVEEntry objects with metadata populated. Vulnerable/patched files
            may be empty — the extractor fills those in separately.
        """
        ...
        yield  # pragma: no cover
