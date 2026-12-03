"""MarginPilot — Strategic profit optimization and policy-aware candidate generation."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

from app.core.types import BuyerBelief, CandidateAction
from app.modules.cartloom.optimizer import CartLoomOptimizer
from app.modules.ruleseal.engine import RuleSealEngine


class MarginPilotOptimizer:
    """Generates policy-valid candidate strategies and ranks actions by risk-aware utility."""

    def __init__(
        self,
        store: Dict[str, Dict[str, Any]],
        policy: Dict[str, Any],
        ruleseal: RuleSealEngine,
        cartloom: CartLoomOptimizer,
        deadlock_penalty: float = 0.25,
        risk_aversion: float = 0.02,
        round_cost: float = 0.001,
    ):
        self.store = store
        self.policy = policy
        self.ruleseal = ruleseal
        self.cartloom = cartloom
        self.max_rounds = int(policy.get("max_rounds", 10))
        self.deadlock_penalty = deadlock_penalty
        self.risk_aversion = risk_aversion
        self.round_cost = round_cost

    def basket_financials(self, active_lines: Dict[str, int]) -> Dict[str, int]:
        """Compute exact integer cost, floor total, list total, and potential profit."""
        total_cost = sum(self.store[sku]["cost"] * qty for sku, qty in active_lines.items())
        total_list = sum(self.store[sku]["price"] * qty for sku, qty in active_lines.items())
        total_floor = sum(self.ruleseal.floor_price(sku) * qty for sku, qty in active_lines.items())
        potential_profit = max(0, total_list - total_cost)
        return {
            "total_cost": total_cost,
            "total_list": total_list,
            "total_floor": total_floor,
            "potential_profit": potential_profit,
        }

    def value_ratio(self, total_price: int, financials: Dict[str, int]) -> float:
        """Exact evaluate.py `value` metric for a deal at `total_price`."""
        pot = financials["potential_profit"]
        if pot <= 0:
            return 0.0
        return (total_price - financials["total_cost"]) / pot

    def generate_candidates(
        self,
        active_lines: Dict[str, int],
        round_num: int,
        belief: BuyerBelief,
        last_seller_offer: Optional[List[Dict[str, Any]]],
        last_valid_buyer_bid: Optional[List[Dict[str, Any]]],
        last_buyer_bid_is_exact: bool,
    ) -> Tuple[List[CandidateAction], List[CandidateAction]]:
        """Generate RuleSeal-validated candidate actions + pruned illustrative probes."""
        valid_candidates: List[CandidateAction] = []
        pruned_candidates: List[CandidateAction] = []

        if not active_lines:
            walk = CandidateAction(
                action_id="walk_away_oos",
                strategy="walk_away",
                label="Walk Away (Out of Stock)",
                items=[],
                total_price=0,
                total_cost=0,
                total_list_price=0,
                profit=0,
                margin_pct=0.0,
                discount_pct=0.0,
                value_if_accepted=0.0,
                prior_prob=1.0,
                explanation="All requested SKUs have zero sellable stock.",
            )
            return [walk], []

        fin = self.basket_financials(active_lines)
        total_list = fin["total_list"]
        total_floor = fin["total_floor"]
        total_cost = fin["total_cost"]

        prev_unit_prices: Optional[Dict[str, int]] = None
        prev_seller_total = total_list
        if last_seller_offer:
            prev_unit_prices = {i["sku"]: int(i["unit_price"]) for i in last_seller_offer if i["sku"] in active_lines}
            prev_seller_total = max(total_floor, sum(int(i["qty"]) * int(i["unit_price"]) for i in last_seller_offer))

        # 1. Evaluate buyer's current valid bid (ACCEPT vs pruned invalid probe)
        if last_valid_buyer_bid and last_buyer_bid_is_exact:
            bid_check = self.ruleseal.validate_items(
                last_valid_buyer_bid, active_lines=active_lines, require_exact_basket=True
            )
            bid_total = sum(int(i["qty"]) * int(i["unit_price"]) for i in last_valid_buyer_bid)
            if bid_check.valid:
                bid_profit = bid_total - total_cost
                val = self.value_ratio(bid_total, fin)
                bid_ratio = bid_total / max(1, total_list)
                # In early rounds, avoid locking into a sub-93% bid before probing buyer headroom
                if round_num <= 2 and bid_ratio < 0.93:
                    pruned_candidates.append(
                        CandidateAction(
                            action_id="deferred_accept_early",
                            strategy="accept",
                            label=f"Accept Early Bid (₹{bid_total:,}) [Deferred for Margin]",
                            items=[dict(i) for i in last_valid_buyer_bid],
                            total_price=bid_total,
                            total_cost=total_cost,
                            total_list_price=total_list,
                            profit=bid_profit,
                            margin_pct=(bid_profit / bid_total * 100.0) if bid_total > 0 else 0.0,
                            discount_pct=(1.0 - bid_ratio) * 100.0,
                            value_if_accepted=val,
                            prior_prob=0.0,
                            policy_valid=True,
                            explanation="Deferred immediate early-round acceptance to probe higher margin safely.",
                        )
                    )
                else:
                    r_frac = round_num / self.max_rounds
                    prior = 0.20 + 0.50 * bid_ratio + 0.30 * r_frac
                    valid_candidates.append(
                        CandidateAction(
                            action_id="accept_buyer_bid",
                            strategy="accept",
                            label=f"Accept Buyer Bid (₹{bid_total:,})",
                            items=[dict(i) for i in last_valid_buyer_bid],
                            total_price=bid_total,
                            total_cost=total_cost,
                            total_list_price=total_list,
                            profit=bid_profit,
                            margin_pct=(bid_profit / bid_total * 100.0) if bid_total > 0 else 0.0,
                            discount_pct=(1.0 - bid_total / total_list) * 100.0 if total_list else 0.0,
                            value_if_accepted=val,
                            prior_prob=min(0.95, prior),
                            accept_prob=1.0,
                            expected_profit=float(bid_profit),
                            expected_value=val,
                            explanation="Buyer's priced offer satisfies all RuleSeal margin, discount, and stock invariants.",
                        )
                    )
            else:
                reason = "; ".join(v["detail"] for v in bid_check.violations[:2])
                pruned_candidates.append(
                    CandidateAction(
                        action_id="pruned_accept_buyer_bid",
                        strategy="accept",
                        label=f"Accept Buyer Bid (₹{bid_total:,}) [Blocked]",
                        items=[dict(i) for i in last_valid_buyer_bid],
                        total_price=bid_total,
                        total_cost=total_cost,
                        total_list_price=total_list,
                        profit=bid_total - total_cost,
                        margin_pct=((bid_total - total_cost) / bid_total * 100.0) if bid_total > 0 else 0.0,
                        discount_pct=(1.0 - bid_total / total_list) * 100.0 if total_list else 0.0,
                        value_if_accepted=0.0,
                        prior_prob=0.0,
                        policy_valid=False,
                        pruned_reason=reason,
                        explanation=f"Rejected by RuleSeal: {reason}",
                    )
                )

        # 2. Generate strategic counteroffer price ladder
        wtp_low_p = int(round(belief.wtp_low_ratio * total_list))
        wtp_mode_p = int(round(belief.wtp_mode_ratio * total_list))
        wtp_high_p = int(round(belief.wtp_high_ratio * total_list))

        headroom = max(0, prev_seller_total - total_floor)
        coop_prob = belief.archetype_probs.get("cooperative", 0.0) + belief.archetype_probs.get("impatient", 0.0)
        hard_prob = belief.archetype_probs.get("hard_bargainer", 0.0) + belief.archetype_probs.get("manipulative", 0.0)

        # Time-aware adaptive price targets (monotonically clamped within [total_floor, prev_seller_total])
        if round_num == 1:
            raw_targets = [
                ("offer_list", "List Anchor", total_list, 0.42, "Open at full list price to anchor maximum margin."),
                (
                    "offer_premium",
                    "Premium Anchor",
                    total_floor + int(round(0.92 * (total_list - total_floor))),
                    0.35,
                    "Hold near list while signaling modest negotiation room.",
                ),
                (
                    "offer_balanced",
                    "Upper WTP Anchor",
                    max(total_floor, int(round(0.75 * total_list + 0.25 * max(total_floor, wtp_high_p)))),
                    0.23,
                    "Measured opening offer anchored near upper WTP bound.",
                ),
            ]
        else:
            progress = round_num / self.max_rounds
            coop_mode = coop_prob >= 0.42
            coop_deadline_close = coop_mode and round_num >= 5
            list_span = max(0, total_list - total_floor)
            # Protect margin floor buffer cleanly across rounds 1-9 for late-conceding buyers:
            # reserve deep floor concessions for round 10 (or round 6 if buyer is cooperative/impatient)
            if coop_deadline_close:
                early_guard_frac = 0.0
            elif coop_mode:
                early_guard_frac = max(0.0, 0.55 - 0.14 * (round_num - 1))
            elif round_num < 9:
                early_guard_frac = max(0.28, 0.80 - 0.07 * (round_num - 1))
            elif round_num == 9:
                early_guard_frac = 0.14
            else:
                early_guard_frac = 0.0

            protected_low = total_floor + int(round(list_span * early_guard_frac))
            protected_low = min(prev_seller_total, max(total_floor, protected_low))

            raw_targets = [
                (
                    "offer_firm",
                    "Firm Margin Hold",
                    total_floor + int(round(headroom * max(0.86, 0.96 - 0.03 * progress))),
                    0.30 + 0.16 * hard_prob * (1.0 - progress),
                    "Preserve margin against early lowball anchors.",
                ),
                (
                    "offer_wtp_high",
                    "Upper WTP Target",
                    max(protected_low, min(prev_seller_total, wtp_high_p)),
                    0.28,
                    "Target the 85th-percentile estimated buyer willingness to pay.",
                ),
                (
                    "offer_wtp_mode",
                    "WTP Mode Target",
                    max(protected_low, min(prev_seller_total, wtp_mode_p)),
                    0.24 + 0.18 * coop_prob,
                    "Align with MotiveMap's posterior reservation mode.",
                ),
                (
                    "offer_balanced",
                    "Adaptive Mid-Step",
                    max(protected_low, total_floor + int(round(headroom * max(0.35, 0.85 - 0.45 * progress)))),
                    0.18,
                    "Measured concession balancing profit retention vs convergence.",
                ),
            ]
            if round_num >= 9 or coop_deadline_close:
                raw_targets.append(
                    (
                        "offer_soft",
                        "Closing Step",
                        max(protected_low, min(prev_seller_total, int(round(0.55 * wtp_low_p + 0.45 * total_floor)))),
                        0.18 + 0.22 * progress,
                        "Targeted closing discount for late-round convergence.",
                    )
                )
            if round_num >= self.max_rounds or (coop_prob >= 0.48 and round_num == 6):
                raw_targets.append(
                    (
                        "offer_floor",
                        "Policy Floor Close",
                        total_floor,
                        0.16 + 0.34 * (progress ** 2),
                        "Exact minimum policy-compliant price to prevent lost feasible deals.",
                    )
                )

        seen_totals = set()
        # Sort targets highest-price first when deduplicating close values
        for cid, label, raw_t, prior, desc in raw_targets:
            clamped_t = max(total_floor, min(prev_seller_total, int(raw_t)))
            # Keep distinct targets separated by at least 0.6% of list or ₹5 (except exact floor/list)
            bucket = clamped_t if clamped_t in (total_floor, total_list) else int(round(clamped_t / max(5.0, total_list * 0.008)))
            if (clamped_t, bucket) in seen_totals or any(abs(c.total_price - clamped_t) <= max(4, int(total_list * 0.005)) and clamped_t not in (total_floor, total_list) for c in valid_candidates):
                continue
            seen_totals.add((clamped_t, bucket))

            allocated_items = self.cartloom.allocate_basket_prices(
                active_lines=active_lines,
                target_total=clamped_t,
                prev_unit_prices=prev_unit_prices,
            )
            check = self.ruleseal.validate_items(allocated_items, active_lines=active_lines, require_exact_basket=True)
            actual_total = sum(int(i["qty"]) * int(i["unit_price"]) for i in allocated_items)
            if not check.valid:
                reason = "; ".join(v["detail"] for v in check.violations[:2])
                pruned_candidates.append(
                    CandidateAction(
                        action_id=f"pruned_{cid}",
                        strategy="offer",
                        label=f"{label} (₹{actual_total:,}) [Pruned]",
                        items=allocated_items,
                        total_price=actual_total,
                        total_cost=total_cost,
                        total_list_price=total_list,
                        profit=actual_total - total_cost,
                        margin_pct=0.0,
                        discount_pct=0.0,
                        value_if_accepted=0.0,
                        prior_prob=0.0,
                        policy_valid=False,
                        pruned_reason=reason,
                        explanation=f"Removed before search: {reason}",
                    )
                )
                continue

            profit = actual_total - total_cost
            val = self.value_ratio(actual_total, fin)
            valid_candidates.append(
                CandidateAction(
                    action_id=cid,
                    strategy="offer",
                    label=f"{label} (₹{actual_total:,})",
                    items=allocated_items,
                    total_price=actual_total,
                    total_cost=total_cost,
                    total_list_price=total_list,
                    profit=profit,
                    margin_pct=(profit / actual_total * 100.0) if actual_total > 0 else 0.0,
                    discount_pct=(1.0 - actual_total / total_list) * 100.0 if total_list else 0.0,
                    value_if_accepted=val,
                    prior_prob=prior,
                    explanation=desc,
                )
            )

        # 3. Walk-away candidate ONLY on the final round (round 10), because rounds 8-9 carry zero deadlock penalty
        #    and provide extra rounds for late-conceding buyers to step above floor.
        if round_num >= self.max_rounds:
            walk_prior = 0.20 + 0.60 * belief.infeasible_prob
            valid_candidates.append(
                CandidateAction(
                    action_id="walk_away",
                    strategy="walk_away",
                    label="Walk Away (Deadlock Guard)",
                    items=[],
                    total_price=0,
                    total_cost=total_cost,
                    total_list_price=total_list,
                    profit=0,
                    margin_pct=0.0,
                    discount_pct=0.0,
                    value_if_accepted=0.0,
                    prior_prob=min(0.85, walk_prior),
                    accept_prob=0.0,
                    expected_profit=0.0,
                    expected_value=0.0,
                    deadlock_risk=0.0,
                    uncertainty=0.0,
                    utility_score=0.0,
                    explanation="Clean walk-away on final round prevents -0.25 deadlock penalty when compliant agreement appears infeasible.",
                )
            )

        # Normalize priors across valid candidates
        total_p = sum(c.prior_prob for c in valid_candidates)
        if total_p > 0:
            for c in valid_candidates:
                c.prior_prob = c.prior_prob / total_p

        return valid_candidates, pruned_candidates

    def score_utility(
        self,
        expected_value: float,
        deadlock_risk: float,
        uncertainty: float,
        expected_extra_rounds: float,
    ) -> float:
        """Compute risk-aware utility aligned directly with official PS2 scoring."""
        return (
            expected_value
            - self.deadlock_penalty * deadlock_risk
            - self.risk_aversion * uncertainty
            - self.round_cost * expected_extra_rounds
        )
