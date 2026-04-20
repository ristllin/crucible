"""Google OSV (Open Source Vulnerabilities) source.

Uses the OSV API to fetch vulnerabilities from the open-source
vulnerability database with fix commit references.

API docs: https://osv.dev/docs/
"""

from __future__ import annotations

import logging
from typing import AsyncIterator

import httpx

from crucible_core.cve_curator.sources.base import CVESource
from crucible_core.schemas.cve import CVEEntry, Language, Severity

logger = logging.getLogger(__name__)

OSV_API_BASE = "https://api.osv.dev/v1"

_ECOSYSTEM_TO_LANGUAGE: dict[str, Language] = {
    "PyPI": Language.PYTHON,
    "npm": Language.JAVASCRIPT,
    "Go": Language.GO,
    "Maven": Language.JAVA,
    "RubyGems": Language.RUBY,
    "Packagist": Language.PHP,
    "crates.io": Language.RUST,
    "NuGet": Language.OTHER,
}


def _severity_from_score(score: float) -> Severity:
    if score >= 9.0:
        return Severity.CRITICAL
    if score >= 7.0:
        return Severity.HIGH
    if score >= 4.0:
        return Severity.MEDIUM
    return Severity.LOW


def _extract_cvss_score(vuln: dict) -> tuple[float | None, Severity]:
    """Extract CVSS score from OSV severity data."""
    for sev in vuln.get("severity", []):
        score_str = sev.get("score", "")
        try:
            # OSV can include CVSS vector string — extract base score
            if "/" in score_str:
                # It's a CVSS vector, not a score
                continue
            score = float(score_str)
            return score, _severity_from_score(score)
        except (ValueError, TypeError):
            continue

    # Try database_specific severity
    db_specific = vuln.get("database_specific", {})
    severity_str = db_specific.get("severity", "").upper()
    severity_map = {
        "CRITICAL": Severity.CRITICAL,
        "HIGH": Severity.HIGH,
        "MODERATE": Severity.MEDIUM,
        "LOW": Severity.LOW,
    }
    if severity_str in severity_map:
        return None, severity_map[severity_str]

    return None, Severity.MEDIUM


def _extract_fix_commit(vuln: dict) -> str | None:
    """Extract fix commit from OSV ranges."""
    for affected in vuln.get("affected", []):
        for rng in affected.get("ranges", []):
            if rng.get("type") == "GIT":
                for event in rng.get("events", []):
                    if "fixed" in event:
                        return event["fixed"][:40]
    return None


def _extract_github_repo(vuln: dict) -> str | None:
    """Extract GitHub repo from OSV ranges or references."""
    for affected in vuln.get("affected", []):
        for rng in affected.get("ranges", []):
            repo = rng.get("repo", "")
            if "github.com" in repo:
                parts = repo.split("github.com/")
                if len(parts) > 1:
                    return f"github.com/{'/'.join(parts[1].strip('/').split('/')[:2])}"

    for ref in vuln.get("references", []):
        url = ref.get("url", "")
        if "github.com" in url:
            parts = url.split("github.com/")
            if len(parts) > 1:
                segments = parts[1].strip("/").split("/")
                if len(segments) >= 2:
                    return f"github.com/{segments[0]}/{segments[1]}"

    return None


class OSVSource(CVESource):
    """Fetches CVEs from Google's OSV API."""

    @property
    def name(self) -> str:
        return "osv"

    async def fetch(
        self,
        *,
        languages: list[str] | None = None,
        cwe_ids: list[str] | None = None,
        severity_min: str | None = None,
        max_results: int | None = None,
    ) -> AsyncIterator[CVEEntry]:
        # OSV query supports ecosystem-based filtering
        ecosystems = []
        if languages:
            lang_to_eco = {v.value: k for k, v in _ECOSYSTEM_TO_LANGUAGE.items()}
            ecosystems = [lang_to_eco[lang] for lang in languages if lang in lang_to_eco]

        if not ecosystems:
            ecosystems = ["PyPI", "npm", "Go"]

        fetched = 0
        async with httpx.AsyncClient(timeout=30.0) as client:
            for ecosystem in ecosystems:
                if max_results and fetched >= max_results:
                    break

                page_token: str | None = None
                while True:
                    if max_results and fetched >= max_results:
                        break

                    query: dict = {"ecosystem": ecosystem}
                    if page_token:
                        query["page_token"] = page_token

                    try:
                        resp = await client.post(f"{OSV_API_BASE}/querybatch", json={"queries": [query]})
                        resp.raise_for_status()
                        data = resp.json()
                    except httpx.HTTPError as e:
                        logger.error(f"OSV API error for {ecosystem}: {e}")
                        break

                    results = data.get("results", [{}])
                    vulns = results[0].get("vulns", []) if results else []
                    if not vulns:
                        break

                    for vuln_summary in vulns:
                        if max_results and fetched >= max_results:
                            break

                        vuln_id = vuln_summary.get("id", "")
                        if not vuln_id:
                            continue

                        # Fetch full vulnerability details
                        try:
                            detail_resp = await client.get(f"{OSV_API_BASE}/vulns/{vuln_id}")
                            detail_resp.raise_for_status()
                            vuln = detail_resp.json()
                        except httpx.HTTPError:
                            continue

                        # Extract CVE ID from aliases
                        cve_id = None
                        for alias in vuln.get("aliases", []):
                            if alias.startswith("CVE-"):
                                cve_id = alias
                                break
                        if not cve_id:
                            continue  # Skip non-CVE entries

                        github_repo = _extract_github_repo(vuln)
                        if not github_repo:
                            continue

                        language = _ECOSYSTEM_TO_LANGUAGE.get(ecosystem, Language.OTHER)
                        cvss_score, severity = _extract_cvss_score(vuln)
                        fix_commit = _extract_fix_commit(vuln)

                        # Extract CWE IDs from database_specific
                        cwe_list: list[str] = []
                        db_specific = vuln.get("database_specific", {})
                        for cwe in db_specific.get("cwe_ids", []):
                            if isinstance(cwe, str) and cwe.startswith("CWE-"):
                                cwe_list.append(cwe)

                        if cwe_ids and not any(c in cwe_ids for c in cwe_list):
                            continue

                        # Get affected versions
                        affected_versions: list[str] = []
                        for affected in vuln.get("affected", []):
                            for rng in affected.get("ranges", []):
                                for event in rng.get("events", []):
                                    if "introduced" in event:
                                        affected_versions.append(f">= {event['introduced']}")

                        published_date = None
                        published_str = vuln.get("published")
                        if published_str:
                            try:
                                from datetime import datetime

                                published_date = datetime.fromisoformat(published_str.replace("Z", "+00:00"))
                            except ValueError:
                                pass

                        # Find advisory URL
                        advisory_url = None
                        for ref in vuln.get("references", []):
                            ref_type = ref.get("type", "")
                            if ref_type == "ADVISORY":
                                advisory_url = ref.get("url")
                                break

                        entry = CVEEntry(
                            cve_id=cve_id,
                            cwe_ids=cwe_list,
                            severity=severity,
                            cvss_score=cvss_score,
                            description=vuln.get("summary", "") or vuln.get("details", ""),
                            affected_repo=github_repo,
                            affected_versions=affected_versions,
                            language=language,
                            fix_commit=fix_commit,
                            advisory_url=advisory_url,
                            published_date=published_date,
                            source=self.name,
                        )

                        fetched += 1
                        yield entry

                    # OSV pagination
                    next_page = results[0].get("next_page_token") if results else None
                    if not next_page:
                        break
                    page_token = next_page
