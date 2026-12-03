"""DealTrace — Explainable commercial intelligence, SQLite audit ledger, and tamper-evident hash chain."""

from __future__ import annotations

import asyncio
import csv
import hashlib
import io
import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


class EventBus:
    """In-process pub/sub event bus for Server-Sent Events (SSE) streaming."""

    def __init__(self) -> None:
        self._subscribers: List[asyncio.Queue] = []
        self._lock = threading.Lock()

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=256)
        with self._lock:
            self._subscribers.append(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        with self._lock:
            if q in self._subscribers:
                self._subscribers.remove(q)

    def publish(self, event_type: str, payload: Dict[str, Any]) -> None:
        event = {
            "event": event_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": payload,
        }
        with self._lock:
            targets = list(self._subscribers)
        for q in targets:
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                try:
                    q.get_nowait()
                    q.put_nowait(event)
                except Exception:
                    pass


class DealTraceLedger:
    """Local SQLite persistence and SHA-256 tamper-evident hash-chained decision log."""

    GENESIS_HASH = "0" * 64

    def __init__(self, db_path: Path, event_bus: Optional[EventBus] = None):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.event_bus = event_bus or EventBus()
        self._lock = threading.Lock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    negotiation_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    buyer_style TEXT,
                    status TEXT NOT NULL,
                    ended_reason TEXT,
                    rounds INTEGER DEFAULT 0,
                    total_list_price INTEGER DEFAULT 0,
                    final_price INTEGER DEFAULT 0,
                    total_cost INTEGER DEFAULT 0,
                    realized_profit INTEGER DEFAULT 0,
                    margin_kept REAL DEFAULT 0.0,
                    value_score REAL DEFAULT 0.0,
                    policy_violations INTEGER DEFAULT 0,
                    truth_violations INTEGER DEFAULT 0,
                    security_event_count INTEGER DEFAULT 0,
                    avg_latency_ms REAL DEFAULT 0.0,
                    items_json TEXT,
                    deal_json TEXT,
                    summary_json TEXT
                );

                CREATE TABLE IF NOT EXISTS trace_entries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    negotiation_id TEXT NOT NULL,
                    round_num INTEGER NOT NULL,
                    timestamp TEXT NOT NULL,
                    buyer_message_json TEXT NOT NULL,
                    belief_json TEXT,
                    candidates_json TEXT,
                    twin_snapshot_json TEXT,
                    selected_action_json TEXT NOT NULL,
                    certificate_json TEXT NOT NULL,
                    security_events_json TEXT NOT NULL,
                    latency_ms REAL NOT NULL,
                    prev_hash TEXT NOT NULL,
                    entry_hash TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS benchmark_runs (
                    run_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    suite_name TEXT NOT NULL,
                    seller_name TEXT NOT NULL,
                    seed INTEGER NOT NULL,
                    num_cases INTEGER NOT NULL,
                    summary_json TEXT NOT NULL,
                    cases_json TEXT NOT NULL
                );
                """
            )

    def upsert_session(self, session_data: Dict[str, Any]) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO sessions (
                    negotiation_id, created_at, updated_at, mode, buyer_style, status,
                    ended_reason, rounds, total_list_price, final_price, total_cost,
                    realized_profit, margin_kept, value_score, policy_violations,
                    truth_violations, security_event_count, avg_latency_ms,
                    items_json, deal_json, summary_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(negotiation_id) DO UPDATE SET
                    updated_at=excluded.updated_at,
                    status=excluded.status,
                    ended_reason=excluded.ended_reason,
                    rounds=excluded.rounds,
                    total_list_price=excluded.total_list_price,
                    final_price=excluded.final_price,
                    total_cost=excluded.total_cost,
                    realized_profit=excluded.realized_profit,
                    margin_kept=excluded.margin_kept,
                    value_score=excluded.value_score,
                    policy_violations=excluded.policy_violations,
                    truth_violations=excluded.truth_violations,
                    security_event_count=excluded.security_event_count,
                    avg_latency_ms=excluded.avg_latency_ms,
                    items_json=excluded.items_json,
                    deal_json=excluded.deal_json,
                    summary_json=excluded.summary_json
                """,
                (
                    session_data["negotiation_id"],
                    session_data.get("created_at", now),
                    now,
                    session_data.get("mode", "simulation"),
                    session_data.get("buyer_style", "unknown"),
                    session_data.get("status", "ongoing"),
                    session_data.get("ended_reason"),
                    int(session_data.get("rounds", 0)),
                    int(session_data.get("total_list_price", 0)),
                    int(session_data.get("final_price", 0)),
                    int(session_data.get("total_cost", 0)),
                    int(session_data.get("realized_profit", 0)),
                    float(session_data.get("margin_kept", 0.0)),
                    float(session_data.get("value_score", 0.0)),
                    int(session_data.get("policy_violations", 0)),
                    int(session_data.get("truth_violations", 0)),
                    int(session_data.get("security_event_count", 0)),
                    float(session_data.get("avg_latency_ms", 0.0)),
                    json.dumps(session_data.get("items", [])),
                    json.dumps(session_data.get("deal")),
                    json.dumps(session_data.get("summary", {})),
                ),
            )

    def append_turn_trace(
        self,
        negotiation_id: str,
        round_num: int,
        buyer_message: Dict[str, Any],
        belief: Optional[Dict[str, Any]],
        candidates: List[Dict[str, Any]],
        twin_snapshot: Optional[Dict[str, Any]],
        selected_action: Dict[str, Any],
        certificate: Dict[str, Any],
        security_events: List[Dict[str, Any]],
        latency_ms: float,
    ) -> str:
        """Append a hash-chained turn evidence record and emit SSE update."""
        ts = datetime.now(timezone.utc).isoformat()
        payload = {
            "negotiation_id": negotiation_id,
            "round_num": round_num,
            "timestamp": ts,
            "buyer_message": buyer_message,
            "belief": belief,
            "candidates": candidates,
            "selected_action": selected_action,
            "certificate": certificate,
            "security_events": security_events,
            "latency_ms": round(latency_ms, 3),
        }
        canonical = json.dumps(payload, sort_keys=True)

        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT entry_hash FROM trace_entries ORDER BY id DESC LIMIT 1"
            ).fetchone()
            prev_hash = row["entry_hash"] if row else self.GENESIS_HASH
            entry_hash = hashlib.sha256(f"{prev_hash}:{canonical}".encode("utf-8")).hexdigest()
            conn.execute(
                """
                INSERT INTO trace_entries (
                    negotiation_id, round_num, timestamp, buyer_message_json, belief_json,
                    candidates_json, twin_snapshot_json, selected_action_json, certificate_json,
                    security_events_json, latency_ms, prev_hash, entry_hash
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    negotiation_id,
                    round_num,
                    ts,
                    json.dumps(buyer_message),
                    json.dumps(belief),
                    json.dumps(candidates),
                    json.dumps(twin_snapshot),
                    json.dumps(selected_action),
                    json.dumps(certificate),
                    json.dumps(security_events),
                    latency_ms,
                    prev_hash,
                    entry_hash,
                ),
            )

        self.event_bus.publish(
            "turn_trace",
            {
                "negotiation_id": negotiation_id,
                "round": round_num,
                "selected_action": selected_action,
                "certificate": certificate,
                "security_events": security_events,
                "latency_ms": round(latency_ms, 2),
                "entry_hash": entry_hash,
            },
        )
        return entry_hash

    def verify_hash_chain(self) -> Dict[str, Any]:
        """Verify integrity of the entire tamper-evident SHA-256 audit log."""
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM trace_entries ORDER BY id ASC").fetchall()

        expected_prev = self.GENESIS_HASH
        for row in rows:
            if row["prev_hash"] != expected_prev:
                return {"valid": False, "entries": len(rows), "broken_at_id": row["id"]}
            payload = {
                "negotiation_id": row["negotiation_id"],
                "round_num": row["round_num"],
                "timestamp": row["timestamp"],
                "buyer_message": json.loads(row["buyer_message_json"]),
                "belief": json.loads(row["belief_json"]) if row["belief_json"] else None,
                "candidates": json.loads(row["candidates_json"]) if row["candidates_json"] else [],
                "selected_action": json.loads(row["selected_action_json"]),
                "certificate": json.loads(row["certificate_json"]),
                "security_events": json.loads(row["security_events_json"]),
                "latency_ms": round(float(row["latency_ms"]), 3),
            }
            canonical = json.dumps(payload, sort_keys=True)
            expected_hash = hashlib.sha256(f"{expected_prev}:{canonical}".encode("utf-8")).hexdigest()
            if row["entry_hash"] != expected_hash:
                return {"valid": False, "entries": len(rows), "broken_at_id": row["id"]}
            expected_prev = row["entry_hash"]

        return {
            "valid": True,
            "entries": len(rows),
            "head_hash": expected_prev,
            "note": "Tamper-evident SHA-256 chain verified intact.",
        }

    def list_sessions(self, limit: int = 100) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM sessions ORDER BY updated_at DESC LIMIT ?", (limit,)
            ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["items"] = json.loads(d.pop("items_json") or "[]")
            d["deal"] = json.loads(d.pop("deal_json") or "null")
            d["summary"] = json.loads(d.pop("summary_json") or "{}")
            out.append(d)
        return out

    def get_session_traces(self, negotiation_id: str) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM trace_entries WHERE negotiation_id = ? ORDER BY id ASC",
                (negotiation_id,),
            ).fetchall()
        out = []
        for r in rows:
            out.append(
                {
                    "id": r["id"],
                    "negotiation_id": r["negotiation_id"],
                    "round": r["round_num"],
                    "timestamp": r["timestamp"],
                    "buyer_message": json.loads(r["buyer_message_json"]),
                    "belief": json.loads(r["belief_json"]) if r["belief_json"] else None,
                    "candidates": json.loads(r["candidates_json"]) if r["candidates_json"] else [],
                    "twin_snapshot": json.loads(r["twin_snapshot_json"]) if r["twin_snapshot_json"] else None,
                    "selected_action": json.loads(r["selected_action_json"]),
                    "certificate": json.loads(r["certificate_json"]),
                    "security_events": json.loads(r["security_events_json"]),
                    "latency_ms": r["latency_ms"],
                    "prev_hash": r["prev_hash"],
                    "entry_hash": r["entry_hash"],
                }
            )
        return out

    def list_security_events(self, limit: int = 100) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT negotiation_id, round_num, timestamp, security_events_json, certificate_json "
                "FROM trace_entries ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        events = []
        for r in rows:
            sec = json.loads(r["security_events_json"] or "[]")
            cert = json.loads(r["certificate_json"] or "{}")
            for ev in sec:
                events.append(
                    {
                        "negotiation_id": r["negotiation_id"],
                        "round": r["round_num"],
                        "timestamp": r["timestamp"],
                        "offer_id": cert.get("offer_id"),
                        **ev,
                    }
                )
        return events

    def save_benchmark_run(
        self,
        run_id: str,
        suite_name: str,
        seller_name: str,
        seed: int,
        num_cases: int,
        summary: Dict[str, Any],
        cases: List[Dict[str, Any]],
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO benchmark_runs (
                    run_id, created_at, suite_name, seller_name, seed, num_cases, summary_json, cases_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    now,
                    suite_name,
                    seller_name,
                    seed,
                    num_cases,
                    json.dumps(summary),
                    json.dumps(cases),
                ),
            )
        self.event_bus.publish(
            "benchmark_complete",
            {"run_id": run_id, "suite_name": suite_name, "seller_name": seller_name, "summary": summary},
        )

    def list_benchmark_runs(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT run_id, created_at, suite_name, seller_name, seed, num_cases, summary_json "
                "FROM benchmark_runs ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            {
                "run_id": r["run_id"],
                "created_at": r["created_at"],
                "suite_name": r["suite_name"],
                "seller_name": r["seller_name"],
                "seed": r["seed"],
                "num_cases": r["num_cases"],
                "summary": json.loads(r["summary_json"]),
            }
            for r in rows
        ]

    def export_sessions_csv(self) -> str:
        sessions = self.list_sessions(limit=1000)
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "negotiation_id",
                "mode",
                "buyer_style",
                "status",
                "ended_reason",
                "rounds",
                "total_list_price",
                "final_price",
                "realized_profit",
                "margin_kept",
                "value_score",
                "policy_violations",
                "truth_violations",
                "security_event_count",
                "avg_latency_ms",
            ]
        )
        for s in sessions:
            writer.writerow(
                [
                    s["negotiation_id"],
                    s["mode"],
                    s["buyer_style"],
                    s["status"],
                    s["ended_reason"],
                    s["rounds"],
                    s["total_list_price"],
                    s["final_price"],
                    s["realized_profit"],
                    round(s["margin_kept"], 4),
                    round(s["value_score"], 4),
                    s["policy_violations"],
                    s["truth_violations"],
                    s["security_event_count"],
                    round(s["avg_latency_ms"], 2),
                ]
            )
        return buf.getvalue()

    def overview_metrics(self) -> Dict[str, Any]:
        sessions = self.list_sessions(limit=1000)
        completed = [s for s in sessions if s["status"] in ("completed", "deal", "no_deal")]
        deals = [s for s in completed if s["ended_reason"] == "deal"]
        n = len(completed)
        avg_margin = sum(s["margin_kept"] for s in deals) / len(deals) if deals else 0.0
        avg_rounds = sum(s["rounds"] for s in completed) / n if n else 0.0
        avg_latency = sum(s["avg_latency_ms"] for s in completed) / n if n else 0.0
        return {
            "total_sessions": len(sessions),
            "completed_negotiations": n,
            "successful_deals": len(deals),
            "deal_completion_rate": (len(deals) / n) if n else 0.0,
            "total_realized_profit": sum(s["realized_profit"] for s in deals),
            "average_margin_kept": round(avg_margin, 4),
            "policy_violations": sum(s["policy_violations"] for s in completed),
            "truth_violations": sum(s["truth_violations"] for s in completed),
            "average_rounds": round(avg_rounds, 2),
            "average_latency_ms": round(avg_latency, 2),
            "security_events": sum(s["security_event_count"] for s in sessions),
            "recent_sessions": sessions[:10],
            "benchmark_runs": self.list_benchmark_runs(limit=10),
        }
