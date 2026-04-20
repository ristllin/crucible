"""CVE dataset schemas.

Defines the structure for CVE entries collected from NVD, GitHub Security Advisories,
and Google OSV. Each entry includes vulnerable code, patch diffs, and metadata for
benchmarking detection and patching accuracy.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class Severity(StrEnum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INFO = "INFO"


class Language(StrEnum):
    PYTHON = "python"
    JAVASCRIPT = "javascript"
    TYPESCRIPT = "typescript"
    GO = "go"
    JAVA = "java"
    RUBY = "ruby"
    PHP = "php"
    RUST = "rust"
    C = "c"
    CPP = "cpp"
    OTHER = "other"


class VulnerableFile(BaseModel):
    """A source file in its vulnerable state (before the fix)."""

    path: str = Field(description="Relative path within the repo (e.g. src/auth.py)")
    content: str = Field(description="Full file content at the vulnerable commit")


class PatchedFile(BaseModel):
    """A source file after the fix was applied."""

    path: str = Field(description="Relative path within the repo")
    content: str = Field(description="Full file content at the fix commit")


class CVEEntry(BaseModel):
    """A single CVE with its vulnerable code, patch, and metadata."""

    cve_id: str = Field(description="CVE identifier (e.g. CVE-2024-12345)")
    cwe_ids: list[str] = Field(default_factory=list, description="Associated CWE IDs (e.g. CWE-79)")
    severity: Severity
    cvss_score: float | None = Field(default=None, ge=0.0, le=10.0)
    description: str = Field(description="Human-readable description of the vulnerability")

    affected_repo: str = Field(description="GitHub repo URL (e.g. github.com/org/repo)")
    affected_versions: list[str] = Field(default_factory=list)
    language: Language
    owasp_category: str | None = Field(default=None, description="OWASP Top 10 category (e.g. A01:2021)")

    vulnerable_files: list[VulnerableFile] = Field(default_factory=list)
    patch_diff: str = Field(default="", description="Unified diff of the fix commit")
    patched_files: list[PatchedFile] = Field(default_factory=list)

    fix_commit: str | None = Field(default=None, description="Git commit hash of the fix")
    advisory_url: str | None = Field(default=None, description="URL to the security advisory")
    published_date: datetime | None = None

    detection_difficulty: str | None = Field(default=None, description="easy, medium, or hard")
    tags: list[str] = Field(default_factory=list, description="Free-form tags (e.g. injection, auth-bypass)")

    source: str = Field(default="", description="Where this CVE was collected from (nvd, github, osv)")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "cve_id": "CVE-2024-12345",
                "cwe_ids": ["CWE-89"],
                "severity": "HIGH",
                "cvss_score": 8.1,
                "description": "SQL injection in login endpoint",
                "affected_repo": "github.com/example/app",
                "language": "python",
                "owasp_category": "A03:2021",
                "source": "nvd",
            }
        }
    )
