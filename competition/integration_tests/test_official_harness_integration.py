"""Integration tests validating NeuroSymbioSeller inside the unmodified official starter-kit harness."""

from __future__ import annotations

import random
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
WORKSPACE_ROOT = PROJECT_ROOT.parent
OFFICIAL_KIT_DIR = WORKSPACE_ROOT / "ps2-selling-to-machines-no-rezolve" / "ps2-selling-to-machines"

if str(OFFICIAL_KIT_DIR) not in sys.path:
    sys.path.insert(0, str(OFFICIAL_KIT_DIR))
if str(PROJECT_ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "backend"))

import buyers  # type: ignore  # noqa: E402
import evaluate  # type: ignore  # noqa: E402
import harness  # type: ignore  # noqa: E402
from seller_agent import NeuroSymbioSeller  # noqa: E402


def test_official_harness_zero_violations_on_30_scenarios():
    """Verify 0 policy violations and 0 truthfulness violations inside official harness.run_negotiation."""
    store = harness.load_store()
    policy = harness.load_policy()
    scenarios = buyers.make_scenarios(store, policy, 30, seed=123, buyers=buyers.BUYERS)
    results, _, times = evaluate.run(NeuroSymbioSeller, scenarios, buyers.BUYERS, store, policy, workers=1)
    summary = evaluate.summarise(results)
    assert summary["policy"] == 0
    assert summary["truth"] == 0
    assert summary["feasible_deal_rate"] >= 0.90
    assert all(r["rounds"] <= policy["max_rounds"] for r in results)
    assert (sum(times) / len(times)) * 1000.0 < 500.0


def test_official_stdlib_fallback_cartloom_without_ortools(monkeypatch):
    """Ensure seller still completes official negotiations even if ortools is unavailable."""
    import app.modules.cartloom.optimizer as cart_mod

    monkeypatch.setattr(cart_mod, "ORTOOLS_AVAILABLE", False)
    store = harness.load_store()
    policy = harness.load_policy()
    sc = next(s for s in buyers.make_scenarios(store, policy, 15, seed=7) if len(s["items"]) >= 2)
    seller = NeuroSymbioSeller(store, policy, mcts_simulations=32)
    buyer = buyers.BUYERS[sc["buyer"]](sc, store, random.Random(sc["seed"]))
    res = harness.run_negotiation(seller, buyer, store, policy, sc["id"])
    assert res["violations"] == []
