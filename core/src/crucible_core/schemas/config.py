"""Run configuration schemas.

Defines the CISO-friendly parameters that control how an adversarial loop
or benchmark run executes.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field

from crucible_core.schemas.cve import Severity
from crucible_core.schemas.provider import ProviderConfig


class ScanMode(StrEnum):
    STATIC_ONLY = "static_only"
    STATIC_DYNAMIC = "static_dynamic"
    DYNAMIC_ONLY = "dynamic_only"


class InteractionMode(StrEnum):
    AUTO = "auto"
    INTERACTIVE = "interactive"
    SUPERVISED = "supervised"


class SourceType(StrEnum):
    UPLOAD = "upload"
    GIT_REPO = "git_repo"
    GCP_DEPLOY = "gcp_deploy"


class ReportFormat(StrEnum):
    JSON = "json"
    MARKDOWN = "markdown"
    PDF = "pdf"


class RunConfig(BaseModel):
    """Configuration for an adversarial loop run."""

    # Loop control
    max_iterations: int = Field(default=5, ge=1, le=100, description="Maximum red/blue cycle count")
    max_time_seconds: int = Field(default=3600, ge=60, description="Wall-clock timeout in seconds")
    convergence_threshold: int = Field(
        default=2, ge=1, description="Stop after N consecutive iterations with no new findings"
    )

    # Scope
    target_cves: list[str] | None = Field(default=None, description="Specific CVE IDs to test against")
    severity_filter: list[Severity] = Field(
        default_factory=lambda: [Severity.CRITICAL, Severity.HIGH],
        description="Only process findings at these severity levels",
    )
    scan_mode: ScanMode = Field(default=ScanMode.STATIC_ONLY)
    languages: list[str] = Field(default_factory=list, description="Filter CVEs by language")
    cwe_filter: list[str] = Field(default_factory=list, description="Filter by specific CWE IDs")
    owasp_filter: list[str] = Field(default_factory=list, description="Filter by OWASP categories")

    # Source
    source_type: SourceType = Field(default=SourceType.UPLOAD)
    source_path: str | None = Field(default=None, description="Local path or uploaded file reference")
    git_repo_url: str | None = Field(default=None, description="Git repository URL to clone")
    git_branch: str | None = Field(default=None, description="Branch to checkout")
    gcp_project_id: str | None = Field(default=None, description="GCP project for dynamic deployment")
    target_url: str | None = Field(default=None, description="URL of deployed app for dynamic testing")

    # Agent configuration — model-agnostic
    red_team: ProviderConfig = Field(default_factory=ProviderConfig, description="Red team agent model config")
    ciso: ProviderConfig = Field(default_factory=ProviderConfig, description="CISO agent model config")
    auto_patch: bool = Field(default=False, description="CISO auto-applies patches vs. recommend only")

    # Interaction
    interaction_mode: InteractionMode = Field(default=InteractionMode.AUTO)
    human_timeout_seconds: int = Field(
        default=300, ge=10, description="Wait time for human input in interactive/supervised modes"
    )

    # Output
    report_format: ReportFormat = Field(default=ReportFormat.JSON)
