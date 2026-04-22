"""API integration tests for all run, CVE, benchmark, and health endpoints.

Uses FastAPI's TestClient (synchronous HTTPX wrapper) — no extra packages needed.
These tests guard against request-shape regressions and basic contract violations.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Ensure the backend src is on the path so `from routers import ...` works
sys.path.insert(0, str(Path(__file__).parent.parent / "apps" / "backend" / "src"))

from main import app  # noqa: E402  (path manipulation must precede import)

# ---------------------------------------------------------------------------
# Minimal valid RunConfig payload — satisfies all required fields
# ---------------------------------------------------------------------------

VALID_CONFIG = {
    "source_type": "git_repo",
    "git_repo_url": "https://github.com/example/testrepo",
    "scan_mode": "static_only",
    "severity_filter": ["CRITICAL", "HIGH"],
    "max_iterations": 1,
    "convergence_threshold": 1,
    "max_time_seconds": 60,
    "auto_patch": False,
    "interaction_mode": "auto",
    "red_team": {"provider": "anthropic", "model": "claude-opus-4-6"},
    "ciso": {"provider": "anthropic", "model": "claude-sonnet-4-6"},
}


@pytest.fixture()
def client() -> TestClient:
    """Fresh TestClient for each test (in-memory state is module-level in runs.py,
    but TestClient doesn't reset between tests — we tolerate that for now)."""
    return TestClient(app, raise_server_exceptions=False)


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------


def test_health(client: TestClient) -> None:
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert "service" in body


# ---------------------------------------------------------------------------
# CVE endpoints
# ---------------------------------------------------------------------------


def test_cves_stats(client: TestClient) -> None:
    res = client.get("/api/v1/cves/stats")
    assert res.status_code == 200
    body = res.json()
    assert "total" in body
    assert "with_code" in body
    assert "by_severity" in body


def test_cves_list(client: TestClient) -> None:
    res = client.get("/api/v1/cves")
    assert res.status_code == 200
    assert isinstance(res.json(), list)


def test_cves_list_filtered(client: TestClient) -> None:
    res = client.get("/api/v1/cves?severity=CRITICAL&limit=5")
    assert res.status_code == 200
    assert isinstance(res.json(), list)


def test_cve_not_found(client: TestClient) -> None:
    res = client.get("/api/v1/cves/CVE-9999-00000")
    assert res.status_code == 404


# ---------------------------------------------------------------------------
# Benchmark endpoints
# ---------------------------------------------------------------------------


def test_benchmarks_list(client: TestClient) -> None:
    res = client.get("/api/v1/benchmarks")
    assert res.status_code == 200
    assert isinstance(res.json(), list)


def test_benchmark_not_found(client: TestClient) -> None:
    res = client.get("/api/v1/benchmarks/nonexistent-id")
    assert res.status_code == 404


def test_benchmark_scores_not_found(client: TestClient) -> None:
    res = client.get("/api/v1/benchmarks/nonexistent-id/scores")
    assert res.status_code == 404


# ---------------------------------------------------------------------------
# Run creation — contract shape
# ---------------------------------------------------------------------------


def test_create_run_correct_body(client: TestClient) -> None:
    """POST with properly nested {config: RunConfig} must succeed (201 or 200)."""
    res = client.post("/api/v1/runs", json={"config": VALID_CONFIG})
    assert res.status_code in (200, 201), f"Expected 2xx, got {res.status_code}: {res.text}"
    body = res.json()
    assert "id" in body
    assert body["status"] in ("created", "running")


def test_create_run_flat_body_fails(client: TestClient) -> None:
    """REGRESSION: flat fields (old broken form shape) must be rejected with 422."""
    flat_body = {
        "max_iterations": 5,
        "max_time_seconds": 3600,
        "convergence_threshold": 2,
        "scan_mode": "static_only",
        "auto_patch": True,
        "interaction_mode": "auto",
        "severity_filter": ["HIGH", "CRITICAL"],
        "red_team_provider": "anthropic",
        "red_team_model": "claude-opus-4-6",
        "ciso_provider": "anthropic",
        "ciso_model": "claude-sonnet-4-6",
    }
    res = client.post("/api/v1/runs", json=flat_body)
    assert res.status_code == 422, (
        f"Expected 422 for flat body (regression guard), got {res.status_code}"
    )


def test_create_run_empty_body_fails(client: TestClient) -> None:
    res = client.post("/api/v1/runs", json={})
    assert res.status_code == 422


def test_create_run_missing_agents_fails(client: TestClient) -> None:
    """red_team and ciso both have defaults, so omitting them should still succeed."""
    config_no_agents = {k: v for k, v in VALID_CONFIG.items() if k not in ("red_team", "ciso")}
    res = client.post("/api/v1/runs", json={"config": config_no_agents})
    # Should succeed — ProviderConfig has defaults
    assert res.status_code in (200, 201), f"Got {res.status_code}: {res.text}"


def test_create_run_nested_agents(client: TestClient) -> None:
    """Verify the nested red_team/ciso structure is accepted (not flat provider/model)."""
    res = client.post(
        "/api/v1/runs",
        json={
            "config": {
                **VALID_CONFIG,
                "red_team": {"provider": "mistral", "model": "devstral-2"},
                "ciso": {"provider": "openai", "model": "gpt-4.1"},
            }
        },
    )
    assert res.status_code in (200, 201)
    body = res.json()
    assert body["config"]["red_team"]["provider"] == "mistral"
    assert body["config"]["ciso"]["provider"] == "openai"


# ---------------------------------------------------------------------------
# Run list and retrieval
# ---------------------------------------------------------------------------


def test_list_runs(client: TestClient) -> None:
    res = client.get("/api/v1/runs")
    assert res.status_code == 200
    assert isinstance(res.json(), list)


def test_list_runs_after_create(client: TestClient) -> None:
    before = len(client.get("/api/v1/runs").json())
    client.post("/api/v1/runs", json={"config": VALID_CONFIG})
    after = len(client.get("/api/v1/runs").json())
    assert after == before + 1


def test_get_run_not_found(client: TestClient) -> None:
    res = client.get("/api/v1/runs/does-not-exist")
    assert res.status_code == 404


def test_get_run_after_create(client: TestClient) -> None:
    created = client.post("/api/v1/runs", json={"config": VALID_CONFIG}).json()
    run_id = created["id"]
    res = client.get(f"/api/v1/runs/{run_id}")
    assert res.status_code == 200
    assert res.json()["id"] == run_id


def test_get_iterations_for_run(client: TestClient) -> None:
    created = client.post("/api/v1/runs", json={"config": VALID_CONFIG}).json()
    run_id = created["id"]
    res = client.get(f"/api/v1/runs/{run_id}/iterations")
    assert res.status_code == 200
    assert isinstance(res.json(), list)


def test_get_iteration_not_found(client: TestClient) -> None:
    created = client.post("/api/v1/runs", json={"config": VALID_CONFIG}).json()
    run_id = created["id"]
    res = client.get(f"/api/v1/runs/{run_id}/iterations/999")
    assert res.status_code == 404


# ---------------------------------------------------------------------------
# Run cancellation
# ---------------------------------------------------------------------------


def test_cancel_nonexistent_run(client: TestClient) -> None:
    res = client.delete("/api/v1/runs/nonexistent-id")
    assert res.status_code == 404


def test_cancel_run(client: TestClient) -> None:
    created = client.post("/api/v1/runs", json={"config": VALID_CONFIG}).json()
    run_id = created["id"]
    res = client.delete(f"/api/v1/runs/{run_id}")
    # TestClient executes background tasks synchronously, so the loop may
    # complete (or fail due to missing tools in test env) before we cancel.
    # Accept 200 (cancelled/cancelling) or 400 (already terminal state).
    assert res.status_code in (200, 400), f"Unexpected status: {res.status_code} {res.text}"
    if res.status_code == 200:
        assert res.json()["status"] in ("cancelled", "cancelling")
    # Also verify the run still exists and can be retrieved
    get_res = client.get(f"/api/v1/runs/{run_id}")
    assert get_res.status_code == 200


# ---------------------------------------------------------------------------
# Agent messaging
# ---------------------------------------------------------------------------


def test_send_message_run_not_found(client: TestClient) -> None:
    res = client.post(
        "/api/v1/runs/nonexistent/agents/red_team/message",
        json={"message": "hello"},
    )
    assert res.status_code == 404


def test_send_message_invalid_agent(client: TestClient) -> None:
    created = client.post("/api/v1/runs", json={"config": VALID_CONFIG}).json()
    run_id = created["id"]
    res = client.post(
        f"/api/v1/runs/{run_id}/agents/hacker/message",
        json={"message": "hello"},
    )
    assert res.status_code == 400


def test_send_message_non_running_run(client: TestClient) -> None:
    """Messaging a run that isn't active (just cancelled) should return 400."""
    created = client.post("/api/v1/runs", json={"config": VALID_CONFIG}).json()
    run_id = created["id"]
    client.delete(f"/api/v1/runs/{run_id}")  # cancel it
    res = client.post(
        f"/api/v1/runs/{run_id}/agents/red_team/message",
        json={"message": "hello"},
    )
    assert res.status_code == 400


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------


def test_report_run_not_found(client: TestClient) -> None:
    res = client.get("/api/v1/runs/nonexistent/report")
    assert res.status_code == 404


def test_report_json(client: TestClient) -> None:
    created = client.post("/api/v1/runs", json={"config": VALID_CONFIG}).json()
    run_id = created["id"]
    # Cancel so it's in a terminal state
    client.delete(f"/api/v1/runs/{run_id}")
    res = client.get(f"/api/v1/runs/{run_id}/report?format=json")
    assert res.status_code == 200
    body = res.json()
    assert "run" in body
    assert "summary" in body
    assert "findings" in body


def test_report_markdown(client: TestClient) -> None:
    created = client.post("/api/v1/runs", json={"config": VALID_CONFIG}).json()
    run_id = created["id"]
    client.delete(f"/api/v1/runs/{run_id}")
    res = client.get(f"/api/v1/runs/{run_id}/report?format=markdown")
    assert res.status_code == 200
    assert "Crucible Security Report" in res.text
