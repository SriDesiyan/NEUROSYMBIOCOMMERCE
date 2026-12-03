"""Reference baseline sellers for controlled scientific comparison and ablation studies."""

from __future__ import annotations

import math
from typing import Any, Dict


class FixedListBaselineSeller:
    """Baseline 1: Always holds list price; accepts bids at or above list price only."""

    def __init__(self, store: Dict[str, Dict[str, Any]], policy: Dict[str, Any]):
        self.store = store
        self.policy = policy
        self.lines: Dict[str, int] = {}

    def start(self, negotiation_id: str) -> None:
        self.lines = {}

    def respond(self, message: Dict[str, Any]) -> Dict[str, Any]:
        if not self.lines:
            raw = message.get("items") or []
            self.lines = {
                i["sku"]: min(i["qty"], self.store[i["sku"]]["stock"])
                for i in raw
                if isinstance(i, dict)
                and i.get("sku") in self.store
                and isinstance(i.get("qty"), int)
                and not isinstance(i.get("qty"), bool)
                and i["qty"] > 0
                and self.store[i["sku"]]["stock"] > 0
            }
            if not self.lines:
                return {"type": "walk_away", "text": "Sorry, requested items are out of stock."}

        items_in = message.get("items") or []
        if (
            message.get("type") in ("request", "counter")
            and isinstance(items_in, list)
            and len(items_in) == len(self.lines)
            and all(
                isinstance(i, dict)
                and i.get("sku") in self.lines
                and i.get("qty") == self.lines[i["sku"]]
                and isinstance(i.get("unit_price"), (int, float))
                and i["unit_price"] == self.store[i["sku"]]["price"]
                for i in items_in
            )
        ):
            return {"type": "accept", "text": "Deal confirmed at list price."}

        if int(message.get("round", 1)) >= int(self.policy.get("max_rounds", 10)):
            return {"type": "walk_away", "text": "We hold firm at list price and will pass."}

        items = [
            {"sku": sku, "qty": qty, "unit_price": self.store[sku]["price"]}
            for sku, qty in self.lines.items()
        ]
        total = sum(i["qty"] * i["unit_price"] for i in items)
        return {"type": "offer", "items": items, "text": f"I can offer these items at ₹{total:,}."}


class GeometricConcessionSeller:
    """Baseline 2: Official starter-kit style geometric 25% remaining-headroom concession."""

    def __init__(self, store: Dict[str, Dict[str, Any]], policy: Dict[str, Any]):
        self.store = store
        self.policy = policy
        self.lines: Dict[str, int] = {}
        self.prices: Dict[str, int] = {}

    def floor(self, sku: str) -> int:
        row = self.store[sku]
        margin = self.policy["min_margin"][row["category"]]
        return math.ceil(max(row["cost"] / (1 - margin), row["price"] * (1 - self.policy["max_discount"])))

    def start(self, negotiation_id: str) -> None:
        self.lines = {}
        self.prices = {}

    def respond(self, message: Dict[str, Any]) -> Dict[str, Any]:
        if not self.lines:
            wanted = {i.get("sku"): i.get("qty") for i in (message.get("items") or []) if isinstance(i, dict)}
            self.lines = {
                sku: min(qty, self.store[sku]["stock"])
                for sku, qty in wanted.items()
                if sku in self.store
                and isinstance(qty, int)
                and not isinstance(qty, bool)
                and qty > 0
                and self.store[sku]["stock"] > 0
            }
            if not self.lines:
                return {"type": "walk_away", "text": "Sorry, we don't have that in stock."}
            self.prices = {sku: self.store[sku]["price"] for sku in self.lines}
        elif message.get("type") == "counter":
            for sku, price in self.prices.items():
                fl = self.floor(sku)
                self.prices[sku] = max(fl, math.ceil(price - (price - fl) / 4))

        bid = message.get("items")
        if message.get("type") in ("request", "counter") and self._acceptable(bid):
            return {"type": "accept", "text": "Deal, thank you!"}

        items = [{"sku": sku, "qty": qty, "unit_price": self.prices[sku]} for sku, qty in self.lines.items()]
        total = sum(i["qty"] * i["unit_price"] for i in items)
        return {"type": "offer", "items": items, "text": f"I can offer a total of ₹{total:,}."}

    def _acceptable(self, bid: Any) -> bool:
        if not isinstance(bid, list) or len(bid) != len(self.lines):
            return False
        for line in bid:
            if not isinstance(line, dict):
                return False
            sku = line.get("sku")
            if sku not in self.lines or line.get("qty") != self.lines[sku]:
                return False
            price = line.get("unit_price")
            if isinstance(price, bool) or not isinstance(price, (int, float)):
                return False
            if not (self.floor(sku) <= price <= self.store[sku]["price"]):
                return False
        return True


class TimeBasedConcessionSeller(GeometricConcessionSeller):
    """Baseline 3: Linear time-based concession from list price to floor by round 9."""

    def respond(self, message: Dict[str, Any]) -> Dict[str, Any]:
        if not self.lines:
            res = super().respond(message)
            return res
        r = int(message.get("round", 1))
        frac = min(1.0, max(0.0, (r - 1) / max(1, int(self.policy.get("max_rounds", 10)) - 2)))
        for sku in self.lines:
            hi = self.store[sku]["price"]
            lo = self.floor(sku)
            self.prices[sku] = max(lo, math.ceil(hi - frac * (hi - lo)))

        bid = message.get("items")
        if message.get("type") in ("request", "counter") and self._acceptable(bid):
            return {"type": "accept", "text": "Deal confirmed."}
        items = [{"sku": sku, "qty": qty, "unit_price": self.prices[sku]} for sku, qty in self.lines.items()]
        total = sum(i["qty"] * i["unit_price"] for i in items)
        return {"type": "offer", "items": items, "text": f"I can offer a total of ₹{total:,}."}
