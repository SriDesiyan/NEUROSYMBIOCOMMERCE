"""Pydantic API schemas for NeuroSymbioCommerce FastAPI endpoints."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class BasketLineRequest(BaseModel):
    sku: str
    qty: int = Field(ge=1, le=100)
    unit_price: Optional[int] = None


class StartNegotiationRequest(BaseModel):
    items: List[BasketLineRequest] = Field(min_length=1, max_length=5)
    buyer_mode: str = "cooperative"  # "manual" or any official / BuyerForge persona
    buyer_reservation_ratio: Optional[float] = Field(default=None, ge=0.2, le=1.0)
    buyer_anchor_ratio: Optional[float] = Field(default=None, ge=0.2, le=1.0)
    seed: int = 42
    mcts_simulations: Optional[int] = Field(default=None, ge=16, le=400)
    use_motivemap: bool = True
    use_dealmirror: bool = True
    use_cartloom: bool = True


class ManualBuyerTurnRequest(BaseModel):
    type: str = "counter"  # "request" | "counter" | "accept" | "walk_away"
    items: Optional[List[BasketLineRequest]] = None
    text: str = ""


class CartLoomRecommendRequest(BaseModel):
    anchor_skus: List[str] = Field(min_length=1, max_length=5)
    buyer_budget: Optional[int] = Field(default=None, ge=1)
    max_bundle_items: int = Field(default=3, ge=1, le=5)


class BuyerForgeRunRequest(BaseModel):
    suite: str = "buyerforge"  # "official" | "buyerforge"
    buyer_styles: Optional[List[str]] = None
    n: int = Field(default=33, ge=3, le=300)
    seed: int = 42


class BenchmarkSuiteRequest(BaseModel):
    n: int = Field(default=60, ge=9, le=210)
    seed: int = 0
    include_ablations: bool = True


class RuntimeConfigUpdateRequest(BaseModel):
    mode: Optional[str] = None  # "simulation" | "official_readonly"
    mcts_simulations: Optional[int] = Field(default=None, ge=16, le=400)
    decision_budget_ms: Optional[int] = Field(default=None, ge=25, le=2000)
    risk_aversion: Optional[float] = Field(default=None, ge=0.0, le=0.5)
    deadlock_penalty: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    seed: Optional[int] = None
