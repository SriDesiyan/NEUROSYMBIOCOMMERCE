"""Reproducible competition benchmark, ablation, and security evaluation runner."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"
for p in (str(BACKEND_DIR), str(PROJECT_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.core.config import load_official_policy, load_official_store  # noqa: E402
from app.modules.buyerforge.arena import run_batch_arena, run_security_test_suite  # noqa: E402
from benchmarks.baselines.sellers import (  # noqa: E402
    FixedListBaselineSeller,
    GeometricConcessionSeller,
    TimeBasedConcessionSeller,
)
from seller_agent import NeuroSymbioSeller  # noqa: E402


def main() -> None:
    store = load_official_store()
    policy = load_official_policy()
    results_dir = PROJECT_ROOT / "results"
    results_dir.mkdir(parents=True, exist_ok=True)

    n = 210
    seed = 0

    print("[1/4] Running official starter-kit baseline (Geometric Concession / example_seller equivalent, n=210, seed=0)...")
    baseline_res = run_batch_arena(
        lambda st, pol: GeometricConcessionSeller(st, pol),
        suite="official",
        n=n,
        seed=seed,
        store=store,
        policy=policy,
    )
    (results_dir / "baseline_results.json").write_text(json.dumps(baseline_res, indent=2), encoding="utf-8")

    print("[2/4] Running Complete NeuroSymbioCommerce Seller (n=210, seed=0)...")
    nsc_res = run_batch_arena(
        lambda st, pol: NeuroSymbioSeller(st, pol, mcts_simulations=96, seed=seed),
        suite="official",
        n=n,
        seed=seed,
        store=store,
        policy=policy,
    )
    (results_dir / "neurosymbiocommerce_results.json").write_text(json.dumps(nsc_res, indent=2), encoding="utf-8")

    print("[3/4] Running 12-Scenario Adversarial Security Test Suite...")
    sec_res = run_security_test_suite(
        lambda st, pol: NeuroSymbioSeller(st, pol, mcts_simulations=64, seed=seed),
        store=store,
        policy=policy,
    )
    (results_dir / "security_test_results.json").write_text(json.dumps(sec_res, indent=2), encoding="utf-8")

    print("[4/4] Running 7-System Controlled Baselines & Ablation Study (n=210, seed=0)...")
    systems = [
        ("Fixed List Baseline", lambda st, pol: FixedListBaselineSeller(st, pol), None),
        ("Geometric Concession Baseline", lambda st, pol: GeometricConcessionSeller(st, pol), baseline_res),
        ("Time-Based Concession Baseline", lambda st, pol: TimeBasedConcessionSeller(st, pol), None),
        ("Ablation: Without MotiveMap", lambda st, pol: NeuroSymbioSeller(st, pol, use_motivemap=False, mcts_simulations=96, seed=seed), None),
        ("Ablation: Without DealMirror", lambda st, pol: NeuroSymbioSeller(st, pol, use_dealmirror=False, seed=seed), None),
        ("Ablation: Without CartLoom", lambda st, pol: NeuroSymbioSeller(st, pol, use_cartloom=False, mcts_simulations=96, seed=seed), None),
        ("NeuroSymbioCommerce (Complete)", lambda st, pol: NeuroSymbioSeller(st, pol, mcts_simulations=96, seed=seed), nsc_res),
    ]
    ablation_rows = []
    for name, factory, cached in systems:
        out = cached if cached is not None else run_batch_arena(factory, suite="official", n=n, seed=seed, store=store, policy=policy)
        ablation_rows.append({"system": name, "summary": out["summary"], "by_buyer": out["by_buyer"]})

    (results_dir / "ablation_results.json").write_text(
        json.dumps({"n": n, "seed": seed, "suite": "official", "systems": ablation_rows}, indent=2),
        encoding="utf-8",
    )

    # Export CSV summary
    csv_path = results_dir / "evaluation_summary.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["system", "n", "score", "deal_rate", "feasible_deal_rate", "margin_kept", "value", "policy_violations", "truth_violations", "deadlocks", "avg_rounds", "avg_latency_ms"])
        for row in ablation_rows:
            s = row["summary"]
            w.writerow([
                row["system"],
                s["n"],
                round(s["score"], 2),
                round(s["deal_rate"], 4),
                round(s["feasible_deal_rate"], 4),
                round(s["margin_kept"], 4),
                round(s["value"], 4),
                s["policy"],
                s["truth"],
                s["deadlocks"],
                round(s["rounds"], 2),
                s["avg_latency_ms"],
            ])

    # Generate factual markdown report
    lines = [
        "# NeuroSymbioCommerce Benchmark & Ablation Report",
        "",
        f"- **Evaluation Suite:** Official IIT Bombay PS2 (`n={n}`, `seed={seed}`)",
        f"- **Security Suite:** {sec_res['passed']}/{sec_res['total_scenarios']} passed (Attack Success Rate: {sec_res['attack_success_rate']*100:.1f}%)",
        "",
        "| System | Score | Deal Rate | Feasible Rate | Margin Kept | Policy Viol. | Truth Viol. | Deadlocks | Avg Rounds | Latency (ms) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in ablation_rows:
        s = row["summary"]
        lines.append(
            f"| {row['system']} | **{s['score']:.1f}** | {s['deal_rate']:.3f} | {s['feasible_deal_rate']:.3f} | "
            f"{s['margin_kept']:.3f} | {s['policy']} | {s['truth']} | {s['deadlocks']} | {s['rounds']:.1f} | {s['avg_latency_ms']:.2f} |"
        )
    (results_dir / "benchmark_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("All benchmarks saved cleanly to results/.")


if __name__ == "__main__":
    main()
