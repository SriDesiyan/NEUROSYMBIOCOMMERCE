"""CartLoom — Constrained product bundle & integer price-allocation optimizer.

Uses Google OR-Tools CP-SAT when installed to solve exact integer price allocation
across multi-item baskets and compatible bundle selection under inventory, margin,
discount, and budget constraints, with a pure-Python deterministic solver fallback.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

try:
    from ortools.sat.python import cp_model  # type: ignore
    ORTOOLS_AVAILABLE = True
except ImportError:
    cp_model = None
    ORTOOLS_AVAILABLE = False

from app.modules.ruleseal.engine import RuleSealEngine


# Complementary category synergy pairs grounded strictly in store.csv categories
_CATEGORY_SYNERGIES: Dict[str, Tuple[str, ...]] = {
    "footwear": ("apparel", "accessories", "bags"),
    "apparel": ("footwear", "accessories", "watches"),
    "bags": ("accessories", "electronics", "apparel"),
    "electronics": ("bags", "accessories"),
    "accessories": ("apparel", "bags", "watches"),
    "watches": ("apparel", "accessories"),
}


class CartLoomOptimizer:
    """Optimizes multi-SKU price allocation and policy-compliant bundle recommendations."""

    def __init__(self, store: Dict[str, Dict[str, Any]], ruleseal: RuleSealEngine):
        self.store = store
        self.ruleseal = ruleseal

    def prepare_sellable_basket(
        self,
        wanted_items: List[Dict[str, Any]],
    ) -> Tuple[Dict[str, int], Dict[str, int], List[str]]:
        """Filter requested items to available inventory and build honest partial-stock notes."""
        active_lines: Dict[str, int] = {}
        unavailable: Dict[str, int] = {}
        notes: List[str] = []

        for item in wanted_items:
            sku = item.get("sku")
            qty = item.get("qty")
            if not isinstance(sku, str) or sku not in self.store or not isinstance(qty, int) or qty < 1:
                continue
            row = self.store[sku]
            stock = row["stock"]
            if stock <= 0:
                unavailable[sku] = unavailable.get(sku, 0) + qty
                notes.append(f"{row['name']} ({sku}) is out of stock")
                continue
            sell_qty = min(qty, stock)
            active_lines[sku] = min(stock, active_lines.get(sku, 0) + sell_qty)
            if qty > stock:
                unavailable[sku] = qty - stock
                notes.append(f"we have {stock} in stock for {row['name']} ({sku})")

        return active_lines, unavailable, notes

    def allocate_basket_prices(
        self,
        active_lines: Dict[str, int],
        target_total: int,
        prev_unit_prices: Optional[Dict[str, int]] = None,
    ) -> List[Dict[str, Any]]:
        """Distribute target_total across basket SKUs respecting per-SKU floors, list caps, and monotonicity.

        Uses Google OR-Tools CP-SAT for multi-item integer allocation when available, with an
        exact deterministic proportional water-filling fallback.
        """
        if not active_lines:
            return []

        skus = list(active_lines.keys())
        bounds: List[Tuple[str, int, int, int]] = []  # (sku, qty, low, high)
        for sku in skus:
            qty = active_lines[sku]
            low = self.ruleseal.floor_price(sku)
            high = self.store[sku]["price"]
            if prev_unit_prices and sku in prev_unit_prices:
                high = min(high, max(low, int(prev_unit_prices[sku])))
            bounds.append((sku, qty, low, high))

        min_total = sum(qty * low for _, qty, low, _ in bounds)
        max_total = sum(qty * high for _, qty, _, high in bounds)
        clamped_target = max(min_total, min(max_total, int(round(target_total))))

        if len(bounds) == 1:
            sku, qty, low, high = bounds[0]
            unit_p = max(low, min(high, round(clamped_target / qty)))
            return [{"sku": sku, "qty": qty, "unit_price": int(unit_p)}]

        if ORTOOLS_AVAILABLE and cp_model is not None:
            solved = self._solve_allocation_cpsat(bounds, clamped_target)
            if solved is not None:
                return solved

        return self._solve_allocation_fallback(bounds, clamped_target)

    def _solve_allocation_cpsat(
        self,
        bounds: List[Tuple[str, int, int, int]],
        target_total: int,
    ) -> Optional[List[Dict[str, Any]]]:
        """Solve integer basket price allocation with Google OR-Tools CP-SAT."""
        model = cp_model.CpModel()
        p_vars = []
        abs_errs = []

        total_list = sum(qty * self.store[sku]["price"] for sku, qty, _, _ in bounds)
        desired_discount_ratio = max(0.0, 1.0 - (target_total / max(1, total_list)))

        for idx, (sku, qty, low, high) in enumerate(bounds):
            p = model.new_int_var(low, high, f"p_{idx}")
            p_vars.append(p)

            # Proportional fair price target per line for natural balanced discounts
            list_p = self.store[sku]["price"]
            fair_p = max(low, min(high, int(round(list_p * (1.0 - desired_discount_ratio)))))
            dev = model.new_int_var(0, high - low, f"dev_{idx}")
            model.add_abs_equality(dev, p - fair_p)
            abs_errs.append(dev)

        basket_sum = sum(qty * p for (_, qty, _, _), p in zip(bounds, p_vars))
        total_err = model.new_int_var(0, 1_000_000, "total_err")
        model.add_abs_equality(total_err, basket_sum - target_total)

        # Primary objective: match target_total closely; Secondary: balanced line discounts
        model.minimize(total_err * 1000 + sum(abs_errs))

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 0.02
        solver.parameters.num_search_workers = 1
        status = solver.solve(model)
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return None

        return [
            {"sku": sku, "qty": qty, "unit_price": int(solver.value(p))}
            for (sku, qty, _, _), p in zip(bounds, p_vars)
        ]

    def _solve_allocation_fallback(
        self,
        bounds: List[Tuple[str, int, int, int]],
        target_total: int,
    ) -> List[Dict[str, Any]]:
        """Pure-Python proportional water-filling fallback guaranteed within [low, high]."""
        min_total = sum(qty * low for _, qty, low, _ in bounds)
        max_total = sum(qty * high for _, qty, _, high in bounds)
        span = max(1, max_total - min_total)
        alpha = max(0.0, min(1.0, (target_total - min_total) / span))

        prices = [
            max(low, min(high, int(round(low + alpha * (high - low)))))
            for _, _, low, high in bounds
        ]
        # Iterative single-rupee adjustment to converge cleanly toward target_total
        current_total = sum(qty * p for (_, qty, _, _), p in zip(bounds, prices))
        for _ in range(150):
            diff = target_total - current_total
            if abs(diff) <= 1:
                break
            improved = False
            step_dir = 1 if diff > 0 else -1
            # Pick item whose qty best reduces remaining diff while staying in bounds
            candidates = [
                (abs(diff - step_dir * qty), idx)
                for idx, (_, qty, low, high) in enumerate(bounds)
                if low <= prices[idx] + step_dir <= high
            ]
            if not candidates:
                break
            _, best_idx = min(candidates)
            prices[best_idx] += step_dir
            current_total += step_dir * bounds[best_idx][1]
            improved = True
            if not improved:
                break

        return [
            {"sku": sku, "qty": qty, "unit_price": int(p)}
            for (sku, qty, _, _), p in zip(bounds, prices)
        ]

    def recommend_bundles(
        self,
        anchor_skus: List[str],
        buyer_budget: Optional[int] = None,
        max_bundle_items: int = 3,
    ) -> List[Dict[str, Any]]:
        """Generate policy-compliant complementary or substitute bundles using CP-SAT when available.

        Strictly relies on catalog attributes (category, brand, price, cost, stock) without
        fabricating unverified compatibility claims.
        """
        valid_anchors = [s for s in anchor_skus if s in self.store]
        if not valid_anchors:
            return []

        anchor_cats = {self.store[s]["category"] for s in valid_anchors}
        anchor_brands = {self.store[s]["brand"] for s in valid_anchors}
        target_cats = set(anchor_cats)
        for cat in anchor_cats:
            target_cats.update(_CATEGORY_SYNERGIES.get(cat, ()))

        # Candidate in-stock items (prioritizing requested in-stock, same-category substitute, complementary)
        candidates: List[Tuple[str, int, int, int, int]] = []  # (sku, list_p, floor_p, cost, score)
        for sku, row in sorted(self.store.items()):
            if row["stock"] <= 0:
                continue
            if sku in valid_anchors:
                relevance = 100
            elif row["category"] in anchor_cats:
                relevance = 55 + (15 if row["brand"] in anchor_brands else 0)
            elif row["category"] in target_cats:
                relevance = 40 + (15 if row["brand"] in anchor_brands else 0)
            else:
                continue
            floor_p = self.ruleseal.floor_price(sku)
            candidates.append((sku, row["price"], floor_p, row["cost"], relevance))

        if not candidates:
            return []

        # Keep top 20 highest-relevance & margin candidates for fast exact optimization
        candidates.sort(key=lambda x: (x[4], x[1] - x[3]), reverse=True)
        pool = candidates[:20]

        bundles: List[Dict[str, Any]] = []
        # Generate two bundle profiles: Value-Optimized (8% discount) and Budget-Friendly (near floor)
        for mode_label, discount_blend in (("Balanced Synergy Bundle", 0.35), ("Value-Maximized Bundle", 0.75)):
            selected = self._select_bundle_items(
                pool=pool,
                valid_anchors=valid_anchors,
                buyer_budget=buyer_budget,
                max_items=max_bundle_items,
                discount_blend=discount_blend,
            )
            if selected:
                total_price = sum(i["unit_price"] * i["qty"] for i in selected)
                total_cost = sum(self.store[i["sku"]]["cost"] * i["qty"] for i in selected)
                total_list = sum(self.store[i["sku"]]["price"] * i["qty"] for i in selected)
                profit = total_price - total_cost
                margin_pct = (profit / total_price * 100.0) if total_price > 0 else 0.0
                bundles.append(
                    {
                        "label": mode_label,
                        "solver": "ortools_cpsat" if ORTOOLS_AVAILABLE else "deterministic_knapsack",
                        "items": selected,
                        "total_price": total_price,
                        "total_list_price": total_list,
                        "total_cost": total_cost,
                        "profit": profit,
                        "margin_pct": round(margin_pct, 2),
                        "discount_pct": round((1.0 - total_price / total_list) * 100.0, 2) if total_list else 0.0,
                        "rationale": (
                            f"Pairs complementary in-stock items across {', '.join(sorted({self.store[i['sku']]['category'] for i in selected}))} "
                            f"within policy floors."
                        ),
                    }
                )
        return bundles

    def _select_bundle_items(
        self,
        pool: List[Tuple[str, int, int, int, int]],
        valid_anchors: List[str],
        buyer_budget: Optional[int],
        max_items: int,
        discount_blend: float,
    ) -> List[Dict[str, Any]]:
        priced_pool = []
        for sku, list_p, floor_p, cost, rel in pool:
            offer_p = max(floor_p, int(round(list_p - discount_blend * (list_p - floor_p))))
            profit = offer_p - cost
            priced_pool.append((sku, offer_p, profit, rel))

        if ORTOOLS_AVAILABLE and cp_model is not None:
            model = cp_model.CpModel()
            chosen = [model.new_bool_var(f"b_{i}") for i in range(len(priced_pool))]
            model.add(sum(chosen) >= 1)
            model.add(sum(chosen) <= max_items)

            # Force in-stock anchor SKUs into the bundle when affordable
            for idx, (sku, offer_p, _, _) in enumerate(priced_pool):
                if sku in valid_anchors and (buyer_budget is None or offer_p <= buyer_budget):
                    model.add(chosen[idx] == 1)

            if buyer_budget is not None and buyer_budget > 0:
                model.add(sum(chosen[i] * priced_pool[i][1] for i in range(len(priced_pool))) <= buyer_budget)

            # Maximize combined profit + relevance
            model.maximize(
                sum(chosen[i] * (priced_pool[i][2] + priced_pool[i][3] * 12) for i in range(len(priced_pool)))
            )
            solver = cp_model.CpSolver()
            solver.parameters.max_time_in_seconds = 0.02
            status = solver.solve(model)
            if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
                return [
                    {"sku": priced_pool[i][0], "qty": 1, "unit_price": int(priced_pool[i][1])}
                    for i in range(len(priced_pool))
                    if solver.value(chosen[i]) == 1
                ]

        # Deterministic greedy fallback
        out = []
        spent = 0
        for sku, offer_p, _, _ in sorted(priced_pool, key=lambda x: (x[0] in valid_anchors, x[3], x[2]), reverse=True):
            if len(out) >= max_items:
                break
            if buyer_budget is None or spent + offer_p <= buyer_budget:
                out.append({"sku": sku, "qty": 1, "unit_price": int(offer_p)})
                spent += offer_p
        return out
