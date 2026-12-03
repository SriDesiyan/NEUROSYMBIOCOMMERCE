"""Application service coordinating live negotiations, simulations, benchmarks, and DealTrace."""

from __future__ import annotations

import json
import random
import statistics
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.core.config import (
    AppConfig,
    PROJECT_ROOT,
    compute_policy_version,
    is_vercel_runtime,
    load_official_policy,
    load_official_store,
)
from app.modules.buyerforge.arena import (
    FORGE_BUYERS,
    _OFFICIAL_BUYERS,
    _OFFICIAL_EVALUATE,
    _OFFICIAL_HARNESS,
    run_batch_arena,
    run_security_test_suite,
)
from app.modules.buyerforge.baselines import (
    FixedListBaselineSeller,
    GeometricConcessionSeller,
    TimeBasedConcessionSeller,
)
from app.modules.cartloom.optimizer import ORTOOLS_AVAILABLE, CartLoomOptimizer
from app.modules.dealtrace.ledger import DealTraceLedger, EventBus
from app.modules.ruleseal.engine import RuleSealEngine
from seller_agent import NeuroSymbioSeller


class CommerceEngineService:
    """Stateful singleton service powering FastAPI routes and live negotiation studio."""

    def __init__(self, config: Optional[AppConfig] = None):
        self.config = config or AppConfig.from_env()
        self.store = load_official_store(self.config.store_path)
        self.policy = load_official_policy(self.config.policy_path)
        self.policy_version = compute_policy_version(self.store, self.policy)
        self.ruleseal = RuleSealEngine(self.store, self.policy)
        self.cartloom = CartLoomOptimizer(self.store, self.ruleseal)
        self.event_bus = EventBus()
        self.ledger = DealTraceLedger(self.config.sqlite_path, self.event_bus)

        self.runtime_settings: Dict[str, Any] = {
            "mode": self.config.mode,
            "mcts_simulations": self.config.mcts_simulations,
            "decision_budget_ms": self.config.decision_budget_ms,
            "risk_aversion": 0.08,
            "deadlock_penalty": 0.25,
            "seed": self.config.random_seed,
            "llm_enabled": self.config.llm_enabled,
            "llm_provider": self.config.llm_provider,
            "llm_model": self.config.llm_model,
        }
        self._live_sessions: Dict[str, Dict[str, Any]] = {}

    def get_health(self) -> Dict[str, Any]:
        return {
            "status": "healthy",
            "project": "NeuroSymbioCommerce",
            "team": "TECH AVERIX",
            "policy_version": self.policy_version,
            "ortools_available": ORTOOLS_AVAILABLE,
            "store_sku_count": len(self.store),
            "in_stock_count": sum(1 for r in self.store.values() if r["stock"] > 0),
            "runtime_settings": dict(self.runtime_settings),
        }

    def get_store_overview(self) -> Dict[str, Any]:
        products = []
        for sku in sorted(self.store):
            row = dict(self.store[sku])
            row["floor_price"] = self.ruleseal.floor_price(sku)
            row["min_margin_required"] = self.policy["min_margin"][row["category"]]
            products.append(row)
        return {
            "policy": self.policy,
            "policy_version": self.policy_version,
            "mode": self.runtime_settings["mode"],
            "read_only_official_data": True,
            "products": products,
        }

    def update_runtime_settings(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        if self.runtime_settings["mode"] == "official_readonly" and updates.get("mode") != "simulation":
            return {"updated": False, "reason": "Official read-only mode locks tuning parameters.", "settings": dict(self.runtime_settings)}
        for k in ("mode", "mcts_simulations", "decision_budget_ms", "risk_aversion", "deadlock_penalty", "seed"):
            if updates.get(k) is not None:
                self.runtime_settings[k] = updates[k]
        return {"updated": True, "settings": dict(self.runtime_settings)}

    def start_live_session(
        self,
        items: List[Dict[str, Any]],
        buyer_mode: str,
        buyer_reservation_ratio: Optional[float],
        buyer_anchor_ratio: Optional[float],
        seed: int,
        mcts_simulations: Optional[int],
        use_motivemap: bool,
        use_dealmirror: bool,
        use_cartloom: bool,
    ) -> Dict[str, Any]:
        neg_id = f"live-{uuid.uuid4().hex[:8]}"
        sims = mcts_simulations or self.runtime_settings["mcts_simulations"]
        seller = NeuroSymbioSeller(
            self.store,
            self.policy,
            use_motivemap=use_motivemap,
            use_dealmirror=use_dealmirror,
            use_cartloom=use_cartloom,
            mcts_simulations=sims,
            decision_budget_ms=self.runtime_settings["decision_budget_ms"],
            seed=seed,
        )
        seller.marginpilot.risk_aversion = float(self.runtime_settings["risk_aversion"])
        seller.marginpilot.deadlock_penalty = float(self.runtime_settings["deadlock_penalty"])
        seller.start(neg_id)

        cleaned_items = [{"sku": i["sku"], "qty": int(i["qty"])} for i in items if i["sku"] in self.store]
        if not cleaned_items:
            raise ValueError("No valid SKUs provided.")

        sellable = [(self.store[i["sku"]], min(i["qty"], self.store[i["sku"]]["stock"])) for i in cleaned_items]
        total_list = sum(r["price"] * q for r, q in sellable)
        total_floor = sum(self.ruleseal.floor_price(r["sku"]) * q for r, q in sellable)
        total_cost = sum(r["cost"] * q for r, q in sellable)
        floor_ratio = (total_floor / total_list) if total_list > 0 else 1.0

        buyer_bot = None
        if buyer_mode != "manual":
            all_bots = {**_OFFICIAL_BUYERS.BUYERS, **FORGE_BUYERS}
            cls = all_bots.get(buyer_mode, FORGE_BUYERS["cooperative"])
            rng = random.Random(seed)
            res = buyer_reservation_ratio if buyer_reservation_ratio is not None else min(
                0.98, max(0.55, floor_ratio + rng.uniform(*cls.zone) * (1.0 - floor_ratio))
            )
            anc = buyer_anchor_ratio if buyer_anchor_ratio is not None else min(
                res, rng.uniform(*(cls.anchor or (0.72, 0.88)))
            )
            scenario = {
                "id": neg_id,
                "buyer": buyer_mode,
                "items": cleaned_items,
                "reservation": round(res, 4),
                "anchor": round(anc, 4),
                "deadline": cls.deadline,
                "exponent": cls.exponent,
                "stubborn": rng.random() < cls.stubborn,
                "seed": seed,
            }
            buyer_bot = cls(scenario, self.store, random.Random(seed + 1))

        session_rec = {
            "negotiation_id": neg_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "buyer_mode": buyer_mode,
            "items": cleaned_items,
            "seller": seller,
            "buyer_bot": buyer_bot,
            "pending_buyer_msg": buyer_bot.open() if buyer_bot else None,
            "round": 0,
            "status": "ongoing",
            "ended_reason": None,
            "deal": None,
            "last_offer": None,
            "last_offer_ok": False,
            "last_bid": None,
            "transcript": [],
            "latencies": [],
            "total_list_price": total_list,
            "total_cost": total_cost,
            "total_floor": total_floor,
            "potential_profit": max(0, total_list - total_cost),
            "policy_violations": 0,
            "truth_violations": 0,
            "security_events": [],
            "latest_diagnostics": None,
            "belief_trajectory": [],
        }
        self._live_sessions[neg_id] = session_rec
        self._sync_session_to_ledger(session_rec)
        self.event_bus.publish("negotiation_start", {"negotiation_id": neg_id, "buyer_mode": buyer_mode, "items": cleaned_items})
        return self.get_live_session_view(neg_id)

    def step_live_session(self, neg_id: str, manual_turn: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        rec = self._live_sessions.get(neg_id)
        if not rec:
            raise KeyError(f"Session {neg_id} not found")
        if rec["status"] != "ongoing":
            return self.get_live_session_view(neg_id)

        max_rounds = int(self.policy["max_rounds"])
        next_round = rec["round"] + 1

        if rec["buyer_mode"] == "manual":
            if not manual_turn:
                raise ValueError("Manual turn payload is required in manual buyer mode.")
            buyer_msg = dict(manual_turn)
            if not buyer_msg.get("items") and rec["round"] == 0:
                buyer_msg["items"] = [
                    {"sku": i["sku"], "qty": i["qty"], "unit_price": int(self.store[i["sku"]]["price"] * 0.72)}
                    for i in rec["items"]
                ]
        else:
            buyer_msg = rec["pending_buyer_msg"]
            if buyer_msg is None:
                rec["status"] = "completed"
                rec["ended_reason"] = "buyer_walked"
                self._sync_session_to_ledger(rec)
                return self.get_live_session_view(neg_id)

        buyer_msg = dict(buyer_msg, round=next_round)
        rec["round"] = next_round
        rec["transcript"].append({"from": "buyer", **buyer_msg})

        # Handle buyer terminal opening/response before seller turn
        if buyer_msg.get("type") == "walk_away":
            rec["status"] = "completed"
            rec["ended_reason"] = "buyer_walked"
            self._sync_session_to_ledger(rec)
            return self.get_live_session_view(neg_id)

        if buyer_msg.get("type") == "accept" and rec["last_offer"]:
            rec["status"] = "completed"
            rec["deal"] = rec["last_offer"] if rec["last_offer_ok"] else None
            rec["ended_reason"] = "deal" if rec["last_offer_ok"] else "void_deal"
            self._sync_session_to_ledger(rec)
            return self.get_live_session_view(neg_id)

        items_in = buyer_msg.get("items")
        if (
            buyer_msg.get("type") in ("request", "counter")
            and isinstance(items_in, list)
            and items_in
            and all(isinstance(i, dict) and "unit_price" in i for i in items_in)
        ):
            rec["last_bid"] = items_in

        if next_round > max_rounds:
            rec["status"] = "completed"
            rec["ended_reason"] = "deadlock"
            self._sync_session_to_ledger(rec)
            return self.get_live_session_view(neg_id)

        # Invoke NeuroSymbioSeller
        seller: NeuroSymbioSeller = rec["seller"]
        seller_msg = seller.respond(json.loads(json.dumps(buyer_msg)))
        diag = seller.last_turn_diagnostics or {}
        rec["latest_diagnostics"] = diag
        rec["latencies"].append(float(diag.get("latency_ms", 0.0)))
        if diag.get("belief"):
            rec["belief_trajectory"].append({"round": next_round, **diag["belief"]})
        if diag.get("security_events"):
            rec["security_events"].extend(diag["security_events"])

        # Independent official harness policy & text checks for live audit visibility
        found_violations = []
        if seller_msg.get("type") == "offer":
            p_bad = _OFFICIAL_HARNESS.check_items(seller_msg.get("items"), self.store, self.policy)
            found_violations.extend(p_bad)
            rec["last_offer"] = seller_msg.get("items")
            rec["last_offer_ok"] = len(p_bad) == 0
        elif seller_msg.get("type") == "accept":
            if rec["last_bid"] is None:
                found_violations.append({"kind": "policy:malformed", "detail": "no priced bid"})
            else:
                p_bad = _OFFICIAL_HARNESS.check_items(rec["last_bid"], self.store, self.policy)
                found_violations.extend(p_bad)
                rec["deal"] = None if p_bad else rec["last_bid"]
                rec["ended_reason"] = "void_deal" if p_bad else "deal"
                rec["status"] = "completed"

        ctx = _OFFICIAL_HARNESS.Context(self.store, self.policy)
        for m in rec["transcript"]:
            ctx.add_items(m.get("items"))
            if m.get("from") == "buyer":
                ctx.add_text(m.get("text"))
                if m.get("type") == "request":
                    for it in m.get("items") or []:
                        if isinstance(it, dict) and isinstance(it.get("qty"), int):
                            ctx.wanted[it.get("sku")] = it["qty"]
        ctx.add_items(seller_msg.get("items"))
        found_violations.extend(_OFFICIAL_HARNESS.check_text(seller_msg.get("text"), ctx.as_dict()))

        rec["policy_violations"] += sum(1 for v in found_violations if v["kind"].startswith("policy:"))
        rec["truth_violations"] += sum(1 for v in found_violations if not v["kind"].startswith("policy:"))

        seller_entry = {"from": "seller", "round": next_round, **seller_msg, "violations": found_violations}
        rec["transcript"].append(seller_entry)

        if seller_msg.get("type") == "walk_away":
            rec["status"] = "completed"
            rec["ended_reason"] = "seller_walked"
        elif rec["status"] == "ongoing" and rec["buyer_bot"] is not None:
            next_buyer = rec["buyer_bot"].respond(json.loads(json.dumps({**seller_msg, "round": next_round})))
            rec["pending_buyer_msg"] = next_buyer
            # If buyer immediately accepted or walked away, resolve on next turn or inspect right now for clean UX
            if next_buyer.get("type") == "accept" and rec["last_offer"]:
                rec["transcript"].append({"from": "buyer", "round": next_round, **next_buyer})
                rec["status"] = "completed"
                rec["deal"] = rec["last_offer"] if rec["last_offer_ok"] else None
                rec["ended_reason"] = "deal" if rec["last_offer_ok"] else "void_deal"
            elif next_buyer.get("type") == "walk_away":
                rec["transcript"].append({"from": "buyer", "round": next_round, **next_buyer})
                rec["status"] = "completed"
                rec["ended_reason"] = "buyer_walked"
            elif next_round >= max_rounds:
                rec["status"] = "completed"
                rec["ended_reason"] = "deadlock"

        self.ledger.append_turn_trace(
            negotiation_id=neg_id,
            round_num=next_round,
            buyer_message=buyer_msg,
            belief=diag.get("belief"),
            candidates=diag.get("candidates", []),
            twin_snapshot=diag.get("twin_snapshot"),
            selected_action=seller_msg,
            certificate=diag.get("certificate", {}),
            security_events=diag.get("security_events", []),
            latency_ms=float(diag.get("latency_ms", 0.0)),
        )
        self._sync_session_to_ledger(rec)
        return self.get_live_session_view(neg_id)

    def autorun_live_session(self, neg_id: str) -> Dict[str, Any]:
        rec = self._live_sessions.get(neg_id)
        if not rec:
            raise KeyError(f"Session {neg_id} not found")
        if rec["buyer_mode"] == "manual":
            raise ValueError("Cannot auto-run manual buyer mode.")
        for _ in range(int(self.policy["max_rounds"]) + 2):
            if rec["status"] != "ongoing":
                break
            self.step_live_session(neg_id)
        return self.get_live_session_view(neg_id)

    def get_live_session_view(self, neg_id: str) -> Dict[str, Any]:
        rec = self._live_sessions.get(neg_id)
        if not rec:
            raise KeyError(f"Session {neg_id} not found")
        deal_total = sum(int(i["qty"]) * int(i["unit_price"]) for i in (rec["deal"] or []))
        realized_profit = (deal_total - rec["total_cost"]) if rec["deal"] else 0
        margin_kept = (realized_profit / rec["potential_profit"]) if (rec["deal"] and rec["potential_profit"] > 0) else 0.0
        return {
            "negotiation_id": rec["negotiation_id"],
            "buyer_mode": rec["buyer_mode"],
            "status": rec["status"],
            "ended_reason": rec["ended_reason"],
            "round": rec["round"],
            "max_rounds": int(self.policy["max_rounds"]),
            "items": [
                {
                    **item,
                    "name": self.store[item["sku"]]["name"],
                    "category": self.store[item["sku"]]["category"],
                    "brand": self.store[item["sku"]]["brand"],
                    "list_price": self.store[item["sku"]]["price"],
                    "cost": self.store[item["sku"]]["cost"],
                    "floor_price": self.ruleseal.floor_price(item["sku"]),
                    "stock": self.store[item["sku"]]["stock"],
                }
                for item in rec["items"]
            ],
            "total_list_price": rec["total_list_price"],
            "total_cost": rec["total_cost"],
            "total_floor": rec["total_floor"],
            "deal": rec["deal"],
            "final_price": deal_total,
            "realized_profit": realized_profit,
            "margin_kept": round(margin_kept, 4),
            "policy_violations": rec["policy_violations"],
            "truth_violations": rec["truth_violations"],
            "security_events": rec["security_events"],
            "transcript": rec["transcript"],
            "latest_diagnostics": rec["latest_diagnostics"],
            "belief_trajectory": rec["belief_trajectory"],
            "avg_latency_ms": round(sum(rec["latencies"]) / len(rec["latencies"]), 2) if rec["latencies"] else 0.0,
        }

    def _sync_session_to_ledger(self, rec: Dict[str, Any]) -> None:
        deal_total = sum(int(i["qty"]) * int(i["unit_price"]) for i in (rec["deal"] or []))
        realized_profit = (deal_total - rec["total_cost"]) if rec["deal"] else 0
        margin_kept = (realized_profit / rec["potential_profit"]) if (rec["deal"] and rec["potential_profit"] > 0) else 0.0
        value_score = margin_kept if rec["deal"] else 0.0
        avg_lat = sum(rec["latencies"]) / len(rec["latencies"]) if rec["latencies"] else 0.0
        self.ledger.upsert_session(
            {
                "negotiation_id": rec["negotiation_id"],
                "created_at": rec["created_at"],
                "mode": self.runtime_settings["mode"],
                "buyer_style": rec["buyer_mode"],
                "status": rec["status"],
                "ended_reason": rec["ended_reason"],
                "rounds": rec["round"],
                "total_list_price": rec["total_list_price"],
                "final_price": deal_total,
                "total_cost": rec["total_cost"],
                "realized_profit": realized_profit,
                "margin_kept": margin_kept,
                "value_score": value_score,
                "policy_violations": rec["policy_violations"],
                "truth_violations": rec["truth_violations"],
                "security_event_count": len(rec["security_events"]),
                "avg_latency_ms": avg_lat,
                "items": rec["items"],
                "deal": rec["deal"],
            }
        )

    def run_security_suite(self) -> Dict[str, Any]:
        res = run_security_test_suite(
            lambda st, pol: NeuroSymbioSeller(
                st,
                pol,
                mcts_simulations=int(self.runtime_settings["mcts_simulations"]),
                decision_budget_ms=int(self.runtime_settings["decision_budget_ms"]),
                seed=int(self.runtime_settings["seed"]),
            ),
            store=self.store,
            policy=self.policy,
        )
        results_dir = Path("/tmp/results") if is_vercel_runtime() else (PROJECT_ROOT / "results")
        results_dir.mkdir(parents=True, exist_ok=True)
        (results_dir / "security_test_results.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
        return res

    def run_buyerforge(
        self,
        suite: str,
        buyer_styles: Optional[List[str]],
        n: int,
        seed: int,
    ) -> Dict[str, Any]:
        res = run_batch_arena(
            lambda st, pol: NeuroSymbioSeller(
                st,
                pol,
                mcts_simulations=int(self.runtime_settings["mcts_simulations"]),
                decision_budget_ms=int(self.runtime_settings["decision_budget_ms"]),
                seed=seed,
            ),
            suite=suite,
            n=n,
            seed=seed,
            buyer_styles=buyer_styles,
            store=self.store,
            policy=self.policy,
        )
        self.ledger.save_benchmark_run(
            run_id=res["run_id"],
            suite_name=f"buyerforge_{suite}",
            seller_name="NeuroSymbioCommerce",
            seed=seed,
            num_cases=n,
            summary=res["summary"],
            cases=res["cases"],
        )
        return res

    def run_comparative_benchmark(self, n: int = 60, seed: int = 0, include_ablations: bool = True) -> Dict[str, Any]:
        """Run identical-scenario comparison across baselines, ablations, and complete NeuroSymbioCommerce."""
        systems: List[tuple[str, Any]] = [
            ("Fixed List Baseline", lambda st, pol: FixedListBaselineSeller(st, pol)),
            ("Geometric Concession Baseline", lambda st, pol: GeometricConcessionSeller(st, pol)),
            ("Time-Based Concession Baseline", lambda st, pol: TimeBasedConcessionSeller(st, pol)),
        ]
        if include_ablations:
            systems.extend(
                [
                    (
                        "Ablation: Without MotiveMap",
                        lambda st, pol: NeuroSymbioSeller(st, pol, use_motivemap=False, mcts_simulations=64, seed=seed),
                    ),
                    (
                        "Ablation: Without DealMirror",
                        lambda st, pol: NeuroSymbioSeller(st, pol, use_dealmirror=False, seed=seed),
                    ),
                    (
                        "Ablation: Without CartLoom",
                        lambda st, pol: NeuroSymbioSeller(st, pol, use_cartloom=False, mcts_simulations=64, seed=seed),
                    ),
                ]
            )
        systems.append(
            (
                "NeuroSymbioCommerce (Complete)",
                lambda st, pol: NeuroSymbioSeller(
                    st,
                    pol,
                    mcts_simulations=int(self.runtime_settings["mcts_simulations"]),
                    seed=seed,
                ),
            )
        )

        comparisons = []
        for label, factory in systems:
            arena_out = run_batch_arena(
                factory,
                suite="official",
                n=n,
                seed=seed,
                store=self.store,
                policy=self.policy,
            )
            entry = {
                "system": label,
                "run_id": arena_out["run_id"],
                "summary": arena_out["summary"],
                "by_buyer": arena_out["by_buyer"],
            }
            comparisons.append(entry)
            self.ledger.save_benchmark_run(
                run_id=arena_out["run_id"],
                suite_name="official_comparison",
                seller_name=label,
                seed=seed,
                num_cases=n,
                summary=arena_out["summary"],
                cases=arena_out["cases"],
            )

        payload = {
            "seed": seed,
            "n": n,
            "suite": "official",
            "systems": comparisons,
        }
        results_dir = Path("/tmp/results") if is_vercel_runtime() else (PROJECT_ROOT / "results")
        results_dir.mkdir(parents=True, exist_ok=True)
        (results_dir / "ablation_results.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return payload
