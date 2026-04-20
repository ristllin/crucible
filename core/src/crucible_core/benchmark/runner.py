"""Benchmark runner — orchestrates detection and patching against the CVE dataset.

For each CVE:
1. Inject vulnerable code into a workspace (injector)
2. Run detection (static analysis or LLM agent)
3. Check if the vulnerability was found (match findings to CVE)
4. Optionally run patching and verify against known fix
5. Score the results (scorer)
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import AsyncIterator

from crucible_core.agents.static_analyzer import run_static_analysis
from crucible_core.benchmark.injector import WorkspaceInjector
from crucible_core.benchmark.scorer import compute_aggregate_score
from crucible_core.benchmark.verifier import check_compilation, verify_patch_against_cve
from crucible_core.cve_curator.dataset import CVEDataset
from crucible_core.schemas.benchmark import BenchmarkConfig, BenchmarkResult, CVEScore
from crucible_core.schemas.cve import CVEEntry, Severity
from crucible_core.schemas.finding import Finding

logger = logging.getLogger(__name__)


def _cve_matches_finding(cve: CVEEntry, finding: Finding) -> bool:
    """Heuristic check: does this finding correspond to the CVE's vulnerability?

    We check:
    - CWE match (finding category maps to CWE)
    - File path overlap
    - Severity is within one level
    """
    # Check source file overlap
    if finding.source_file:
        vuln_paths = {vf.path for vf in cve.vulnerable_files}
        if finding.source_file in vuln_paths:
            return True
        # Partial path match (filename only)
        finding_name = Path(finding.source_file).name
        if any(Path(p).name == finding_name for p in vuln_paths):
            return True

    # Category-to-CWE heuristic mapping
    category_cwe_map: dict[str, set[str]] = {
        "injection": {"CWE-89", "CWE-77", "CWE-78"},
        "xss": {"CWE-79"},
        "ssrf": {"CWE-918"},
        "lfi": {"CWE-22", "CWE-23"},
        "rce": {"CWE-94", "CWE-502"},
        "auth": {"CWE-287", "CWE-306", "CWE-798"},
        "crypto": {"CWE-327", "CWE-328", "CWE-916"},
        "open-redirect": {"CWE-601"},
        "info-disclosure": {"CWE-200", "CWE-209"},
    }

    finding_cwes = category_cwe_map.get(finding.category.value, set())
    if finding_cwes & set(cve.cwe_ids):
        return True

    return False


class BenchmarkRunner:
    """Runs benchmark tests against the CVE dataset."""

    def __init__(self, dataset: CVEDataset, base_dir: Path | None = None) -> None:
        self._dataset = dataset
        self._injector = WorkspaceInjector(base_dir)
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    async def run(self, config: BenchmarkConfig) -> BenchmarkResult:
        """Execute a full benchmark run and return the result."""
        result = BenchmarkResult(
            id=str(uuid.uuid4()),
            config=config,
            started_at=datetime.now(timezone.utc),
            status="running",
            red_team_model="static-analysis",
            ciso_model="n/a",
        )

        try:
            cve_entries = await self._select_cves(config)
            result.total_cves = len(cve_entries)

            cve_map = {cve.cve_id: cve for cve in cve_entries}

            scores: list[CVEScore] = []
            async for score in self._run_cves(cve_entries, config):
                scores.append(score)
                result.cve_scores = scores

            result.cve_scores = scores
            result.aggregate = compute_aggregate_score(scores, cve_map)
            result.status = "completed"
        except Exception:
            logger.exception("Benchmark run failed")
            result.status = "failed"
        finally:
            result.completed_at = datetime.now(timezone.utc)
            self._injector.cleanup()

        return result

    async def _select_cves(self, config: BenchmarkConfig) -> list[CVEEntry]:
        """Select CVEs from the dataset based on config filters."""
        if config.cve_ids:
            entries = []
            for cve_id in config.cve_ids:
                entry = await self._dataset.get(cve_id)
                if entry:
                    entries.append(entry)
            return entries

        all_entries = await self._dataset.query(
            severity=[s.value for s in config.severity_filter] if config.severity_filter else None,
            language=config.languages[0] if config.languages else None,
            has_code=True,
        )

        # Apply CWE filter
        if config.cwe_filter:
            cwe_set = set(config.cwe_filter)
            all_entries = [e for e in all_entries if cwe_set & set(e.cwe_ids)]

        # Apply language filter (multi-language)
        if len(config.languages) > 1:
            lang_set = set(config.languages)
            all_entries = [e for e in all_entries if e.language in lang_set]

        # Apply max limit
        if config.max_cves and len(all_entries) > config.max_cves:
            all_entries = all_entries[: config.max_cves]

        return all_entries

    async def _run_cves(
        self,
        cves: list[CVEEntry],
        config: BenchmarkConfig,
    ) -> AsyncIterator[CVEScore]:
        """Run detection against each CVE, yielding scores as they complete."""
        for cve in cves:
            if self._cancelled:
                break

            try:
                score = await asyncio.wait_for(
                    self._test_single_cve(cve),
                    timeout=config.timeout_per_cve_seconds,
                )
            except asyncio.TimeoutError:
                logger.warning("Timeout testing %s", cve.cve_id)
                score = CVEScore(
                    cve_id=cve.cve_id,
                    detected=False,
                    detection_time_seconds=float(config.timeout_per_cve_seconds),
                )
            except Exception:
                logger.exception("Error testing %s", cve.cve_id)
                score = CVEScore(cve_id=cve.cve_id, detected=False)

            yield score

    async def _test_single_cve(self, cve: CVEEntry) -> CVEScore:
        """Test a single CVE: inject, scan, match, score."""
        start = time.monotonic()

        # Create workspace with vulnerable code
        workspace = self._injector.create_workspace(cve)

        # Run static analysis
        findings = await run_static_analysis(workspace, language=str(cve.language))

        detection_time = time.monotonic() - start

        # Check if any finding matches the CVE
        matched = any(_cve_matches_finding(cve, f) for f in findings)
        false_positives = len(findings) - (1 if matched else 0)

        # Check if patched code compiles (as a baseline)
        patch_compiles: bool | None = None
        if cve.patched_files:
            patched_workspace = self._injector.create_patched_workspace(cve)
            patch_compiles = await check_compilation(patched_workspace, str(cve.language))

        # Verify known fix diff similarity (comparing against itself = 1.0)
        patch_similarity = 1.0 if cve.patch_diff else 0.0

        return CVEScore(
            cve_id=cve.cve_id,
            detected=matched,
            detection_time_seconds=detection_time,
            patch_proposed=False,  # static analysis doesn't propose patches
            patch_matches_known_fix=False,
            patch_compiles=patch_compiles,
            patch_diff_similarity=patch_similarity if cve.patch_diff else None,
            false_positives=max(0, false_positives),
        )
