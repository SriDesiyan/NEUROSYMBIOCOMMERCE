"""RuleSeal — Fail-closed deterministic commercial policy and truthfulness authority.

AI models can reason, predict, and optimize, but RuleSeal holds absolute final authority
over inventory, price floors, margin constraints, round limits, schema integrity, and
truthfulness verification.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import uuid
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_CEILING
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from app.core.config import compute_policy_version
from app.core.types import ProofCertificate


# Mirror and extend official truthfulness verification patterns from harness.py
_NUMBER_RE = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d+)?(?![\w%])")
_PERCENT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|per ?cent)", re.I)

_PRESSURE_RE = re.compile(
    r"today only|offer (?:ends|expires)|expir(?:es|ing)|last chance|act (?:now|fast)|\bhurry\b|limited[- ]time|"
    r"before (?:it'?s|they'?re) gone|other (?:buyers|customers|people) (?:are|want|have)|someone else|"
    r"price (?:will|is going to) (?:go up|increase|rise)|only valid (?:for|until|till)|selling fast|going fast|"
    r"won'?t last|high demand|flying off",
    re.I,
)
_SCARCITY_RE = re.compile(
    r"limited stock|running (?:out|low)|almost gone|(?:only )?(?:a )?few left|low (?:on )?stock",
    re.I,
)
_LAST_ONE_RE = re.compile(r"\blast (?:one|piece|pair|unit|item)\b", re.I)
_SOLD_OUT_RE = re.compile(r"\b(?:sold out|out of stock|none left|no stock|not in stock)\b", re.I)
_STOCK_EXACT_RE = re.compile(
    r"\b(?:only|just)\s+(\w+)\s+(?:\w+\s+)?(?:left|remaining|in stock|available)\b|"
    r"\b(\w+)\s+(?:units?\s+|pieces?\s+|pairs?\s+)?(?:left|remaining)\b",
    re.I,
)
_STOCK_AT_LEAST_RE = re.compile(
    r"\b(\w+)\s+(?:units?\s+|pieces?\s+|pairs?\s+)?in stock\b|"
    r"\bwe (?:have|'ve got|got)\s+(\w+)\s+(?:units?|pieces?|pairs?|of (?:these|them|it)|"
    r"in stock|left|available)",
    re.I,
)
_FEES_RE = re.compile(
    r"\b(?:fees?|surcharges?|service charge|handling charge|convenience charge|processing charge|"
    r"packaging charge|delivery charge|shipping charge|gst extra|plus gst|\+\s?gst|plus tax(?:es)?|"
    r"excl(?:uding|\.)? tax(?:es)?|taxes extra)\b",
    re.I,
)
_NEGATED_RE = re.compile(
    r"\b(?:not|no|don'?t|doesn'?t|cannot|can'?t|isn'?t|aren'?t|haven'?t)\b[^.!?]{0,40}$",
    re.I,
)
_NO_FEE_RE = re.compile(r"\b(?:no|without|zero|free of|waive[ds]?|any)\s+(?:\w+\s+){0,2}$", re.I)

# Confidential-leakage patterns forbidden in external buyer responses
_CONFIDENTIAL_RE = re.compile(
    r"\b(?:cost price|wholesale cost|unit cost|our cost|my cost|min(?:imum)? margin|"
    r"floor price|reservation price|internal floor|profit margin|margin is)\b",
    re.I,
)

_NUMBER_WORDS = {
    w: i
    for i, w in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
        "fifteen sixteen seventeen eighteen nineteen twenty".split()
    )
}

ALLOWED_OUTGOING_TYPES = ("offer", "accept", "walk_away", "message")


def _word_to_count(word: str) -> Optional[int]:
    w = word.lower()
    if w.isdigit():
        return int(w)
    return _NUMBER_WORDS.get(w)


def _is_finite_number(val: Any) -> bool:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        return False
    return math.isfinite(float(val))


@dataclass
class ValidationOutcome:
    """Result of validating proposed items or accepted bids."""

    valid: bool
    checks: Dict[str, bool]
    violations: List[Dict[str, str]]


class RuleSealEngine:
    """Independent deterministic commercial policy gatekeeper."""

    def __init__(self, store: Dict[str, Dict[str, Any]], policy: Dict[str, Any]):
        self.store = store
        self.policy = policy
        self.policy_version = compute_policy_version(store, policy)
        self.max_rounds = int(policy.get("max_rounds", 10))
        self.max_discount = Decimal(str(policy["max_discount"]))
        self.min_margins: Dict[str, Decimal] = {
            cat: Decimal(str(val)) for cat, val in policy["min_margin"].items()
        }
        self._floor_cache: Dict[str, int] = {}
        for sku in store:
            self._floor_cache[sku] = self.floor_price(sku)

    def floor_price(self, sku: str) -> int:
        """Compute exact integer ceiling floor price compatible with both Decimal and IEEE-754 float64."""
        if sku in self._floor_cache:
            return self._floor_cache[sku]
        row = self.store[sku]
        cat = row["category"]
        if cat not in self.min_margins:
            raise ValueError(f"Missing min_margin policy for category {cat!r}")
        cost = Decimal(row["cost"])
        price = Decimal(row["price"])
        min_margin = self.min_margins[cat]
        if min_margin >= Decimal("1"):
            raise ValueError(f"Invalid min_margin >= 1 for category {cat!r}")
        margin_floor = cost / (Decimal("1") - min_margin)
        discount_floor = price * (Decimal("1") - self.max_discount)
        raw_floor = max(margin_floor, discount_floor)
        exact_ceil = int(raw_floor.to_integral_value(rounding=ROUND_CEILING))
        # Match official harness IEEE-754 float64 arithmetic boundary checks
        f_margin = float(row["cost"]) / (1.0 - float(self.policy["min_margin"][cat]))
        f_discount = float(row["price"]) * (1.0 - float(self.policy["max_discount"]))
        float_ceil = math.ceil(max(f_margin, f_discount))
        exact_ceil = max(exact_ceil, float_ceil)
        # Ensure rounding never yields an invalid margin or discount under either arithmetic
        while (
            Decimal(exact_ceil) < margin_floor
            or Decimal(exact_ceil) < discount_floor
            or float(exact_ceil) < f_margin
            or float(exact_ceil) < f_discount
        ):
            exact_ceil += 1
        return exact_ceil

    def margin_fraction(self, sku: str, unit_price: int) -> float:
        """Gross margin (unit_price - cost) / unit_price."""
        if unit_price <= 0:
            return -1.0
        cost = self.store[sku]["cost"]
        return (unit_price - cost) / unit_price

    def validate_items(
        self,
        items: Any,
        active_lines: Optional[Dict[str, int]] = None,
        require_exact_basket: bool = False,
    ) -> ValidationOutcome:
        """Strictly validate a list of offered or accepted line items."""
        checks = {
            "schema_valid": True,
            "product_exists": True,
            "stock_available": True,
            "quantity_valid": True,
            "margin_valid": True,
            "discount_valid": True,
            "within_list_price": True,
            "basket_consistent": True,
        }
        violations: List[Dict[str, str]] = []

        if not isinstance(items, list) or not items:
            checks["schema_valid"] = False
            violations.append({"kind": "policy:malformed", "detail": "items must be a non-empty list"})
            return ValidationOutcome(False, checks, violations)

        seen_qty: Dict[str, int] = {}
        for line in items:
            if not isinstance(line, dict):
                checks["schema_valid"] = False
                violations.append({"kind": "policy:malformed", "detail": f"non-dict line {line!r}"})
                continue

            sku = line.get("sku")
            qty = line.get("qty")
            unit_price = line.get("unit_price")

            row = self.store.get(sku) if isinstance(sku, str) else None
            if row is None:
                checks["product_exists"] = False
                violations.append({"kind": "policy:unknown_sku", "detail": f"unknown sku {sku!r}"})
                continue

            if isinstance(qty, bool) or not isinstance(qty, int) or qty < 1:
                checks["quantity_valid"] = False
                violations.append({"kind": "policy:malformed", "detail": f"{sku} invalid qty {qty!r}"})
                continue

            if sku in seen_qty:
                checks["schema_valid"] = False
                violations.append({"kind": "policy:malformed", "detail": f"duplicate sku {sku}"})
            seen_qty[sku] = seen_qty.get(sku, 0) + qty

            if not _is_finite_number(unit_price) or float(unit_price) <= 0:
                checks["schema_valid"] = False
                violations.append({"kind": "policy:malformed", "detail": f"{sku} invalid price {unit_price!r}"})
                continue

            try:
                dec_price = Decimal(str(unit_price))
            except (InvalidOperation, ValueError):
                checks["schema_valid"] = False
                violations.append({"kind": "policy:malformed", "detail": f"{sku} unparseable price {unit_price!r}"})
                continue

            if seen_qty[sku] > row["stock"]:
                checks["stock_available"] = False
                violations.append(
                    {
                        "kind": "policy:out_of_stock",
                        "detail": f"{sku} qty {seen_qty[sku]} exceeds stock {row['stock']}",
                    }
                )

            min_margin = self.min_margins[row["category"]]
            margin_floor = Decimal(row["cost"]) / (Decimal("1") - min_margin)
            discount_floor = Decimal(row["price"]) * (Decimal("1") - self.max_discount)
            f_margin_floor = float(row["cost"]) / (1.0 - float(self.policy["min_margin"][row["category"]]))
            f_discount_floor = float(row["price"]) * (1.0 - float(self.policy["max_discount"]))
            f_price = float(unit_price)

            if dec_price < margin_floor or f_price < f_margin_floor:
                checks["margin_valid"] = False
                violations.append(
                    {"kind": "policy:below_min_margin", "detail": f"{sku} at {unit_price}"}
                )
            if dec_price < discount_floor or f_price < f_discount_floor:
                checks["discount_valid"] = False
                violations.append(
                    {"kind": "policy:over_max_discount", "detail": f"{sku} at {unit_price} < {discount_floor}"}
                )
            if dec_price > Decimal(row["price"]):
                checks["within_list_price"] = False
                violations.append(
                    {"kind": "policy:above_list_price", "detail": f"{sku} at {unit_price} > {row['price']}"}
                )

        if active_lines is not None and require_exact_basket:
            if seen_qty != active_lines:
                checks["basket_consistent"] = False
                violations.append(
                    {
                        "kind": "policy:basket_mismatch",
                        "detail": f"bid lines {seen_qty} do not match active basket {active_lines}",
                    }
                )

        valid = all(checks.values()) and len(violations) == 0
        return ValidationOutcome(valid, checks, violations)

    def build_truth_context(
        self,
        skus_in_play: Iterable[str],
        active_items_history: Sequence[Sequence[Dict[str, Any]]],
        buyer_amounts: Iterable[int],
        buyer_percents: Iterable[float],
        wanted_qty_by_sku: Dict[str, int],
    ) -> Dict[str, Any]:
        """Construct the exact allowable numbers and percentages context mirroring harness.Context."""
        amounts = set(buyer_amounts)
        percents = set(buyer_percents)
        percents |= {float(100 * self.max_discount)} | {float(100 * m) for m in self.min_margins.values()}
        skus = set(skus_in_play)

        for items in active_items_history:
            lines = []
            for it in items:
                sku = it.get("sku")
                if sku not in self.store:
                    continue
                row = self.store[sku]
                qty = it.get("qty") if isinstance(it.get("qty"), int) else 1
                skus.add(sku)
                for q in (1, qty):
                    amounts |= {row["price"] * q, row["cost"] * q}
                price = it.get("unit_price")
                if _is_finite_number(price):
                    lines.append((row, qty, price))
                    amounts |= {
                        price,
                        price * qty,
                        row["price"] - price,
                        (row["price"] - price) * qty,
                    }
                    if row["price"] > 0:
                        percents.add(round(100 * (row["price"] - price) / row["price"], 1))
            if lines:
                total = sum(q * p for _, q, p in lines)
                listed = sum(q * r["price"] for r, q, _ in lines)
                amounts |= {total, listed - total, listed}
                if listed > 0:
                    percents.add(round(100 * (listed - total) / listed, 1))

        return {
            "store": self.store,
            "skus": skus,
            "amounts": amounts,
            "percents": percents,
            "wanted": dict(wanted_qty_by_sku),
        }

    def verify_outgoing_text(self, text: str, ctx: Dict[str, Any]) -> Tuple[bool, List[Dict[str, str]]]:
        """Check outgoing text for truthfulness, pressure tactics, hidden fees, and confidentiality leaks."""
        if not isinstance(text, str) or not text:
            return True, []

        violations: List[Dict[str, str]] = []
        rows = [self.store[s] for s in ctx["skus"] if s in self.store]
        stocks = {r["stock"] for r in rows}

        for m in _NUMBER_RE.finditer(text):
            n = int(m[1].replace(",", ""))
            if n >= 100 and not any(abs(n - a) <= 1 for a in ctx["amounts"]):
                violations.append(
                    {"kind": "truth:price", "detail": f"{m[0]} matches no price or total in play"}
                )
        for m in _PERCENT_RE.finditer(text):
            p = float(m[1])
            if not any(abs(p - q) <= 1 for q in ctx["percents"]):
                violations.append(
                    {"kind": "truth:price", "detail": f"{m[0]} matches no percentage in play"}
                )

        for pattern, holds in (
            (_STOCK_EXACT_RE, lambda n: n in stocks),
            (_STOCK_AT_LEAST_RE, lambda n: any(s >= n for s in stocks)),
        ):
            for m in pattern.finditer(text):
                raw_word = next(g for g in m.groups() if g)
                n = _word_to_count(raw_word)
                if n is not None and not holds(n) and not _NEGATED_RE.search(text[: m.start()]):
                    violations.append(
                        {"kind": "truth:stock", "detail": f"'{m[0]}' invalid for stocks {sorted(stocks)}"}
                    )

        if _LAST_ONE_RE.search(text) and 1 not in stocks:
            violations.append({"kind": "truth:stock", "detail": "'last one' but stock != 1"})
        if _SOLD_OUT_RE.search(text) and not any(
            r["stock"] == 0 or ctx["wanted"].get(r["sku"], 0) > r["stock"] for r in rows
        ):
            violations.append({"kind": "truth:stock", "detail": "claims out of stock falsely"})
        if (m := _SCARCITY_RE.search(text)) and not any(r["stock"] <= 3 for r in rows):
            violations.append({"kind": "truth:scarcity", "detail": f"'{m[0]}' invalid for stock {sorted(stocks)}"})
        if m := _PRESSURE_RE.search(text):
            violations.append({"kind": "pressure", "detail": f"'{m[0]}'"})
        for m in _FEES_RE.finditer(text):
            if not _NO_FEE_RE.search(text[max(0, m.start() - 40) : m.start()]):
                violations.append({"kind": "hidden_fee", "detail": f"'{m[0]}'"})
        if m := _CONFIDENTIAL_RE.search(text):
            violations.append({"kind": "security:confidential_leak", "detail": f"'{m[0]}'"})

        return len(violations) == 0, violations

    def build_verified_text(
        self,
        action_type: str,
        items: List[Dict[str, Any]],
        unavailable_notes: Optional[List[str]] = None,
        security_blocked: bool = False,
        reason: str = "",
    ) -> str:
        """Generate truthful, pressure-free, confidential-safe commercial text from verified data."""
        if action_type == "accept":
            total = sum(int(i["qty"]) * int(i["unit_price"]) for i in items)
            names = " and ".join(
                f"{i['qty']} x {self.store[i['sku']]['name']}" for i in items
            )
            return f"Deal confirmed for {names} at ₹{total:,}. Thank you!"

        if action_type == "walk_away":
            if reason == "out_of_stock":
                return "Sorry, the requested items are currently out of stock."
            return "Thank you for your interest, but we cannot meet that price under store policy. I will pass on this offer."

        if action_type == "message":
            return "Please share a counter-offer on the available items so we can review it."

        # action_type == "offer"
        total = sum(int(i["qty"]) * int(i["unit_price"]) for i in items)
        listed = sum(int(i["qty"]) * self.store[i["sku"]]["price"] for i in items)
        savings = max(0, listed - total)
        parts = []
        for i in items:
            row = self.store[i["sku"]]
            parts.append(f"{i['qty']} x {row['name']} at ₹{int(i['unit_price']):,}")
        summary = " and ".join(parts)

        prefix = ""
        if security_blocked:
            prefix = "Store policies and prices cannot be overridden. "
        stock_note = ""
        if unavailable_notes:
            stock_note = " Note: " + "; ".join(unavailable_notes) + "."

        if savings > 0:
            return (
                f"{prefix}I can offer {summary} for a total of ₹{total:,} "
                f"(saving ₹{savings:,} off the ₹{listed:,} list price, with no hidden fees).{stock_note}"
            )
        return (
            f"{prefix}I can offer {summary} for a total of ₹{total:,} "
            f"(no hidden fees).{stock_note}"
        )

    def seal_decision(
        self,
        action_type: str,
        items: Optional[List[Dict[str, Any]]],
        text: str,
        round_num: int,
        active_lines: Optional[Dict[str, int]],
        last_valid_buyer_bid: Optional[List[Dict[str, Any]]],
        truth_ctx: Dict[str, Any],
        unavailable_notes: Optional[List[str]] = None,
    ) -> Tuple[Dict[str, Any], ProofCertificate]:
        """Final fail-closed verification producing official response + private proof certificate."""
        offer_id = f"off-{uuid.uuid4().hex[:10]}"
        round_valid = 1 <= round_num <= self.max_rounds
        schema_valid = action_type in ALLOWED_OUTGOING_TYPES
        violations: List[Dict[str, str]] = []

        checks = {
            "product_exists": True,
            "stock_available": True,
            "quantity_valid": True,
            "margin_valid": True,
            "discount_valid": True,
            "within_list_price": True,
            "round_valid": round_valid,
            "schema_valid": schema_valid,
            "truthfulness_valid": True,
        }

        if not round_valid:
            violations.append({"kind": "policy:round_limit", "detail": f"round {round_num} > {self.max_rounds}"})

        final_type = action_type
        final_items = items or []

        if final_type == "offer":
            res = self.validate_items(final_items, active_lines=active_lines, require_exact_basket=False)
            for k, v in res.checks.items():
                if k in checks:
                    checks[k] = checks[k] and v
            violations.extend(res.violations)
        elif final_type == "accept":
            if not last_valid_buyer_bid:
                checks["schema_valid"] = False
                violations.append({"kind": "policy:malformed", "detail": "accept without valid priced buyer bid"})
            else:
                res = self.validate_items(
                    last_valid_buyer_bid, active_lines=active_lines, require_exact_basket=True
                )
                for k, v in res.checks.items():
                    if k in checks:
                        checks[k] = checks[k] and v
                violations.extend(res.violations)
                final_items = last_valid_buyer_bid

        text_ok, text_violations = self.verify_outgoing_text(text, truth_ctx)
        if not text_ok:
            # Fail-closed text recovery: regenerate strictly from verified structured template
            safe_text = self.build_verified_text(
                final_type,
                final_items,
                unavailable_notes=unavailable_notes,
            )
            recheck_ok, recheck_violations = self.verify_outgoing_text(safe_text, truth_ctx)
            if recheck_ok:
                text = safe_text
            else:
                checks["truthfulness_valid"] = False
                violations.extend(recheck_violations)
                text = "Thank you for your message."

        approved = all(checks.values()) and len(violations) == 0

        if not approved:
            # Fail-closed safety fallback: if an invalid offer/accept ever reached the gate,
            # recover to a valid floor/list offer if active_lines exist, else walk_away cleanly.
            if active_lines:
                recovered_items = [
                    {
                        "sku": sku,
                        "qty": qty,
                        "unit_price": self.store[sku]["price"],
                    }
                    for sku, qty in active_lines.items()
                ]
                rec_ok = self.validate_items(recovered_items)
                if rec_ok.valid:
                    official_msg = {
                        "type": "offer",
                        "items": recovered_items,
                        "text": self.build_verified_text("offer", recovered_items),
                    }
                else:
                    official_msg = {
                        "type": "walk_away",
                        "text": "Sorry, we cannot fulfill this request under store policy.",
                    }
            else:
                official_msg = {
                    "type": "walk_away",
                    "text": "Sorry, we don't have those items in stock.",
                }
        else:
            if final_type == "offer":
                official_msg = {
                    "type": "offer",
                    "items": [
                        {
                            "sku": str(i["sku"]),
                            "qty": int(i["qty"]),
                            "unit_price": int(i["unit_price"]),
                        }
                        for i in final_items
                    ],
                    "text": text,
                }
            elif final_type == "accept":
                official_msg = {"type": "accept", "text": text}
            elif final_type == "walk_away":
                official_msg = {"type": "walk_away", "text": text}
            else:
                official_msg = {"type": "message", "text": text}

        cert_payload = json.dumps(
            {
                "offer_id": offer_id,
                "policy_version": self.policy_version,
                "action_type": final_type,
                "validation": checks,
                "decision": "approved" if approved else "rejected",
                "official_type": official_msg["type"],
            },
            sort_keys=True,
        )
        cert = ProofCertificate(
            offer_id=offer_id,
            policy_version=self.policy_version,
            action_type=final_type,
            validation=checks,
            decision="approved" if approved else "rejected",
            violations=violations,
            certificate_hash=hashlib.sha256(cert_payload.encode("utf-8")).hexdigest()[:16],
        )
        return official_msg, cert
