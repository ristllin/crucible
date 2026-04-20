"""Benchmark management endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from crucible_core.schemas.benchmark import BenchmarkConfig, BenchmarkResult, BenchmarkScore

router = APIRouter(prefix="/benchmarks", tags=["benchmarks"])


class CreateBenchmarkRequest(BaseModel):
    config: BenchmarkConfig


# In-memory storage
_benchmarks: dict[str, BenchmarkResult] = {}


@router.post("", response_model=BenchmarkResult)
async def create_benchmark(request: CreateBenchmarkRequest) -> BenchmarkResult:
    """Start a new benchmark run against the CVE dataset."""
    benchmark_id = str(uuid.uuid4())[:8]
    result = BenchmarkResult(
        id=benchmark_id,
        config=request.config,
        started_at=datetime.now(),
        red_team_model=f"{request.config.red_team.provider}:{request.config.red_team.model}",
        ciso_model=f"{request.config.ciso.provider}:{request.config.ciso.model}",
    )
    _benchmarks[benchmark_id] = result
    # TODO: Start benchmark via worker task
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
