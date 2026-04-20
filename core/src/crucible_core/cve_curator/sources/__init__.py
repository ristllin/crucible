"""CVE data sources — pluggable collectors for vulnerability databases."""

from crucible_core.cve_curator.sources.base import CVESource
from crucible_core.cve_curator.sources.github_advisories import GitHubAdvisoriesSource
from crucible_core.cve_curator.sources.nvd import NVDSource
from crucible_core.cve_curator.sources.osv import OSVSource

__all__ = ["CVESource", "NVDSource", "GitHubAdvisoriesSource", "OSVSource"]
