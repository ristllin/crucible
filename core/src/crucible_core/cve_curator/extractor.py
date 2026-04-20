"""Git-based code extractor.

Given a CVE entry with a fix commit and repo URL, clones the repo and
extracts the vulnerable file(s) (commit before fix) and patched file(s)
(at fix commit), along with the unified diff.
"""

from __future__ import annotations

import logging
import subprocess
import tempfile
from pathlib import Path

from crucible_core.schemas.cve import CVEEntry, VulnerableFile, PatchedFile

logger = logging.getLogger(__name__)

# Only extract files with these extensions
_CODE_EXTENSIONS = {
    ".py", ".js", ".ts", ".tsx", ".jsx", ".go", ".java",
    ".rb", ".php", ".rs", ".c", ".cpp", ".h", ".hpp",
    ".yaml", ".yml", ".toml", ".json", ".xml", ".conf",
    ".sh", ".bash", ".sql",
}

# Skip files larger than this
_MAX_FILE_SIZE = 100_000  # 100KB


def _is_code_file(path: str) -> bool:
    """Check if a file path looks like source code."""
    return Path(path).suffix.lower() in _CODE_EXTENSIONS


def _run_git(args: list[str], cwd: Path) -> str:
    """Run a git command and return stdout."""
    result = subprocess.run(
        ["git"] + args,
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=60,
    )
    if result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr[:500]}")
    return result.stdout


async def extract_code_for_cve(
    entry: CVEEntry,
    clone_dir: Path | None = None,
    keep_clone: bool = False,
) -> CVEEntry:
    """Extract vulnerable and patched code for a CVE entry.

    Clones the affected repo, checks out the fix commit, extracts the
    changed files before and after the fix, and populates the entry's
    vulnerable_files, patched_files, and patch_diff fields.

    Args:
        entry: CVE entry with affected_repo and fix_commit populated.
        clone_dir: Directory to clone into (uses tempdir if None).
        keep_clone: Whether to keep the cloned repo after extraction.

    Returns:
        Updated CVEEntry with code fields populated.
    """
    if not entry.fix_commit:
        logger.warning(f"{entry.cve_id}: No fix commit, skipping code extraction")
        return entry

    if not entry.affected_repo:
        logger.warning(f"{entry.cve_id}: No affected repo, skipping code extraction")
        return entry

    repo_url = f"https://{entry.affected_repo}.git"
    temp_dir = None

    try:
        if clone_dir:
            work_dir = clone_dir / entry.cve_id
            work_dir.mkdir(parents=True, exist_ok=True)
        else:
            temp_dir = tempfile.mkdtemp(prefix=f"crucible-{entry.cve_id}-")
            work_dir = Path(temp_dir)

        # Shallow clone — we only need the fix commit and its parent
        logger.info(f"{entry.cve_id}: Cloning {repo_url}")
        _run_git(
            ["clone", "--depth", "50", "--single-branch", repo_url, str(work_dir / "repo")],
            cwd=work_dir,
        )
        repo_path = work_dir / "repo"

        # Fetch the specific commit if not in shallow history
        try:
            _run_git(["rev-parse", "--verify", entry.fix_commit], cwd=repo_path)
        except RuntimeError:
            _run_git(["fetch", "--depth", "100", "origin"], cwd=repo_path)
            try:
                _run_git(["rev-parse", "--verify", entry.fix_commit], cwd=repo_path)
            except RuntimeError:
                logger.warning(f"{entry.cve_id}: Fix commit {entry.fix_commit} not found in repo")
                return entry

        # Get the diff for this commit
        diff_output = _run_git(
            ["diff", f"{entry.fix_commit}^", entry.fix_commit],
            cwd=repo_path,
        )
        entry.patch_diff = diff_output

        # Get list of changed files
        changed_files_output = _run_git(
            ["diff", "--name-only", f"{entry.fix_commit}^", entry.fix_commit],
            cwd=repo_path,
        )
        changed_files = [f.strip() for f in changed_files_output.strip().split("\n") if f.strip()]

        # Filter to code files only
        code_files = [f for f in changed_files if _is_code_file(f)]
        if not code_files:
            logger.info(f"{entry.cve_id}: No code files changed in fix commit, using all files")
            code_files = changed_files[:10]  # Limit to 10 files

        vulnerable_files: list[VulnerableFile] = []
        patched_files: list[PatchedFile] = []

        for file_path in code_files:
            # Get file content BEFORE fix (parent commit)
            try:
                before_content = _run_git(
                    ["show", f"{entry.fix_commit}^:{file_path}"],
                    cwd=repo_path,
                )
                if len(before_content) <= _MAX_FILE_SIZE:
                    vulnerable_files.append(VulnerableFile(path=file_path, content=before_content))
            except RuntimeError:
                pass  # File might not exist before the fix (new file)

            # Get file content AFTER fix
            try:
                after_content = _run_git(
                    ["show", f"{entry.fix_commit}:{file_path}"],
                    cwd=repo_path,
                )
                if len(after_content) <= _MAX_FILE_SIZE:
                    patched_files.append(PatchedFile(path=file_path, content=after_content))
            except RuntimeError:
                pass  # File might have been deleted in the fix

        entry.vulnerable_files = vulnerable_files
        entry.patched_files = patched_files

        logger.info(
            f"{entry.cve_id}: Extracted {len(vulnerable_files)} vulnerable files, "
            f"{len(patched_files)} patched files"
        )

    except Exception as e:
        logger.error(f"{entry.cve_id}: Code extraction failed: {e}")
    finally:
        if temp_dir and not keep_clone:
            import shutil

            shutil.rmtree(temp_dir, ignore_errors=True)

    return entry
