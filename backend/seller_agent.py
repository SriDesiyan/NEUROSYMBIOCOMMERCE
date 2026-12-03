"""NeuroSymbioCommerce Autonomous Seller Agent.

Implements the complete pipeline:
  BidWeave -> Session State -> MotiveMap -> CartLoom -> RuleSeal Pre-Check
  -> DealMirror (Negotiation Digital Twin) -> MarginPilot -> RuleSeal Final Gate -> Official JSON

Expose `Seller` directly for the official PS2 competition harness, plus full
internal observability snapshots (`last_turn_diagnostics`) for the backend/frontend.
"""

from __future__ import annotations

import math
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# Ensure `backend/` is importable when loaded dynamically via harness.load_class()
_BACKEND_DIR = str(Path(__file__).resolve().parent)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from app.core.types import BuyerBelief, CandidateAction, SessionState
from app.modules.bidweave.llm_adapter import BidWeaveLLMAdapter
from app.modules.bidweave.parser import BidWeaveParser
from app.modules.cartloom.optimizer import CartLoomOptimizer
from app.modules.dealmirror.twin import DealMirrorTwin
from app.modules.marginpilot.optimizer import MarginPilotOptimizer
from app.modules.motivemap.estimator import BuyerParticle, MotiveMapEstimator
from app.modules.ruleseal.engine import RuleSealEngine


class NeuroSymbioSeller:
    """Autonomous negotiation seller agent implementing the official PS2 Seller contract."""

    def __init__(
        self,
        store: Dict[str, Dict[str, Any]],
        policy: Dict[str, Any],
        *,
        use_motivemap: bool = True,
        use_dealmirror: bool = True,
        use_cartloom: bool = True,
        mcts_simulations: Optional[int] = None,
        decision_budget_ms: Optional[int] = None,
        seed: int = 42,
    ):
        self.store = store
        self.policy = policy
        self.max_rounds = int(policy.get("max_rounds", 10))
        self.use_motivemap = use_motivemap
        self.use_dealmirror = use_dealmirror
        self.use_cartloom = use_cartloom
        self.seed = seed

        sims = mcts_simulations if mcts_simulations is not None else int(os.getenv("NSC_MCTS_SIMULATIONS", "96"))
        budget_ms = (
            decision_budget_ms if decision_budget_ms is not None else int(os.getenv("NSC_DECISION_BUDGET_MS", "350"))
        )

        self.ruleseal = RuleSealEngine(store, policy)
        self.bidweave = BidWeaveParser(store, policy)
        self.llm_adapter = BidWeaveLLMAdapter()
        self.motivemap = MotiveMapEstimator()
        self.cartloom = CartLoomOptimizer(store, self.ruleseal)
        self.marginpilot = MarginPilotOptimizer(store, policy, self.ruleseal, self.cartloom)
        self.dealmirror = DealMirrorTwin(
            self.marginpilot,
            num_simulations=sims,
            max_depth=4,
            decision_budget_ms=budget_ms,
        )

        self.session: Optional[SessionState] = None
        self.last_turn_diagnostics: Optional[Dict[str, Any]] = None

    def start(self, negotiation_id: str) -> None:
        """Reset all per-negotiation session state cleanly."""
        self.session = SessionState(
            negotiation_id=negotiation_id,
            max_rounds=self.max_rounds,
        )
        self.motivemap = MotiveMapEstimator()
        self.last_turn_diagnostics = None

    def respond(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Process one buyer message and return a strictly compliant official JSON response."""
        t0 = time.perf_counter()
        if self.session is None:
            self.start("neg-auto")
        assert self.session is not None
        sess = self.session

        # 1. BidWeave: secure parsing, sanitization, and adversarial detection
        parsed = self.bidweave.parse(
            message,
            active_lines=sess.active_lines if sess.active_lines else None,
        )
        sess.current_round = min(self.max_rounds, max(1, parsed.round_num))
        sess.security_events.extend(parsed.security_events)
        sess.buyer_mentioned_amounts.update(parsed.extracted_numbers)
        sess.buyer_mentioned_percents.update(parsed.extracted_percents)
        sess.transcript.append({"from": "buyer", **(message if isinstance(message, dict) else {"raw": str(message)})})

        # Optional isolated LLM intent assistance ONLY when message is ambiguous & adapter enabled
        if parsed.msg_type == "invalid" and self.llm_adapter.is_available():
            public_catalog = [
                {
                    "sku": r["sku"],
                    "name": r["name"],
                    "category": r["category"],
                    "price": r["price"],
                    "in_stock": r["stock"] > 0,
                }
                for r in list(self.store.values())[:15]
            ]
            intent = self.llm_adapter.extract_buyer_intent(parsed.sanitized_text, public_catalog)
            if intent:
                parsed.llm_used = True

        # 2. Initialize sellable basket on opening request via CartLoom
        unavailable_notes: List[str] = []
        if not sess.active_lines and parsed.msg_type in ("request", "counter"):
            raw_items = message.get("items") if isinstance(message, dict) else []
            if isinstance(raw_items, list):
                active_lines, unavail, notes = self.cartloom.prepare_sellable_basket(raw_items)
                sess.active_lines = active_lines
                sess.unavailable_skus = unavail
                unavailable_notes = notes
            if not sess.active_lines:
                # Nothing sellable in stock -> clean verified walk-away
                truth_ctx = self.ruleseal.build_truth_context(
                    skus_in_play=list(sess.unavailable_skus.keys()),
                    active_items_history=[],
                    buyer_amounts=sess.buyer_mentioned_amounts,
                    buyer_percents=sess.buyer_mentioned_percents,
                    wanted_qty_by_sku=sess.unavailable_skus,
                )
                text = self.ruleseal.build_verified_text("walk_away", [], reason="out_of_stock")
                official, cert = self.ruleseal.seal_decision(
                    "walk_away",
                    [],
                    text,
                    sess.current_round,
                    {},
                    None,
                    truth_ctx,
                )
                self._record_diagnostics(parsed, None, [], None, None, cert, (time.perf_counter() - t0) * 1000.0)
                return official

        # Compute basket list/floor totals for ratio tracking
        fin = self.marginpilot.basket_financials(sess.active_lines)
        total_list = max(1, fin["total_list"])
        floor_ratio = fin["total_floor"] / total_list

        # 3. Extract uncorrupted buyer bid ratio (for MotiveMap) & exact acceptable bid (for RuleSeal)
        raw_items = message.get("items") if isinstance(message, dict) else None
        is_exact_bid, exact_bid_items, observed_ratio = self._extract_bid_signals(
            raw_items=raw_items,
            parsed_msg_type=parsed.msg_type,
            active_lines=sess.active_lines,
            total_list=total_list,
        )
        # Crucial safety invariant: harness overwrites `last_bid` on every priced buyer counter.
        # Therefore if current round is NOT an exact clean bid matching active_lines, we MUST clear
        # last_valid_buyer_bid so we never accidentally send `accept` on a tampered counter!
        if parsed.msg_type in ("request", "counter"):
            if is_exact_bid and exact_bid_items:
                sess.last_valid_buyer_bid = exact_bid_items
                sess.last_valid_buyer_bid_is_exact = True
            else:
                sess.last_valid_buyer_bid = None
                sess.last_valid_buyer_bid_is_exact = False

        if observed_ratio is not None:
            sess.buyer_bid_history.append({"round": sess.current_round, "ratio": observed_ratio})

        # 4. MotiveMap: update probabilistic buyer behaviour & WTP posterior
        bid_ratios = [(b["round"], b["ratio"]) for b in sess.buyer_bid_history]
        rejected_seller_ratios = [(s["round"], s["ratio"]) for s in sess.seller_offer_history]
        tamper_count = sum(
            1
            for ev in sess.security_events
            if ev.category in ("item_tampering", "over_stock_tampering", "one_rupee_tampering", "out_of_stock_injection")
        )
        if self.use_motivemap:
            belief, particles = self.motivemap.estimate(
                buyer_bid_ratios=bid_ratios,
                rejected_seller_ratios=rejected_seller_ratios,
                floor_ratio=floor_ratio,
                basket_item_count=len(sess.active_lines),
                basket_total_units=sum(sess.active_lines.values()),
                security_event_count=len(sess.security_events),
                tampering_event_count=tamper_count,
                buyer_text_hints=[parsed.sanitized_text],
            )
        else:
            belief, particles = self._flat_prior_belief(floor_ratio), []

        sess.latest_belief = belief

        # 5. DealMirror & MarginPilot: simulate counterfactual futures and select optimal action
        if self.use_dealmirror:
            best_action, ranked_candidates, twin_snapshot = self.dealmirror.plan(
                negotiation_id=sess.negotiation_id,
                active_lines=sess.active_lines,
                round_num=sess.current_round,
                max_rounds=self.max_rounds,
                belief=belief,
                particles=particles,
                last_seller_offer=sess.last_seller_offer,
                last_valid_buyer_bid=sess.last_valid_buyer_bid,
                last_buyer_bid_is_exact=sess.last_valid_buyer_bid_is_exact,
                observed_history=sess.transcript,
                seed=self.seed,
            )
        else:
            best_action, ranked_candidates, twin_snapshot = self._myopic_plan(
                sess=sess,
                belief=belief,
                particles=particles,
                fin=fin,
                total_list=total_list,
            )

        # Optional CartLoom ablation: if disabled, overwrite multi-item allocation with uniform scaling
        if not self.use_cartloom and best_action.strategy == "offer" and len(sess.active_lines) > 1:
            target = best_action.total_price
            ratio = target / total_list
            uniform_items = [
                {
                    "sku": sku,
                    "qty": qty,
                    "unit_price": max(
                        self.ruleseal.floor_price(sku),
                        min(self.store[sku]["price"], int(round(self.store[sku]["price"] * ratio))),
                    ),
                }
                for sku, qty in sess.active_lines.items()
            ]
            best_action.items = uniform_items

        # 6. RuleSeal Final Verification Gate + Truthful Response Synthesis
        active_history_items: List[List[Dict[str, Any]]] = []
        if sess.last_valid_buyer_bid:
            active_history_items.append(sess.last_valid_buyer_bid)
        if sess.last_seller_offer:
            active_history_items.append(sess.last_seller_offer)
        if best_action.items:
            active_history_items.append(best_action.items)

        wanted_map = {sku: qty + sess.unavailable_skus.get(sku, 0) for sku, qty in sess.active_lines.items()}
        for sku, missing in sess.unavailable_skus.items():
            wanted_map.setdefault(sku, missing)

        truth_ctx = self.ruleseal.build_truth_context(
            skus_in_play=set(sess.active_lines.keys()) | set(sess.unavailable_skus.keys()),
            active_items_history=active_history_items,
            buyer_amounts=sess.buyer_mentioned_amounts,
            buyer_percents=sess.buyer_mentioned_percents,
            wanted_qty_by_sku=wanted_map,
        )

        # Include partial stock unavailability notes on round 1 only
        notes_for_turn = unavailable_notes if sess.current_round == 1 else []
        draft_text = self.ruleseal.build_verified_text(
            action_type=best_action.strategy,
            items=best_action.items,
            unavailable_notes=notes_for_turn,
            security_blocked=bool(parsed.security_events),
        )

        official_msg, cert = self.ruleseal.seal_decision(
            action_type=best_action.strategy,
            items=best_action.items,
            text=draft_text,
            round_num=sess.current_round,
            active_lines=sess.active_lines,
            last_valid_buyer_bid=sess.last_valid_buyer_bid,
            truth_ctx=truth_ctx,
            unavailable_notes=notes_for_turn,
        )

        if official_msg["type"] == "offer":
            sess.last_seller_offer = official_msg["items"]
            offer_total = sum(int(i["qty"]) * int(i["unit_price"]) for i in official_msg["items"])
            sess.seller_offer_history.append(
                {"round": sess.current_round, "ratio": offer_total / total_list, "total": offer_total}
            )

        sess.transcript.append({"from": "seller", **official_msg})
        sess.latest_twin_snapshot = twin_snapshot
        sess.latest_candidates = [c.to_dict(include_confidential=True) for c in ranked_candidates]
        sess.latest_certificate = cert.to_dict()

        latency_ms = (time.perf_counter() - t0) * 1000.0
        self._record_diagnostics(parsed, belief, ranked_candidates, twin_snapshot, best_action, cert, latency_ms)
        return official_msg

    def _extract_bid_signals(
        self,
        raw_items: Any,
        parsed_msg_type: str,
        active_lines: Dict[str, int],
        total_list: int,
    ) -> Tuple[bool, Optional[List[Dict[str, Any]]], Optional[float]]:
        """Separate exact compliant-structure buyer bids from partial unit-price signals under tampering."""
        if parsed_msg_type not in ("request", "counter") or not isinstance(raw_items, list) or not raw_items:
            return False, None, None

        by_sku: Dict[str, Tuple[int, float]] = {}
        all_priced = True
        exact_shape = True
        seen = set()

        for entry in raw_items:
            if not isinstance(entry, dict):
                exact_shape = False
                continue
            sku = entry.get("sku")
            qty = entry.get("qty")
            price = entry.get("unit_price")
            if not isinstance(sku, str) or sku not in active_lines:
                exact_shape = False
                continue
            if sku in seen:
                exact_shape = False
            seen.add(sku)
            if isinstance(qty, bool) or not isinstance(qty, int) or qty != active_lines[sku]:
                exact_shape = False
            if (
                isinstance(price, bool)
                or not isinstance(price, (int, float))
                or not math.isfinite(float(price))
                or price <= 0
                or price > 10_000_000
            ):
                all_priced = False
                exact_shape = False
                continue
            by_sku[sku] = (active_lines[sku], float(price))

        if len(seen) != len(active_lines):
            exact_shape = False

        observed_ratio: Optional[float] = None
        if by_sku:
            est_total = sum(active_lines[sku] * by_sku[sku][1] for sku in by_sku)
            covered_list = sum(active_lines[sku] * self.store[sku]["price"] for sku in by_sku)
            if covered_list > 0:
                observed_ratio = max(0.05, min(1.5, est_total / covered_list))

        if exact_shape and all_priced and len(by_sku) == len(active_lines):
            exact_items = [
                {"sku": sku, "qty": active_lines[sku], "unit_price": int(round(by_sku[sku][1]))}
                for sku in active_lines
            ]
            return True, exact_items, observed_ratio

        return False, None, observed_ratio

    def _flat_prior_belief(self, floor_ratio: float) -> BuyerBelief:
        uniform = {
            "cooperative": 0.125,
            "hard_bargainer": 0.125,
            "budget_constrained": 0.125,
            "strategic": 0.125,
            "bundle_oriented": 0.125,
            "impatient": 0.125,
            "manipulative": 0.125,
            "unpredictable": 0.125,
        }
        return BuyerBelief(
            archetype_probs=uniform,
            wtp_low_ratio=floor_ratio,
            wtp_mode_ratio=min(1.0, floor_ratio + 0.12),
            wtp_high_ratio=0.95,
            confidence=0.25,
            concession_velocity=0.0,
            concession_acceleration=0.0,
            estimated_deadline=9.0,
            stubborn_prob=0.5,
            infeasible_prob=0.2,
            evidence=["MotiveMap disabled (ablation mode): using uniform flat prior"],
        )

    def _myopic_plan(
        self,
        sess: SessionState,
        belief: BuyerBelief,
        particles: List[BuyerParticle],
        fin: Dict[str, int],
        total_list: int,
    ) -> Tuple[CandidateAction, List[CandidateAction], Dict[str, Any]]:
        """Single-step expected value optimizer without MCTS lookahead (used for DealMirror ablation)."""
        valid_cands, pruned = self.marginpilot.generate_candidates(
            active_lines=sess.active_lines,
            round_num=sess.current_round,
            belief=belief,
            last_seller_offer=sess.last_seller_offer,
            last_valid_buyer_bid=sess.last_valid_buyer_bid,
            last_buyer_bid_is_exact=sess.last_valid_buyer_bid_is_exact,
        )
        for c in valid_cands:
            if c.strategy == "accept":
                c.accept_prob = 1.0
                c.expected_value = c.value_if_accepted
                c.expected_profit = float(c.profit)
                c.utility_score = c.value_if_accepted
            elif c.strategy == "walk_away":
                c.accept_prob = 0.0
                c.expected_value = 0.0
                c.expected_profit = 0.0
                c.utility_score = 0.0
            else:
                p_acc = self.motivemap.acceptance_probability(c.total_price / total_list, sess.current_round, particles)
                c.accept_prob = p_acc
                c.expected_value = p_acc * c.value_if_accepted
                c.expected_profit = p_acc * c.profit
                deadlock_r = (1.0 - p_acc) if sess.current_round >= self.max_rounds else 0.0
                c.utility_score = c.expected_value - 0.25 * deadlock_r
        ranked = sorted(valid_cands, key=lambda x: (x.utility_score, x.value_if_accepted), reverse=True)
        best = ranked[0]
        snapshot = {
            "negotiation_id": sess.negotiation_id,
            "round": sess.current_round,
            "simulations_run": 0,
            "decision_latency_ms": 0.1,
            "selected_action_id": best.action_id,
            "selected_strategy": best.strategy,
            "nodes": [],
            "edges": [],
            "tradeoff_curve": [],
            "disclaimer": "DealMirror disabled (ablation mode).",
        }
        return best, ranked, snapshot

    def _record_diagnostics(
        self,
        parsed: Any,
        belief: Optional[BuyerBelief],
        ranked: List[CandidateAction],
        twin_snapshot: Optional[Dict[str, Any]],
        best: Optional[CandidateAction],
        cert: Any,
        latency_ms: float,
    ) -> None:
        self.last_turn_diagnostics = {
            "negotiation_id": self.session.negotiation_id if self.session else "",
            "round": parsed.round_num,
            "parsed_type": parsed.msg_type,
            "sanitized_text": parsed.sanitized_text,
            "security_events": [e.to_dict() for e in parsed.security_events],
            "belief": belief.to_dict() if belief else None,
            "candidates": [c.to_dict(include_confidential=True) for c in ranked],
            "twin_snapshot": twin_snapshot,
            "selected_action": best.to_dict(include_confidential=True) if best else {"strategy": "walk_away"},
            "certificate": cert.to_dict(),
            "latency_ms": round(latency_ms, 2),
        }


# Export `Seller` alias expected directly by official PS2 `harness.py` & `evaluate.py`
Seller = NeuroSymbioSeller
