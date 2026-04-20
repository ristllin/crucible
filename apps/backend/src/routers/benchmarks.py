"""Benchmark management endpoints."""

from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel

from crucible_core.benchmark.runner import BenchmarkRunner
from crucible_core.cve_curator.dataset import CVEDataset
from crucible_core.schemas.benchmark import BenchmarkConfig, BenchmarkResult, BenchmarkScore

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/benchmarks", tags=["benchmarks"])

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


class CreateBenchmarkRequest(BaseModel):
    config: BenchmarkConfig


# In-memory storage
_benchmarks: dict[str, BenchmarkResult] = {}
_runners: dict[str, BenchmarkRunner] = {}


async def _run_benchmark(benchmark_id: str, config: BenchmarkConfig) -> None:
    """Background task to run a benchmark."""
    dataset = CVEDataset(DATA_DIR)
    await dataset.initialize()

    runner = BenchmarkRunner(dataset)
    _runners[benchmark_id] = runner

    try:
        result = await runner.run(config)
        result.id = benchmark_id
        _benchmarks[benchmark_id] = result
    except Exception:
        logger.exception("Benchmark %s failed", benchmark_id)
        existing = _benchmarks.get(benchmark_id)
        if existing:
            existing.status = "failed"
            existing.completed_at = datetime.now(timezone.utc)
    finally:
        _runners.pop(benchmark_id, None)


@router.post("", response_model=BenchmarkResult)
async def create_benchmark(request: CreateBenchmarkRequest, bg: BackgroundTasks) -> BenchmarkResult:
    """Start a new benchmark run against the CVE dataset."""
    benchmark_id = str(uuid.uuid4())[:8]
    result = BenchmarkResult(
        id=benchmark_id,
        config=request.config,
        started_at=datetime.now(timezone.utc),
        red_team_model="static-analysis",
        ciso_model=f"{request.config.ciso.provider}:{request.config.ciso.model}",
    )
    _benchmarks[benchmark_id] = result
    bg.add_task(_run_benchmark, benchmark_id, request.config)
    return result


@router.get("", response_model=list[BenchmarkResult])
async def list_benchmarks() -> list[BenchmarkResult]:
    """List all benchmark runs."""
    return sorted(_benchmarks.values(), key=lambda b: b.started_at, reverse=True)


@router.get("/{benchmark_id}", response_model=BenchmarkResult)
async def get_benchmark(benchmark_id: str) -> BenchmarkResult:
    """Get benchmark result details."""
    result = _benchmarks.get(benchmark_id)
    if not result:
        raise HTTPException(status_code=404, detail=f"Benchmark {benchmark_id} not found")
    return result


@router.get("/{benchmark_id}/scores", response_model=BenchmarkScore | None)
async def get_scores(benchmark_id: str) -> BenchmarkScore | None:
    """Get aggregate scoring for a benchmark run."""
    result = _benchmarks.get(benchmark_id)
    if not result:
        raise HTTPException(status_code=404, detail=f"Benchmark {benchmark_id} not found")
    return result.aggregate


@router.delete("/{benchmark_id}")
async def cancel_benchmark(benchmark_id: str) -> dict[str, str]:
    """Cancel a running benchmark."""
    runner = _runners.get(benchmark_id)
    if runner:
        runner.cancel()
        return {"status": "cancelling", "benchmark_id": benchmark_id}

    result = _benchmarks.get(benchmark_id)
    if not result:
        raise HTTPException(status_code=404, detail=f"Benchmark {benchmark_id} not found")
    return {"status": result.status, "benchmark_id": benchmark_id}
