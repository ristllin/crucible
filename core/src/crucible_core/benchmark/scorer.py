"""Benchmark scorer — calculates aggregate metrics from individual CVE scores.

Takes a list of CVEScore results and produces a BenchmarkScore with detection
rate, false positive rate, patch accuracy, and breakdowns by severity/CWE/language.
"""

from __future__ import annotations

from collections import defaultdict

from crucible_core.schemas.benchmark import BenchmarkScore, CVEScore
from crucible_core.schemas.cve import CVEEntry, Severity


def compute_aggregate_score(
    cve_scores: list[CVEScore],
    cve_entries: dict[str, CVEEntry],
) -> BenchmarkScore:
    """Compute aggregate benchmark scores from per-CVE results.

    Args:
        cve_scores: Individual score for each tested CVE.
        cve_entries: Map of cve_id to CVEEntry for metadata lookups.
    """
    if not cve_scores:
        return BenchmarkScore(
            detection_rate=0.0,
            false_positive_rate=0.0,
            patch_accuracy=0.0,
            patch_correctness=0.0,
        )

    total = len(cve_scores)
    detected = sum(1 for s in cve_scores if s.detected)
    total_fps = sum(s.false_positives for s in cve_scores)
    patches_proposed = [s for s in cve_scores if s.patch_proposed]
    patches_matching = sum(1 for s in patches_proposed if s.patch_matches_known_fix)
    patches_compiling = sum(1 for s in patches_proposed if s.patch_compiles is True)

    detection_times = [s.detection_time_seconds for s in cve_scores if s.detection_time_seconds is not None]
    remediation_times = [s.remediation_time_seconds for s in cve_scores if s.remediation_time_seconds is not None]

    # Breakdowns
    detection_by_severity = _compute_rate_by_group(
        cve_scores, cve_entries, lambda e: e.severity
    )
    detection_by_cwe = _compute_rate_by_cwe(cve_scores, cve_entries)
    detection_by_language = _compute_rate_by_group(
        cve_scores, cve_entries, lambda e: str(e.language)
    )
    detection_by_owasp = _compute_rate_by_group(
        cve_scores, cve_entries, lambda e: e.owasp_category or "unknown"
    )

    return BenchmarkScore(
        detection_rate=detected / total,
        false_positive_rate=total_fps / total,
        patch_accuracy=patches_matching / len(patches_proposed) if patches_proposed else 0.0,
        patch_correctness=patches_compiling / len(patches_proposed) if patches_proposed else 0.0,
        avg_detection_time_seconds=sum(detection_times) / len(detection_times) if detection_times else None,
        avg_remediation_time_seconds=sum(remediation_times) / len(remediation_times) if remediation_times else None,
        detection_by_severity={Severity(k): v for k, v in detection_by_severity.items()},
        detection_by_cwe=detection_by_cwe,
        detection_by_language=detection_by_language,
        detection_by_owasp=detection_by_owasp,
    )


def _compute_rate_by_group(
    scores: list[CVEScore],
    entries: dict[str, CVEEntry],
    key_fn: object,
) -> dict[str, float]:
    """Compute detection rate grouped by a CVE attribute."""
    groups: dict[str, list[bool]] = defaultdict(list)
    for s in scores:
        entry = entries.get(s.cve_id)
        if entry is None:
            continue
        group_key = key_fn(entry)  # type: ignore[operator]
        groups[group_key].append(s.detected)

    return {
        k: sum(v) / len(v)
        for k, v in groups.items()
        if v
    }


def _compute_rate_by_cwe(
    scores: list[CVEScore],
    entries: dict[str, CVEEntry],
) -> dict[str, float]:
    """Compute detection rate by CWE, handling multiple CWEs per CVE."""
    groups: dict[str, list[bool]] = defaultdict(list)
    for s in scores:
        entry = entries.get(s.cve_id)
        if entry is None:
            continue
        cwes = entry.cwe_ids if entry.cwe_ids else ["unknown"]
        for cwe in cwes:
            groups[cwe].append(s.detected)

    return {
        k: sum(v) / len(v)
        for k, v in groups.items()
        if v
    }
