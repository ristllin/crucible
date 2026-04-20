"""Benchmark schemas for scoring detection and patching accuracy against CVE datasets."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from crucible_core.schemas.cve import Severity
from crucible_core.schemas.provider import ProviderConfig


class BenchmarkConfig(BaseModel):
    """Configuration for a benchmark run against the CVE dataset."""

    cve_ids: list[str] | None = Field(default=None, description="Specific CVEs to test (None = all)")
    severity_filter: list[Severity] = Field(
        default_factory=lambda: [Severity.CRITICAL, Severity.HIGH, Severity.MEDIUM],
    )
    languages: list[str] = Field(default_factory=list, description="Filter CVEs by language")
    cwe_filter: list[str] = Field(default_factory=list, description="Filter by CWE IDs")
    max_cves: int | None = Field(default=None, description="Max number of CVEs to test")
    red_team: ProviderConfig = Field(default_factory=ProviderConfig, description="Red team model for detection")
    ciso: ProviderConfig = Field(default_factory=ProviderConfig, description="CISO model for patching")
    timeout_per_cve_seconds: int = Field(default=120, description="Max time to spend per CVE")


class CVEScore(BaseModel):
    """Score for a single CVE in a benchmark run."""

    cve_id: str
    detected: bool = Field(description="Whether the red team found the vulnerability")
    detection_time_seconds: float | None = None
    patch_proposed: bool = Field(default=False, description="Whether CISO proposed a patch")
    patch_matches_known_fix: bool = Field(default=False, description="Semantic match to known-good fix")
    patch_compiles: bool | None = Field(default=None, description="Whether the patched code compiles")
    patch_diff_similarity: float | None = Field(default=None, ge=0.0, le=1.0, description="Diff similarity to real fix")
    false_positives: int = Field(default=0, description="Number of incorrect findings for this CVE")
    remediation_time_seconds: float | None = None


class BenchmarkScore(BaseModel):
    """Aggregate scores across a benchmark run."""

    detection_rate: float = Field(ge=0.0, le=1.0, description="Fraction of CVEs detected")
    false_positive_rate: float = Field(ge=0.0, description="Average false positives per CVE")
    patch_accuracy: float = Field(ge=0.0, le=1.0, description="Fraction of patches matching known fixes")
    patch_correctness: float = Field(ge=0.0, le=1.0, description="Fraction of patches that compile")
    avg_detection_time_seconds: float | None = None
    avg_remediation_time_seconds: float | None = None

    # Breakdowns
    detection_by_severity: dict[Severity, float] = Field(default_factory=dict)
    detection_by_cwe: dict[str, float] = Field(default_factory=dict)
    detection_by_language: dict[str, float] = Field(default_factory=dict)
    detection_by_owasp: dict[str, float] = Field(default_factory=dict)


class BenchmarkResult(BaseModel):
    """Complete result of a benchmark run."""

    id: str
    config: BenchmarkConfig
    started_at: datetime
    completed_at: datetime | None = None
    status: str = Field(default="running", description="running, completed, failed, cancelled")

    total_cves: int = 0
    cve_scores: list[CVEScore] = Field(default_factory=list)
    aggregate: BenchmarkScore | None = None

    red_team_model: str = Field(default="", description="Model used for red team")
    ciso_model: str = Field(default="", description="Model used for CISO")
