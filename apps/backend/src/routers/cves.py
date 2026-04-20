"""CVE dataset browsing and management endpoints."""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query

from crucible_core.cve_curator.collector import CVECollector
from crucible_core.cve_curator.dataset import CVEDataset
from crucible_core.schemas.cve import CVEEntry

router = APIRouter(prefix="/cves", tags=["cves"])

# Dataset instance — initialized on first use
_dataset: CVEDataset | None = None


async def _get_dataset() -> CVEDataset:
    global _dataset
    if _dataset is None:
        _dataset = CVEDataset()
        await _dataset.initialize()
    return _dataset


@router.get("", response_model=list[CVEEntry])
async def list_cves(
    severity: str | None = Query(None, description="Filter by severity (CRITICAL, HIGH, MEDIUM, LOW)"),
    language: str | None = Query(None, description="Filter by language (python, javascript, go, etc.)"),
    cwe_id: str | None = Query(None, description="Filter by CWE ID (e.g. CWE-79)"),
    has_code: bool | None = Query(None, description="Filter by whether code is available"),
    source: str | None = Query(None, description="Filter by source (nvd, github, osv)"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> list[CVEEntry]:
    """Browse the CVE dataset with optional filters."""
    dataset = await _get_dataset()
    return await dataset.query(
        severity=severity,
        language=language,
        cwe_id=cwe_id,
        has_code=has_code,
        source=source,
        limit=limit,
        offset=offset,
    )


@router.get("/stats")
async def cve_stats() -> dict:
    """Get dataset statistics — counts by severity, language, source."""
    dataset = await _get_dataset()
    return await dataset.stats()


@router.get("/{cve_id}", response_model=CVEEntry)
async def get_cve(cve_id: str) -> CVEEntry:
    """Get a single CVE entry with its code files."""
    dataset = await _get_dataset()
    entry = await dataset.get(cve_id)
    if not entry:
        raise HTTPException(status_code=404, detail=f"CVE {cve_id} not found")
    return entry


async def _sync_task(
    languages: list[str] | None,
    cwe_ids: list[str] | None,
    max_results: int,
    extract_code: bool,
) -> None:
    """Background task to sync CVEs from all sources."""
    from loguru import logger

    dataset = await _get_dataset()
    collector = CVECollector()
    count = 0

    async for entry in collector.collect(
        languages=languages,
        cwe_ids=cwe_ids,
        max_results=max_results,
        extract_code=extract_code,
    ):
        await dataset.upsert(entry)
        count += 1
        if count % 10 == 0:
            logger.info(f"CVE sync progress: {count} entries collected")

    logger.info(f"CVE sync complete: {count} entries")


@router.post("/sync")
async def sync_cves(
    background_tasks: BackgroundTasks,
    languages: list[str] | None = Query(None, description="Languages to collect (python, javascript, go)"),
    cwe_ids: list[str] | None = Query(None, description="CWE IDs to filter by"),
    max_results: int = Query(100, ge=1, le=1000, description="Max CVEs to collect"),
    extract_code: bool = Query(True, description="Extract vulnerable + patched code from git"),
) -> dict:
    """Trigger CVE collection from all sources (runs in background)."""
    background_tasks.add_task(_sync_task, languages, cwe_ids, max_results, extract_code)
    return {"status": "sync_started", "max_results": max_results, "extract_code": extract_code}
