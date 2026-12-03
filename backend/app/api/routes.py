"""FastAPI REST & SSE routes for the NeuroSymbioCommerce Command Center."""

from __future__ import annotations

import asyncio
import json
from typing import Any, Dict

from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse, StreamingResponse

from app.schemas.api import (
    BenchmarkSuiteRequest,
    BuyerForgeRunRequest,
    CartLoomRecommendRequest,
    ManualBuyerTurnRequest,
    RuntimeConfigUpdateRequest,
    StartNegotiationRequest,
)
from app.services.engine_service import CommerceEngineService

router = APIRouter(prefix="/api", tags=["neurosymbiocommerce"])
_service: CommerceEngineService | None = None


def get_service() -> CommerceEngineService:
    global _service
    if _service is None:
        _service = CommerceEngineService()
    return _service


@router.get("/health")
def health() -> Dict[str, Any]:
    return get_service().get_health()


@router.get("/overview")
def overview() -> Dict[str, Any]:
    svc = get_service()
    metrics = svc.ledger.overview_metrics()
    metrics["hash_chain"] = svc.ledger.verify_hash_chain()
    metrics["health"] = svc.get_health()
    return metrics


@router.get("/store")
def store_catalog() -> Dict[str, Any]:
    return get_service().get_store_overview()


@router.post("/config/settings")
def update_settings(req: RuntimeConfigUpdateRequest) -> Dict[str, Any]:
    return get_service().update_runtime_settings(req.model_dump())


@router.post("/negotiations/start")
def start_negotiation(req: StartNegotiationRequest) -> Dict[str, Any]:
    try:
        return get_service().start_live_session(
            items=[i.model_dump() for i in req.items],
            buyer_mode=req.buyer_mode,
            buyer_reservation_ratio=req.buyer_reservation_ratio,
            buyer_anchor_ratio=req.buyer_anchor_ratio,
            seed=req.seed,
            mcts_simulations=req.mcts_simulations,
            use_motivemap=req.use_motivemap,
            use_dealmirror=req.use_dealmirror,
            use_cartloom=req.use_cartloom,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/negotiations/{neg_id}")
def get_negotiation(neg_id: str) -> Dict[str, Any]:
    try:
        return get_service().get_live_session_view(neg_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/negotiations/{neg_id}/step")
def step_negotiation(neg_id: str, req: ManualBuyerTurnRequest | None = None) -> Dict[str, Any]:
    try:
        payload = req.model_dump() if req is not None else None
        return get_service().step_live_session(neg_id, payload)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/negotiations/{neg_id}/autorun")
def autorun_negotiation(neg_id: str) -> Dict[str, Any]:
    try:
        return get_service().autorun_live_session(neg_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/cartloom/recommend")
def recommend_bundles(req: CartLoomRecommendRequest) -> Dict[str, Any]:
    svc = get_service()
    bundles = svc.cartloom.recommend_bundles(
        anchor_skus=req.anchor_skus,
        buyer_budget=req.buyer_budget,
        max_bundle_items=req.max_bundle_items,
    )
    return {"bundles": bundles}


@router.post("/ruleseal/security-test")
def run_security_tests() -> Dict[str, Any]:
    return get_service().run_security_suite()


@router.post("/buyerforge/run")
def run_buyerforge(req: BuyerForgeRunRequest) -> Dict[str, Any]:
    return get_service().run_buyerforge(
        suite=req.suite,
        buyer_styles=req.buyer_styles,
        n=req.n,
        seed=req.seed,
    )


@router.post("/benchmarks/run")
def run_benchmarks(req: BenchmarkSuiteRequest) -> Dict[str, Any]:
    return get_service().run_comparative_benchmark(
        n=req.n,
        seed=req.seed,
        include_ablations=req.include_ablations,
    )


@router.get("/benchmarks/runs")
def list_benchmarks() -> Dict[str, Any]:
    return {"runs": get_service().ledger.list_benchmark_runs()}


@router.get("/dealtrace/sessions")
def dealtrace_sessions() -> Dict[str, Any]:
    return {"sessions": get_service().ledger.list_sessions(limit=200)}


@router.get("/dealtrace/sessions/{neg_id}")
def dealtrace_session_detail(neg_id: str) -> Dict[str, Any]:
    svc = get_service()
    traces = svc.ledger.get_session_traces(neg_id)
    sessions = [s for s in svc.ledger.list_sessions(limit=500) if s["negotiation_id"] == neg_id]
    return {"session": sessions[0] if sessions else None, "traces": traces}


@router.get("/dealtrace/security-events")
def dealtrace_security_events() -> Dict[str, Any]:
    return {"events": get_service().ledger.list_security_events(limit=200)}


@router.get("/dealtrace/verify-chain")
def dealtrace_verify_chain() -> Dict[str, Any]:
    return get_service().ledger.verify_hash_chain()


@router.get("/dealtrace/export/csv", response_class=PlainTextResponse)
def dealtrace_export_csv() -> str:
    return get_service().ledger.export_sessions_csv()


@router.get("/events/stream")
async def stream_events():
    svc = get_service()
    queue = svc.event_bus.subscribe()

    async def event_generator():
        try:
            yield f"data: {json.dumps({'event': 'connected', 'policy_version': svc.policy_version})}\n\n"
            for _ in range(3):
                try:
                    ev = await asyncio.wait_for(queue.get(), timeout=10.0)
                    yield f"event: {ev['event']}\ndata: {json.dumps(ev)}\n\n"
                except asyncio.TimeoutError:
                    yield "event: ping\ndata: {}\n\n"
        finally:
            svc.event_bus.unsubscribe(queue)

    return StreamingResponse(event_generator(), media_type="text/event-stream")
