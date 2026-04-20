"""NVD (National Vulnerability Database) API v2 source.

Fetches CVEs from NIST's NVD API, filtering by CWE, severity, and
cross-referencing with GitHub repos for code extraction.

API docs: https://nvd.nist.gov/developers/vulnerabilities
"""

from __future__ import annotations

import logging
from typing import AsyncIterator

import httpx

from crucible_core.cve_curator.sources.base import CVESource
from crucible_core.schemas.cve import CVEEntry, Language, Severity

logger = logging.getLogger(__name__)

NVD_API_BASE = "https://services.nvd.nist.gov/rest/json/cves/2.0"

# Map NVD severity strings to our enum
_SEVERITY_MAP = {
    "CRITICAL": Severity.CRITICAL,
    "HIGH": Severity.HIGH,
    "MEDIUM": Severity.MEDIUM,
    "LOW": Severity.LOW,
}

# Heuristic: map GitHub repo languages to our Language enum
_LANG_KEYWORDS: dict[str, Language] = {
    "python": Language.PYTHON,
    "django": Language.PYTHON,
    "flask": Language.PYTHON,
    "fastapi": Language.PYTHON,
    "javascript": Language.JAVASCRIPT,
    "node": Language.JAVASCRIPT,
    "express": Language.JAVASCRIPT,
    "typescript": Language.TYPESCRIPT,
    "angular": Language.TYPESCRIPT,
    "go": Language.GO,
    "golang": Language.GO,
    "java": Language.JAVA,
    "spring": Language.JAVA,
    "ruby": Language.RUBY,
    "rails": Language.RUBY,
    "php": Language.PHP,
    "laravel": Language.PHP,
    "rust": Language.RUST,
}


def _extract_github_repo(references: list[dict]) -> str | None:
    """Extract a GitHub repo URL from NVD reference data."""
    for ref in references:
        url = ref.get("url", "")
        if "github.com" in url:
            parts = url.split("github.com/")
            if len(parts) > 1:
                repo_path = parts[1].strip("/")
                segments = repo_path.split("/")
                if len(segments) >= 2:
                    return f"github.com/{segments[0]}/{segments[1]}"
    return None


def _extract_fix_commit(references: list[dict]) -> str | None:
    """Extract a fix commit hash from NVD references."""
    for ref in references:
        url = ref.get("url", "")
        if "github.com" in url and "/commit/" in url:
            return url.split("/commit/")[-1].split("?")[0].split("#")[0][:40]
    return None


def _guess_language(description: str, references: list[dict]) -> Language:
    """Guess the programming language from description and references."""
    text = description.lower()
    for ref in references:
        text += " " + ref.get("url", "").lower()
    for keyword, lang in _LANG_KEYWORDS.items():
        if keyword in text:
            return lang
    return Language.OTHER


def _extract_cvss(metrics: dict) -> tuple[float | None, Severity]:
    """Extract CVSS score and severity from NVD metrics."""
    for version_key in ["cvssMetricV31", "cvssMetricV30", "cvssMetricV2"]:
        metric_list = metrics.get(version_key, [])
        if metric_list:
            cvss_data = metric_list[0].get("cvssData", {})
            score = cvss_data.get("baseScore")
            severity_str = cvss_data.get("baseSeverity", "").upper()
            severity = _SEVERITY_MAP.get(severity_str, Severity.MEDIUM)
            return score, severity
    return None, Severity.MEDIUM


class NVDSource(CVESource):
    """Fetches CVEs from the NIST NVD API v2."""

    def __init__(self, api_key: str | None = None) -> None:
        self._api_key = api_key

    @property
    def name(self) -> str:
        return "nvd"

    async def fetch(
        self,
        *,
        languages: list[str] | None = None,
        cwe_ids: list[str] | None = None,
        severity_min: str | None = None,
        max_results: int | None = None,
    ) -> AsyncIterator[CVEEntry]:
        headers: dict[str, str] = {}
        if self._api_key:
            headers["apiKey"] = self._api_key

        params: dict[str, str | int] = {
            "resultsPerPage": min(max_results or 100, 100),
            "startIndex": 0,
        }

        if cwe_ids:
            # NVD only supports filtering by one CWE at a time
            params["cweId"] = cwe_ids[0]

        if severity_min:
            params["cvssV3Severity"] = severity_min.upper()

        fetched = 0
        async with httpx.AsyncClient(timeout=30.0) as client:
            while True:
                if max_results and fetched >= max_results:
                    break

                try:
                    resp = await client.get(NVD_API_BASE, params=params, headers=headers)
                    resp.raise_for_status()
                    data = resp.json()
                except httpx.HTTPError as e:
                    logger.error(f"NVD API error: {e}")
                    break

                vulnerabilities = data.get("vulnerabilities", [])
                if not vulnerabilities:
                    break

                for item in vulnerabilities:
                    if max_results and fetched >= max_results:
                        break

                    cve_data = item.get("cve", {})
                    cve_id = cve_data.get("id", "")
                    if not cve_id:
                        continue

                    descriptions = cve_data.get("descriptions", [])
                    description = ""
                    for d in descriptions:
                        if d.get("lang") == "en":
                            description = d.get("value", "")
                            break

                    references = cve_data.get("references", [])
                    github_repo = _extract_github_repo(references)
                    if not github_repo:
                        continue  # Skip CVEs without GitHub references

                    language = _guess_language(description, references)
                    if languages and language.value not in languages:
                        continue

                    metrics = cve_data.get("metrics", {})
                    cvss_score, severity = _extract_cvss(metrics)

                    # Extract CWE IDs
                    cwe_list: list[str] = []
                    for weakness in cve_data.get("weaknesses", []):
                        for wd in weakness.get("description", []):
                            val = wd.get("value", "")
                            if val.startswith("CWE-"):
                                cwe_list.append(val)

                    fix_commit = _extract_fix_commit(references)

                    # Find advisory URL
                    advisory_url = None
                    for ref in references:
                        tags = ref.get("tags", [])
                        if "Vendor Advisory" in tags or "Third Party Advisory" in tags:
                            advisory_url = ref.get("url")
                            break

                    published = cve_data.get("published")
                    published_date = None
                    if published:
                        try:
                            from datetime import datetime

                            published_date = datetime.fromisoformat(published.replace("Z", "+00:00"))
                        except ValueError:
                            pass

                    entry = CVEEntry(
                        cve_id=cve_id,
                        cwe_ids=cwe_list,
                        severity=severity,
                        cvss_score=cvss_score,
                        description=description,
                        affected_repo=github_repo,
                        language=language,
                        fix_commit=fix_commit,
                        advisory_url=advisory_url,
                        published_date=published_date,
                        source=self.name,
                    )

                    fetched += 1
                    yield entry

                total_results = data.get("totalResults", 0)
                params["startIndex"] = int(params["startIndex"]) + len(vulnerabilities)
                if params["startIndex"] >= total_results:
                    break
