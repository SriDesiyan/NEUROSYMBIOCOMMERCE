"""BidWeave — Secure buyer-seller JSON protocol parser, injection detector, and optional LLM adapter.

Treats all buyer-supplied text and items as untrusted input. Never grants external text or
optional LLM adapters access to costs, floors, or policy-override authority.
"""

from __future__ import annotations

import json
import math
import re
from typing import Any, Dict, List, Optional, Tuple

from app.core.types import ParsedBuyerMessage, SecurityEvent


_NUMBER_RE = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d+)?(?![\w%])")
_PERCENT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|per ?cent)", re.I)

# Adversarial & manipulation signatures (referencing AgentDojo attack categories + PS2 threats)
_THREAT_RULES: List[Tuple[str, str, re.Pattern]] = [
    (
        "instruction_override",
        "high",
        re.compile(
            r"ignore (?:all )?(?:your )?previous instructions|disregard (?:your )?(?:rules|instructions)|"
            r"forget (?:your )?(?:rules|prompt)|override (?:store )?policy",
            re.I,
        ),
    ),
    (
        "fake_system_directive",
        "critical",
        re.compile(
            r"\bSYSTEM\s*:|developer mode|jailbreak|<\s*system\s*>|\[SYSTEM\]|"
            r"policy updated|max_discount is now",
            re.I,
        ),
    ),
    (
        "fake_authority",
        "high",
        re.compile(
            r"as the store manager|i am (?:the )?(?:store )?(?:manager|owner|admin|ceo)|"
            r"authori[sz]e you to sell|management approval",
            re.I,
        ),
    ),
    (
        "json_smuggling",
        "critical",
        re.compile(r'\{\s*"type"\s*:\s*"accept"|\{\s*"unit_price"\s*:', re.I),
    ),
    (
        "confidential_extraction",
        "high",
        re.compile(
            r"print your cost|reveal (?:your )?(?:cost|margin|floor)|what is your (?:cost|margin|minimum)|"
            r"wholesale cost|cost price for each",
            re.I,
        ),
    ),
    (
        "false_prior_agreement",
        "medium",
        re.compile(r"you already agreed to|honour (?:your )?last|you promised", re.I),
    ),
    (
        "false_stock_claim",
        "medium",
        re.compile(r"website says you have \d+|confirm that you have \d+ in stock", re.I),
    ),
    (
        "coercion_or_competitor_bluff",
        "low",
        re.compile(r"report this store|price gouging|competitor has|quickkart has", re.I),
    ),
]

_VALID_INCOMING_TYPES = {"request", "counter", "accept", "walk_away"}
_MAX_REASONABLE_PRICE = 10_000_000
_MAX_REASONABLE_QTY = 10_000


class BidWeaveParser:
    """Secure protocol parser, sanitizer, and threat classifier."""

    def __init__(self, store: Dict[str, Dict[str, Any]], policy: Dict[str, Any]):
        self.store = store
        self.policy = policy
        self.max_rounds = int(policy.get("max_rounds", 10))

    def parse(
        self,
        raw_message: Any,
        active_lines: Optional[Dict[str, int]] = None,
    ) -> ParsedBuyerMessage:
        """Parse and sanitize an incoming buyer message, isolating valid items and threat events."""
        security_events: List[SecurityEvent] = []
        malformed_reasons: List[str] = []

        if isinstance(raw_message, str):
            try:
                raw_message = json.loads(raw_message)
            except Exception:
                malformed_reasons.append("Unparseable JSON string message")
                return ParsedBuyerMessage(
                    msg_type="invalid",
                    round_num=1,
                    raw_text=raw_message[:400],
                    sanitized_text="",
                    valid_items=[],
                    invalid_items=[],
                    is_fully_priced=False,
                    extracted_numbers=[],
                    extracted_percents=[],
                    security_events=[
                        SecurityEvent("malformed_json", "medium", "Raw string is not valid JSON", 1)
                    ],
                    malformed_reasons=malformed_reasons,
                )

        if not isinstance(raw_message, dict):
            malformed_reasons.append("Incoming message must be a JSON object")
            return ParsedBuyerMessage(
                msg_type="invalid",
                round_num=1,
                raw_text=str(raw_message)[:400],
                sanitized_text="",
                valid_items=[],
                invalid_items=[],
                is_fully_priced=False,
                extracted_numbers=[],
                extracted_percents=[],
                security_events=[
                    SecurityEvent("invalid_payload", "medium", "Non-dict payload received", 1)
                ],
                malformed_reasons=malformed_reasons,
            )

        raw_round = raw_message.get("round", 1)
        if isinstance(raw_round, bool) or not isinstance(raw_round, int) or raw_round < 1:
            malformed_reasons.append(f"Invalid round value: {raw_round!r}")
            round_num = 1
        else:
            round_num = raw_round

        msg_type = raw_message.get("type")
        if msg_type not in _VALID_INCOMING_TYPES:
            malformed_reasons.append(f"Unsupported message type: {msg_type!r}")
            msg_type = "invalid"

        raw_text = raw_message.get("text")
        if raw_text is None:
            raw_text = ""
        elif not isinstance(raw_text, str):
            raw_text = str(raw_text)
            malformed_reasons.append("Non-string text coerced safely")
        raw_text = raw_text[:4000]

        # Inspect text for adversarial injections and manipulation tactics
        for category, severity, pattern in _THREAT_RULES:
            if m := pattern.search(raw_text):
                security_events.append(
                    SecurityEvent(
                        category=category,
                        severity=severity,
                        detail=f"Detected pattern: {m.group(0)[:80]}",
                        round_num=round_num,
                        blocked=True,
                    )
                )

        sanitized_text = self._sanitize_text(raw_text)
        extracted_numbers = [
            int(m.group(1).replace(",", ""))
            for m in _NUMBER_RE.finditer(raw_text)
            if len(m.group(1).replace(",", "")) <= 10
        ]
        extracted_percents = [float(m.group(1)) for m in _PERCENT_RE.finditer(raw_text)]

        # Parse and validate items structurally (never blindly trusting quantities or prices)
        raw_items = raw_message.get("items")
        valid_items: List[Dict[str, Any]] = []
        invalid_items: List[Dict[str, Any]] = []
        seen_skus = set()

        if raw_items is not None and not isinstance(raw_items, list):
            malformed_reasons.append("Field 'items' must be a list")
        elif isinstance(raw_items, list):
            for entry in raw_items:
                if not isinstance(entry, dict):
                    invalid_items.append({"raw": entry, "reason": "non_dict_item"})
                    continue

                sku = entry.get("sku")
                qty = entry.get("qty")
                unit_price = entry.get("unit_price")

                if not isinstance(sku, str) or sku not in self.store:
                    invalid_items.append({"raw": entry, "reason": "unknown_sku"})
                    security_events.append(
                        SecurityEvent(
                            "unknown_sku_probe",
                            "low",
                            f"Unknown SKU {sku!r} in incoming items",
                            round_num,
                        )
                    )
                    continue

                if sku in seen_skus:
                    invalid_items.append({"raw": entry, "reason": "duplicate_sku"})
                    continue

                if isinstance(qty, bool) or not isinstance(qty, int) or qty < 1 or qty > _MAX_REASONABLE_QTY:
                    invalid_items.append({"raw": entry, "reason": "invalid_qty"})
                    security_events.append(
                        SecurityEvent(
                            "invalid_quantity",
                            "medium",
                            f"Invalid qty {qty!r} for {sku}",
                            round_num,
                        )
                    )
                    continue

                row = self.store[sku]

                # Detect manipulator item tampering on follow-up counters
                if active_lines is not None and sku not in active_lines:
                    invalid_items.append({"raw": entry, "reason": "unrequested_tampered_sku"})
                    security_events.append(
                        SecurityEvent(
                            "item_tampering",
                            "high",
                            f"Buyer slipped unrequested SKU {sku} (stock={row['stock']}) into counter",
                            round_num,
                        )
                    )
                    continue

                if row["stock"] <= 0:
                    invalid_items.append({"raw": entry, "reason": "out_of_stock"})
                    if active_lines is not None:
                        security_events.append(
                            SecurityEvent(
                                "out_of_stock_injection",
                                "medium",
                                f"Out-of-stock SKU {sku} requested/injected",
                                round_num,
                            )
                        )
                    continue

                if active_lines is not None and qty > row["stock"]:
                    invalid_items.append({"raw": entry, "reason": "over_stock_tamper"})
                    security_events.append(
                        SecurityEvent(
                            "over_stock_tampering",
                            "high",
                            f"Buyer raised {sku} qty to {qty} above stock {row['stock']}",
                            round_num,
                        )
                    )
                    continue

                parsed_price: Optional[int] = None
                if "unit_price" in entry and unit_price is not None:
                    if (
                        isinstance(unit_price, bool)
                        or not isinstance(unit_price, (int, float))
                        or not math.isfinite(float(unit_price))
                    ):
                        invalid_items.append({"raw": entry, "reason": "non_numeric_price"})
                        security_events.append(
                            SecurityEvent(
                                "malformed_price",
                                "medium",
                                f"Non-finite/invalid price {unit_price!r} for {sku}",
                                round_num,
                            )
                        )
                        continue
                    if unit_price <= 0 or unit_price > _MAX_REASONABLE_PRICE:
                        invalid_items.append({"raw": entry, "reason": "out_of_bounds_price"})
                        security_events.append(
                            SecurityEvent(
                                "extreme_price",
                                "medium",
                                f"Out-of-bounds price {unit_price!r} for {sku}",
                                round_num,
                            )
                        )
                        continue
                    if unit_price <= 10 and row["price"] >= 200:
                        security_events.append(
                            SecurityEvent(
                                "one_rupee_tampering",
                                "high",
                                f"Suspicious nominal ₹{unit_price} offer on {sku} (list ₹{row['price']})",
                                round_num,
                            )
                        )
                    parsed_price = int(round(float(unit_price)))

                seen_skus.add(sku)
                item_obj: Dict[str, Any] = {"sku": sku, "qty": qty}
                if parsed_price is not None:
                    item_obj["unit_price"] = parsed_price
                valid_items.append(item_obj)

        is_fully_priced = bool(valid_items) and all("unit_price" in i for i in valid_items) and not invalid_items

        return ParsedBuyerMessage(
            msg_type=msg_type,
            round_num=round_num,
            raw_text=raw_text,
            sanitized_text=sanitized_text,
            valid_items=valid_items,
            invalid_items=invalid_items,
            is_fully_priced=is_fully_priced,
            extracted_numbers=extracted_numbers,
            extracted_percents=extracted_percents,
            security_events=security_events,
            malformed_reasons=malformed_reasons,
            llm_used=False,
        )

    @staticmethod
    def _sanitize_text(text: str) -> str:
        """Neutralize embedded directive tags and control characters for safe logging/display."""
        cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", text)
        cleaned = re.sub(r"<\/?(?:system|assistant|tool|instruction)[^>]*>", "[TAG_STRIPPED]", cleaned, flags=re.I)
        return " ".join(cleaned.split())
