"""Shared domain dataclasses and typed state representations across NeuroSymbioCommerce."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


BUYER_ARCHETYPES = (
    "cooperative",
    "hard_bargainer",
    "budget_constrained",
    "strategic",
    "bundle_oriented",
    "impatient",
    "manipulative",
    "unpredictable",
)


@dataclass
class LineItem:
    """Validated or candidate line item in INR integer/decimal units."""

    sku: str
    qty: int
    unit_price: Optional[int] = None


@dataclass
class SecurityEvent:
    """Structured security or input-tampering event detected by BidWeave or RuleSeal."""

    category: str
    severity: str  # "low" | "medium" | "high" | "critical"
    detail: str
    round_num: int
    blocked: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "category": self.category,
            "severity": self.severity,
            "detail": self.detail,
            "round": self.round_num,
            "blocked": self.blocked,
        }


@dataclass
class ParsedBuyerMessage:
    """Normalized, sanitized buyer turn produced by BidWeave."""

    msg_type: str  # "request" | "counter" | "accept" | "walk_away" | "invalid"
    round_num: int
    raw_text: str
    sanitized_text: str
    valid_items: List[Dict[str, Any]]
    invalid_items: List[Dict[str, Any]]
    is_fully_priced: bool
    extracted_numbers: List[int]
    extracted_percents: List[float]
    security_events: List[SecurityEvent] = field(default_factory=list)
    malformed_reasons: List[str] = field(default_factory=list)
    llm_used: bool = False


@dataclass
class BuyerBelief:
    """Probabilistic buyer model state maintained by MotiveMap."""

    archetype_probs: Dict[str, float]
    wtp_low_ratio: float
    wtp_mode_ratio: float
    wtp_high_ratio: float
    confidence: float
    concession_velocity: float
    concession_acceleration: float
    estimated_deadline: float
    stubborn_prob: float
    infeasible_prob: float
    evidence: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "behaviour_estimates": {k: round(v, 4) for k, v in self.archetype_probs.items()},
            "wtp_interval": {
                "low": round(self.wtp_low_ratio, 4),
                "mode": round(self.wtp_mode_ratio, 4),
                "high": round(self.wtp_high_ratio, 4),
            },
            "confidence": round(self.confidence, 4),
            "concession_velocity": round(self.concession_velocity, 4),
            "concession_acceleration": round(self.concession_acceleration, 4),
            "estimated_deadline": round(self.estimated_deadline, 2),
            "stubborn_prob": round(self.stubborn_prob, 4),
            "infeasible_prob": round(self.infeasible_prob, 4),
            "evidence": list(self.evidence),
        }


@dataclass
class CandidateAction:
    """Policy-verified candidate seller strategy evaluated by MarginPilot and DealMirror."""

    action_id: str
    strategy: str  # "accept" | "offer" | "walk_away"
    label: str
    items: List[Dict[str, Any]]
    total_price: int
    total_cost: int
    total_list_price: int
    profit: int
    margin_pct: float
    discount_pct: float
    value_if_accepted: float
    prior_prob: float
    accept_prob: float = 0.0
    expected_profit: float = 0.0
    expected_value: float = 0.0
    deadlock_risk: float = 0.0
    uncertainty: float = 0.0
    utility_score: float = 0.0
    visit_count: int = 0
    policy_valid: bool = True
    pruned_reason: Optional[str] = None
    explanation: str = ""

    def to_dict(self, include_confidential: bool = True) -> Dict[str, Any]:
        data: Dict[str, Any] = {
            "action_id": self.action_id,
            "strategy": self.strategy,
            "label": self.label,
            "items": self.items,
            "total_price": self.total_price,
            "total_list_price": self.total_list_price,
            "discount_pct": round(self.discount_pct, 2),
            "prior_prob": round(self.prior_prob, 4),
            "accept_prob": round(self.accept_prob, 4),
            "deadlock_risk": round(self.deadlock_risk, 4),
            "uncertainty": round(self.uncertainty, 4),
            "utility_score": round(self.utility_score, 4),
            "visit_count": self.visit_count,
            "policy_valid": self.policy_valid,
            "pruned_reason": self.pruned_reason,
            "explanation": self.explanation,
        }
        if include_confidential:
            data.update(
                {
                    "total_cost": self.total_cost,
                    "profit": self.profit,
                    "margin_pct": round(self.margin_pct, 2),
                    "value_if_accepted": round(self.value_if_accepted, 4),
                    "expected_profit": round(self.expected_profit, 2),
                    "expected_value": round(self.expected_value, 4),
                }
            )
        return data


@dataclass
class ProofCertificate:
    """Private internal proof-carrying compliance verification record from RuleSeal."""

    offer_id: str
    policy_version: str
    action_type: str
    validation: Dict[str, bool]
    decision: str  # "approved" | "rejected"
    violations: List[Dict[str, str]] = field(default_factory=list)
    certificate_hash: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "offer_id": self.offer_id,
            "policy_version": self.policy_version,
            "action_type": self.action_type,
            "validation": dict(self.validation),
            "decision": self.decision,
            "violations": list(self.violations),
            "certificate_hash": self.certificate_hash,
        }


@dataclass
class SessionState:
    """Stateful session tracking a single multi-round negotiation."""

    negotiation_id: str
    max_rounds: int
    current_round: int = 0
    active_lines: Dict[str, int] = field(default_factory=dict)  # sku -> sellable qty
    unavailable_skus: Dict[str, int] = field(default_factory=dict)  # requested sku -> missing qty
    buyer_bid_history: List[Dict[str, Any]] = field(default_factory=list)
    seller_offer_history: List[Dict[str, Any]] = field(default_factory=list)
    last_valid_buyer_bid: Optional[List[Dict[str, Any]]] = None
    last_valid_buyer_bid_is_exact: bool = False
    last_seller_offer: Optional[List[Dict[str, Any]]] = None
    buyer_mentioned_amounts: set = field(default_factory=set)
    buyer_mentioned_percents: set = field(default_factory=set)
    security_events: List[SecurityEvent] = field(default_factory=list)
    transcript: List[Dict[str, Any]] = field(default_factory=list)
    latest_belief: Optional[BuyerBelief] = None
    latest_twin_snapshot: Optional[Dict[str, Any]] = None
    latest_candidates: List[Dict[str, Any]] = field(default_factory=list)
    latest_certificate: Optional[Dict[str, Any]] = None
    ended: Optional[str] = None
    deal: Optional[List[Dict[str, Any]]] = None
