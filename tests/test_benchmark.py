"""Tests for benchmark components: injector, scorer, verifier."""

from pathlib import Path

import pytest

from crucible_core.benchmark.injector import WorkspaceInjector
from crucible_core.benchmark.scorer import compute_aggregate_score
from crucible_core.benchmark.verifier import compute_diff_similarity, compute_file_similarity, verify_patch_against_cve
from crucible_core.schemas.benchmark import CVEScore
from crucible_core.schemas.cve import CVEEntry, Language, PatchedFile, Severity, VulnerableFile


def _make_cve(
    cve_id: str = "CVE-2024-0001",
    severity: Severity = Severity.HIGH,
    language: Language = Language.PYTHON,
    cwe_ids: list[str] | None = None,
    vuln_content: str = "import os\nos.system(user_input)",
    patched_content: str = "import subprocess\nsubprocess.run([cmd], check=True)",
    patch_diff: str = "- os.system(user_input)\n+ subprocess.run([cmd], check=True)",
) -> CVEEntry:
    return CVEEntry(
        cve_id=cve_id,
        cwe_ids=cwe_ids or ["CWE-78"],
        severity=severity,
        description="Test vulnerability",
        affected_repo="github.com/test/repo",
        language=language,
        source="test",
        vulnerable_files=[VulnerableFile(path="src/app.py", content=vuln_content)],
        patched_files=[PatchedFile(path="src/app.py", content=patched_content)],
        patch_diff=patch_diff,
    )


class TestWorkspaceInjector:
    def test_create_workspace(self, tmp_path: Path) -> None:
        injector = WorkspaceInjector(tmp_path)
        cve = _make_cve()
        workspace = injector.create_workspace(cve)

        assert workspace.exists()
        assert (workspace / "src" / "app.py").exists()
        assert "os.system" in (workspace / "src" / "app.py").read_text()

    def test_create_patched_workspace(self, tmp_path: Path) -> None:
        injector = WorkspaceInjector(tmp_path)
        cve = _make_cve()
        workspace = injector.create_patched_workspace(cve)

        assert workspace.exists()
        assert "subprocess.run" in (workspace / "src" / "app.py").read_text()

    def test_cleanup(self, tmp_path: Path) -> None:
        injector = WorkspaceInjector(tmp_path)
        cve = _make_cve()
        injector.create_workspace(cve)
        injector.cleanup()
        assert not tmp_path.exists()


class TestVerifier:
    def test_identical_diffs(self) -> None:
        diff = "- bad_line\n+ good_line"
        assert compute_diff_similarity(diff, diff) == 1.0

    def test_completely_different_diffs(self) -> None:
        diff1 = "- line_a\n+ line_b"
        diff2 = "- completely_different\n+ something_else_entirely"
        sim = compute_diff_similarity(diff1, diff2)
        assert sim < 0.5

    def test_empty_diffs(self) -> None:
        assert compute_diff_similarity("", "") == 1.0
        assert compute_diff_similarity("- a", "") == 0.0

    def test_file_similarity(self) -> None:
        assert compute_file_similarity("line1\nline2", "line1\nline2") == 1.0
        assert compute_file_similarity("", "") == 1.0

    def test_verify_patch_self_match(self) -> None:
        cve = _make_cve()
        ai_files = {"src/app.py": cve.patched_files[0].content}
        score, matches = verify_patch_against_cve(cve.patch_diff, ai_files, cve)
        assert score == 1.0
        assert matches is True


class TestScorer:
    def test_empty_scores(self) -> None:
        result = compute_aggregate_score([], {})
        assert result.detection_rate == 0.0

    def test_perfect_detection(self) -> None:
        cve = _make_cve()
        scores = [CVEScore(cve_id="CVE-2024-0001", detected=True, detection_time_seconds=1.5)]
        result = compute_aggregate_score(scores, {"CVE-2024-0001": cve})
        assert result.detection_rate == 1.0

    def test_mixed_detection(self) -> None:
        cves = {
            "CVE-2024-0001": _make_cve("CVE-2024-0001"),
            "CVE-2024-0002": _make_cve("CVE-2024-0002"),
        }
        scores = [
            CVEScore(cve_id="CVE-2024-0001", detected=True),
            CVEScore(cve_id="CVE-2024-0002", detected=False, false_positives=2),
        ]
        result = compute_aggregate_score(scores, cves)
        assert result.detection_rate == 0.5
        assert result.false_positive_rate == 1.0  # 2 total FPs / 2 CVEs

    def test_severity_breakdown(self) -> None:
        cves = {
            "CVE-1": _make_cve("CVE-1", severity=Severity.CRITICAL),
            "CVE-2": _make_cve("CVE-2", severity=Severity.LOW),
        }
        scores = [
            CVEScore(cve_id="CVE-1", detected=True),
            CVEScore(cve_id="CVE-2", detected=False),
        ]
        result = compute_aggregate_score(scores, cves)
        assert result.detection_by_severity[Severity.CRITICAL] == 1.0
        assert result.detection_by_severity[Severity.LOW] == 0.0
