"""Static analyzer agent — wraps semgrep and bandit for vulnerability detection.

This is a lightweight agent adapter that runs static analysis tools directly,
without needing a full LLM-powered agent. Used for baseline benchmarking and
static-only scan mode.
"""

from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path

from crucible_core.schemas.cve import Severity
from crucible_core.schemas.finding import Finding, FindingStatus, PtesPhase, VulnCategory

logger = logging.getLogger(__name__)

# Map semgrep severity to Crucible severity
_SEMGREP_SEVERITY: dict[str, Severity] = {
    "ERROR": Severity.HIGH,
    "WARNING": Severity.MEDIUM,
    "INFO": Severity.LOW,
}

# Map bandit severity to Crucible severity
_BANDIT_SEVERITY: dict[str, Severity] = {
    "HIGH": Severity.HIGH,
    "MEDIUM": Severity.MEDIUM,
    "LOW": Severity.LOW,
}

# Map CWE-like categories to VulnCategory
_CWE_TO_CATEGORY: dict[str, VulnCategory] = {
    "injection": VulnCategory.INJECTION,
    "sql": VulnCategory.INJECTION,
    "xss": VulnCategory.XSS,
    "ssrf": VulnCategory.SSRF,
    "path-traversal": VulnCategory.LFI,
    "deserialization": VulnCategory.RCE,
    "command-injection": VulnCategory.RCE,
    "crypto": VulnCategory.CRYPTO,
    "auth": VulnCategory.AUTH,
    "redirect": VulnCategory.OPEN_REDIRECT,
    "cors": VulnCategory.CORS,
    "info": VulnCategory.INFO_DISCLOSURE,
}


def _guess_category(rule_id: str, message: str) -> VulnCategory:
    """Best-effort categorization from rule ID or message text."""
    text = f"{rule_id} {message}".lower()
    for keyword, cat in _CWE_TO_CATEGORY.items():
        if keyword in text:
            return cat
    return VulnCategory.OTHER


async def _run_command(cmd: list[str], cwd: Path) -> tuple[int, str, str]:
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        cwd=cwd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    return proc.returncode or 0, stdout.decode(errors="replace"), stderr.decode(errors="replace")


async def run_semgrep(workspace: Path, config: str = "auto") -> list[Finding]:
    """Run semgrep on a workspace and return findings."""
    cmd = ["semgrep", "--json", "--config", config, str(workspace)]
    returncode, stdout, stderr = await _run_command(cmd, workspace)

    if returncode not in (0, 1):
        logger.warning("semgrep failed (exit %d): %s", returncode, stderr[:500])
        return []

    findings: list[Finding] = []
    try:
        data = json.loads(stdout)
    except json.JSONDecodeError:
        logger.warning("semgrep returned invalid JSON")
        return []

    for i, result in enumerate(data.get("results", [])):
        rule_id = result.get("check_id", "unknown")
        message = result.get("extra", {}).get("message", result.get("extra", {}).get("metadata", {}).get("message", ""))
        severity_str = result.get("extra", {}).get("severity", "INFO")
        filepath = result.get("path", "")
        line = result.get("start", {}).get("line")

        # Make path relative to workspace
        try:
            filepath = str(Path(filepath).relative_to(workspace))
        except ValueError:
            pass

        findings.append(Finding(
            id=f"SEMGREP-{i + 1:03d}",
            title=f"[semgrep] {rule_id}",
            severity=_SEMGREP_SEVERITY.get(severity_str, Severity.LOW),
            category=_guess_category(rule_id, message),
            phase=PtesPhase.VULN_ANALYSIS,
            target=str(workspace),
            description=message or f"semgrep rule {rule_id} triggered",
            remediation=f"Review and fix the issue flagged by semgrep rule {rule_id}",
            status=FindingStatus.OPEN,
            source_file=filepath,
            source_line=line,
        ))

    return findings


async def run_bandit(workspace: Path) -> list[Finding]:
    """Run bandit on a workspace (Python files only) and return findings."""
    cmd = ["bandit", "-r", "-f", "json", str(workspace)]
    returncode, stdout, stderr = await _run_command(cmd, workspace)

    if returncode not in (0, 1):
        logger.warning("bandit failed (exit %d): %s", returncode, stderr[:500])
        return []

    findings: list[Finding] = []
    try:
        data = json.loads(stdout)
    except json.JSONDecodeError:
        logger.warning("bandit returned invalid JSON")
        return []

    for i, result in enumerate(data.get("results", [])):
        test_id = result.get("test_id", "")
        test_name = result.get("test_name", "unknown")
        issue_text = result.get("issue_text", "")
        severity_str = result.get("issue_severity", "LOW")
        filepath = result.get("filename", "")
        line = result.get("line_number")

        try:
            filepath = str(Path(filepath).relative_to(workspace))
        except ValueError:
            pass

        findings.append(Finding(
            id=f"BANDIT-{i + 1:03d}",
            title=f"[bandit] {test_id}: {test_name}",
            severity=_BANDIT_SEVERITY.get(severity_str, Severity.LOW),
            category=_guess_category(test_name, issue_text),
            phase=PtesPhase.VULN_ANALYSIS,
            target=str(workspace),
            description=issue_text,
            remediation=f"Address the issue reported by bandit test {test_id} ({test_name})",
            status=FindingStatus.OPEN,
            source_file=filepath,
            source_line=line,
        ))

    return findings


async def run_static_analysis(workspace: Path, language: str | None = None) -> list[Finding]:
    """Run all applicable static analysis tools on a workspace.

    Returns combined, deduplicated findings from all tools.
    """
    tasks: list[asyncio.Task[list[Finding]]] = []

    # semgrep works for all languages
    tasks.append(asyncio.create_task(run_semgrep(workspace)))

    # bandit only works for Python
    if language is None or language == "python":
        tasks.append(asyncio.create_task(run_bandit(workspace)))

    results = await asyncio.gather(*tasks, return_exceptions=True)

    all_findings: list[Finding] = []
    for result in results:
        if isinstance(result, Exception):
            logger.warning("Static analysis tool failed: %s", result)
            continue
        all_findings.extend(result)

    return all_findings
