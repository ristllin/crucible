"""Security finding schemas.

Extends the aegis-vibe-redteam findings-schema.json contract with additional
fields for tracking across adversarial loop iterations.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field

from crucible_core.schemas.cve import Severity


class VulnCategory(StrEnum):
    """Vulnerability categories — matches aegis findings schema."""

    INJECTION = "injection"
    AUTH = "auth"
    MISCONFIG = "misconfig"
    CRYPTO = "crypto"
    EXPOSURE = "exposure"
    XSS = "xss"
    SSRF = "ssrf"
    LFI = "lfi"
    RCE = "rce"
    PRIVESC = "privesc"
    DEFAULT_CREDS = "default-creds"
    MISSING_HEADERS = "missing-headers"
    CORS = "cors"
    OPEN_REDIRECT = "open-redirect"
    INFO_DISCLOSURE = "info-disclosure"
    DOS = "dos"
    BUSINESS_LOGIC = "business-logic"
    OTHER = "other"


class PtesPhase(StrEnum):
    """PTES phase where finding was discovered."""

    RECON = "recon"
    VULN_ANALYSIS = "vuln-analysis"
    EXPLOITATION = "exploitation"
    POST_EXPLOITATION = "post-exploitation"


class FindingStatus(StrEnum):
    """Lifecycle status of a finding across iterations."""

    OPEN = "open"
    PATCHED = "patched"
    VERIFIED = "verified"
    REGRESSED = "regressed"
    FALSE_POSITIVE = "false-positive"


class Finding(BaseModel):
    """A single security finding, compatible with aegis findings-schema.json."""

    id: str = Field(description="Unique finding identifier (e.g. VULN-001)")
    title: str = Field(description="Short description of the vulnerability")
    severity: Severity
    cvss: float | None = Field(default=None, ge=0.0, le=10.0)
    cve: str | None = Field(default=None, description="CVE identifier if applicable")
    category: VulnCategory
    phase: PtesPhase
    target: str = Field(description="Target IP:port or URL where vulnerability exists")
    service: str | None = Field(default=None, description="Service name and version")
    description: str
    evidence: str | None = Field(default=None, description="Exact command and output proving the vulnerability")
    impact: str | None = Field(default=None, description="What an attacker could achieve")
    remediation: str = Field(description="Specific steps to fix the vulnerability")
    references: list[str] = Field(default_factory=list)
    exploited: bool = Field(default=False)
    attack_chain: list[str] = Field(default_factory=list, description="IDs of findings forming an attack chain")
    timestamp: datetime | None = None

    # Crucible-specific fields (extend aegis schema)
    status: FindingStatus = Field(default=FindingStatus.OPEN)
    discovered_in_iteration: int = Field(default=0, description="Iteration number when first discovered")
    patched_in_iteration: int | None = Field(default=None, description="Iteration when patch was applied")
    matched_cve: str | None = Field(default=None, description="CVE ID from dataset this finding matches")
    patch_diff: str | None = Field(default=None, description="Diff of the patch applied by CISO")
    source_file: str | None = Field(default=None, description="Source file where vulnerability was found")
    source_line: int | None = Field(default=None, description="Line number in source file")
