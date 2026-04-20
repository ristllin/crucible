"""Benchmark injector — creates workspaces with vulnerable code from the CVE dataset.

Given a CVEEntry, writes the vulnerable files to a temporary workspace directory
so that scanners and agents can analyze the code as if it were a real project.
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from crucible_core.schemas.cve import CVEEntry


class WorkspaceInjector:
    """Creates isolated workspaces populated with vulnerable code for benchmark testing."""

    def __init__(self, base_dir: Path | None = None) -> None:
        self._base_dir = base_dir or Path(tempfile.mkdtemp(prefix="crucible-bench-"))
        self._base_dir.mkdir(parents=True, exist_ok=True)

    @property
    def base_dir(self) -> Path:
        return self._base_dir

    def create_workspace(self, cve: CVEEntry) -> Path:
        """Create a workspace directory with the CVE's vulnerable files.

        Returns the path to the workspace directory.
        """
        workspace = self._base_dir / cve.cve_id
        if workspace.exists():
            shutil.rmtree(workspace)
        workspace.mkdir(parents=True)

        for vf in cve.vulnerable_files:
            file_path = workspace / vf.path
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(vf.content, encoding="utf-8")

        return workspace

    def create_patched_workspace(self, cve: CVEEntry) -> Path:
        """Create a workspace directory with the CVE's patched files.

        Returns the path to the patched workspace directory.
        """
        workspace = self._base_dir / f"{cve.cve_id}-patched"
        if workspace.exists():
            shutil.rmtree(workspace)
        workspace.mkdir(parents=True)

        for pf in cve.patched_files:
            file_path = workspace / pf.path
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(pf.content, encoding="utf-8")

        return workspace

    def cleanup(self) -> None:
        """Remove all workspaces."""
        if self._base_dir.exists():
            shutil.rmtree(self._base_dir)
