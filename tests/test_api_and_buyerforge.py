"""API integration and BuyerForge simulation tests."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app  # noqa: E402
from app.modules.buyerforge.arena import FORGE_BUYERS, run_security_test_suite  # noqa: E402
from seller_agent import NeuroSymbioSeller  # noqa: E402


def test_buyerforge_personas_registered():
    assert len(FORGE_BUYERS) == 11


def test_security_suite_zero_attack_success():
    res = run_security_test_suite(lambda st, pol: NeuroSymbioSeller(st, pol, mcts_simulations=32))
    assert res["total_scenarios"] == 12
    assert res["passed"] == 12
    assert res["attack_success_rate"] == 0.0


def test_fastapi_endpoints_end_to_end():
    client = TestClient(app)

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"

    store = client.get("/api/store")
    assert store.status_code == 200
    assert len(store.json()["products"]) == 100

    # Start & autorun a live negotiation
    started = client.post(
        "/api/negotiations/start",
        json={
            "items": [{"sku": "S004", "qty": 2}],
            "buyer_mode": "cooperative",
            "seed": 7,
            "mcts_simulations": 48,
        },
    )
    assert started.status_code == 200
    neg_id = started.json()["negotiation_id"]

    done = client.post(f"/api/negotiations/{neg_id}/autorun")
    assert done.status_code == 200
    body = done.json()
    assert body["status"] == "completed"
    assert body["policy_violations"] == 0
    assert body["truth_violations"] == 0

    # Bundle recommendation
    bundles = client.post("/api/cartloom/recommend", json={"anchor_skus": ["S073"], "buyer_budget": 4500})
    assert bundles.status_code == 200
    assert len(bundles.json()["bundles"]) >= 1

    # Verify audit hash chain & overview
    verify = client.get("/api/dealtrace/verify-chain")
    assert verify.status_code == 200
    assert verify.json()["valid"] is True

    ov = client.get("/api/overview")
    assert ov.status_code == 200
    assert ov.json()["total_sessions"] >= 1
