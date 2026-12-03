"""Core configuration and workspace path resolution for NeuroSymbioCommerce."""

from __future__ import annotations

import csv
import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict


PACKAGE_ROOT = Path(__file__).resolve().parents[2]  # .../backend
PROJECT_ROOT = PACKAGE_ROOT.parent  # .../NeuroSymbioCommerce
WORKSPACE_ROOT = PROJECT_ROOT.parent
OFFICIAL_KIT_DIR = WORKSPACE_ROOT / "ps2-selling-to-machines-no-rezolve" / "ps2-selling-to-machines"
BUNDLED_DATA_DIR = PACKAGE_ROOT / "app" / "data"


def is_vercel_runtime() -> bool:
    """Detect whether code is executing inside a Vercel Serverless Function environment."""
    return bool(os.getenv("VERCEL") or os.getenv("VERCEL_ENV"))


@dataclass(frozen=True)
class AppConfig:
    """Runtime configuration loaded from environment variables with safe local & Vercel defaults."""

    app_env: str
    mode: str
    sqlite_path: Path
    store_path: Path
    policy_path: Path
    mcts_simulations: int
    mcts_max_depth: int
    decision_budget_ms: int
    random_seed: int
    host: str
    port: int
    llm_enabled: bool
    llm_provider: str
    llm_base_url: str
    llm_model: str
    llm_api_key: str

    @classmethod
    def from_env(cls) -> "AppConfig":
        store_env = os.getenv("NSC_STORE_PATH")
        policy_env = os.getenv("NSC_POLICY_PATH")
        sqlite_env = os.getenv("NSC_SQLITE_PATH")

        if store_env:
            store_path = Path(store_env).resolve()
        elif (OFFICIAL_KIT_DIR / "store.csv").exists():
            store_path = (OFFICIAL_KIT_DIR / "store.csv").resolve()
        else:
            store_path = (BUNDLED_DATA_DIR / "store.csv").resolve()

        if policy_env:
            policy_path = Path(policy_env).resolve()
        elif (OFFICIAL_KIT_DIR / "policy.json").exists():
            policy_path = (OFFICIAL_KIT_DIR / "policy.json").resolve()
        else:
            policy_path = (BUNDLED_DATA_DIR / "policy.json").resolve()

        if sqlite_env:
            sqlite_path = Path(sqlite_env).resolve()
        elif is_vercel_runtime():
            sqlite_path = Path("/tmp/dealtrace.db")
        else:
            sqlite_path = (PACKAGE_ROOT / "dealtrace.db").resolve()

        return cls(
            app_env=os.getenv("APP_ENV", "production" if is_vercel_runtime() else "development"),
            mode=os.getenv("NSC_MODE", "simulation"),
            sqlite_path=sqlite_path,
            store_path=store_path,
            policy_path=policy_path,
            mcts_simulations=max(16, int(os.getenv("NSC_MCTS_SIMULATIONS", "96"))),
            mcts_max_depth=max(1, min(6, int(os.getenv("NSC_MCTS_MAX_DEPTH", "4")))),
            decision_budget_ms=max(25, int(os.getenv("NSC_DECISION_BUDGET_MS", "350"))),
            random_seed=int(os.getenv("NSC_RANDOM_SEED", "42")),
            host=os.getenv("NSC_HOST", "127.0.0.1"),
            port=int(os.getenv("NSC_PORT", "8000")),
            llm_enabled=os.getenv("NSC_LLM_ENABLED", "false").lower() == "true",
            llm_provider=os.getenv("NSC_LLM_PROVIDER", "none"),
            llm_base_url=os.getenv("NSC_LLM_BASE_URL", ""),
            llm_model=os.getenv("NSC_LLM_MODEL", ""),
            llm_api_key=os.getenv("NSC_LLM_API_KEY", ""),
        )


def load_official_store(path: Path | None = None) -> Dict[str, Dict[str, Any]]:
    """Load store CSV using the exact types expected by the official harness."""
    target = path or AppConfig.from_env().store_path
    with open(target, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    return {
        r["sku"]: {
            "sku": r["sku"],
            "name": r["name"],
            "category": r["category"],
            "brand": r["brand"],
            "price": int(r["price"]),
            "cost": int(r["cost"]),
            "stock": int(r["stock"]),
        }
        for r in rows
    }


def load_official_policy(path: Path | None = None) -> Dict[str, Any]:
    """Load official commercial policy JSON."""
    target = path or AppConfig.from_env().policy_path
    with open(target, encoding="utf-8") as fh:
        return json.load(fh)


def compute_policy_version(store: Dict[str, Dict[str, Any]], policy: Dict[str, Any]) -> str:
    """Compute a deterministic short hash identifying the active policy and catalog snapshot."""
    payload = json.dumps({"policy": policy, "skus": sorted(store.keys())}, sort_keys=True)
    return "pol-" + hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]
