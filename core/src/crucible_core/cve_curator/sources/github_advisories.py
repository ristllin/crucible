"""GitHub Security Advisories source.

Uses the GitHub GraphQL API to fetch security advisories with
fix commit references for code extraction.

API docs: https://docs.github.com/en/graphql/reference/objects#securityadvisory
"""

from __future__ import annotations

import logging
import os
from typing import AsyncIterator

import httpx

from crucible_core.schemas.cve import CVEEntry, Language, Severity
from crucible_core.cve_curator.sources.base import CVESource

logger = logging.getLogger(__name__)

GITHUB_GRAPHQL_URL = "https://api.github.com/graphql"

_ECOSYSTEM_TO_LANGUAGE: dict[str, Language] = {
    "PIP": Language.PYTHON,
    "NPM": Language.JAVASCRIPT,
    "GO": Language.GO,
    "MAVEN": Language.JAVA,
    "RUBYGEMS": Language.RUBY,
    "COMPOSER": Language.PHP,
    "CRATES_IO": Language.RUST,
    "NUGET": Language.OTHER,
}

_SEVERITY_MAP = {
    "CRITICAL": Severity.CRITICAL,
    "HIGH": Severity.HIGH,
    "MODERATE": Severity.MEDIUM,
    "LOW": Severity.LOW,
}

ADVISORIES_QUERY = """
query($first: Int!, $after: String, $ecosystem: SecurityAdvisoryEcosystem) {
  securityAdvisories(
    first: $first,
    after: $after,
    orderBy: {field: PUBLISHED_AT, direction: DESC},
    classifications: [GENERAL, MALWARE]
  ) {
    pageInfo {
      hasNextPage
      endCursor
    }
    nodes {
      ghsaId
      summary
      description
      severity
      publishedAt
      identifiers {
        type
        value
      }
      cwes(first: 10) {
        nodes {
          cweId
        }
      }
      vulnerabilities(first: 5, ecosystem: $ecosystem) {
        nodes {
          package {
            name
            ecosystem
          }
          vulnerableVersionRange
          firstPatchedVersion {
            identifier
          }
        }
      }
      references {
        url
      }
    }
  }
}
"""


def _extract_cve_id(identifiers: list[dict]) -> str | None:
    """Extract the CVE ID from advisory identifiers."""
    for ident in identifiers:
        if ident.get("type") == "CVE":
            return ident.get("value")
    return None


def _extract_github_repo(references: list[dict]) -> str | None:
    """Extract a GitHub repo URL from advisory references."""
    for ref in references:
        url = ref.get("url", "")
        if "github.com" in url and "/advisory" not in url.lower():
            parts = url.split("github.com/")
            if len(parts) > 1:
                repo_path = parts[1].strip("/")
                segments = repo_path.split("/")
                if len(segments) >= 2:
                    return f"github.com/{segments[0]}/{segments[1]}"
    return None


def _extract_fix_commit(references: list[dict]) -> str | None:
    """Extract a fix commit hash from advisory references."""
    for ref in references:
        url = ref.get("url", "")
        if "github.com" in url and "/commit/" in url:
            return url.split("/commit/")[-1].split("?")[0].split("#")[0][:40]
    return None


class GitHubAdvisoriesSource(CVESource):
    """Fetches CVEs from GitHub Security Advisories via GraphQL."""

    def __init__(self, token: str | None = None) -> None:
        self._token = token or os.environ.get("GITHUB_TOKEN", "")

    @property
    def name(self) -> str:
        return "github"

    async def fetch(
        self,
        *,
        languages: list[str] | None = None,
        cwe_ids: list[str] | None = None,
        severity_min: str | None = None,
        max_results: int | None = None,
    ) -> AsyncIterator[CVEEntry]:
        if not self._token:
            logger.warning("No GITHUB_TOKEN set — skipping GitHub Advisories source")
            return

        # Map language filter to GitHub ecosystem
        ecosystem = None
        if languages and len(languages) == 1:
            lang_to_eco = {v.value: k for k, v in _ECOSYSTEM_TO_LANGUAGE.items()}
            ecosystem = lang_to_eco.get(languages[0])

        headers = {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
        }

        after: str | None = None
        fetched = 0
        page_size = min(max_results or 50, 50)

        async with httpx.AsyncClient(timeout=30.0) as client:
            while True:
                if max_results and fetched >= max_results:
                    break

                variables: dict = {"first": page_size}
                if after:
                    variables["after"] = after
                if ecosystem:
                    variables["ecosystem"] = ecosystem

                try:
                    resp = await client.post(
                        GITHUB_GRAPHQL_URL,
                        headers=headers,
                        json={"query": ADVISORIES_QUERY, "variables": variables},
                    )
                    resp.raise_for_status()
                    data = resp.json()
                except httpx.HTTPError as e:
                    logger.error(f"GitHub GraphQL error: {e}")
                    break

                if "errors" in data:
                    logger.error(f"GitHub GraphQL errors: {data['errors']}")
                    break

                advisories = data.get("data", {}).get("securityAdvisories", {})
                nodes = advisories.get("nodes", [])
                page_info = advisories.get("pageInfo", {})

                for node in nodes:
                    if max_results and fetched >= max_results:
                        break

                    cve_id = _extract_cve_id(node.get("identifiers", []))
                    if not cve_id:
                        continue

                    references = node.get("references", [])
                    github_repo = _extract_github_repo(references)
                    if not github_repo:
                        continue

                    # Determine language from vulnerability ecosystem
                    vulns = node.get("vulnerabilities", {}).get("nodes", [])
                    language = Language.OTHER
                    affected_versions: list[str] = []
                    for vuln in vulns:
                        pkg = vuln.get("package", {})
                        eco = pkg.get("ecosystem", "")
                        if eco in _ECOSYSTEM_TO_LANGUAGE:
                            language = _ECOSYSTEM_TO_LANGUAGE[eco]
                        version_range = vuln.get("vulnerableVersionRange", "")
                        if version_range:
                            affected_versions.append(version_range)

                    if languages and language.value not in languages:
                        continue

                    severity_str = node.get("severity", "MODERATE")
                    severity = _SEVERITY_MAP.get(severity_str, Severity.MEDIUM)

                    cwe_list = [cwe["cweId"] for cwe in node.get("cwes", {}).get("nodes", [])]
                    if cwe_ids and not any(c in cwe_ids for c in cwe_list):
                        continue

                    fix_commit = _extract_fix_commit(references)

                    published_date = None
                    published_str = node.get("publishedAt")
                    if published_str:
                        try:
                            from datetime import datetime

                            published_date = datetime.fromisoformat(published_str.replace("Z", "+00:00"))
                        except ValueError:
                            pass

                    entry = CVEEntry(
                        cve_id=cve_id,
                        cwe_ids=cwe_list,
                        severity=severity,
                        description=node.get("summary", "") or node.get("description", ""),
                        affected_repo=github_repo,
                        affected_versions=affected_versions,
                        language=language,
                        fix_commit=fix_commit,
                        advisory_url=f"https://github.com/advisories/{node.get('ghsaId', '')}",
                        published_date=published_date,
                        source=self.name,
                    )

                    fetched += 1
                    yield entry

                if not page_info.get("hasNextPage"):
                    break
                after = page_info.get("endCursor")
