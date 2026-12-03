"""FastAPI entry point for NeuroSymbioCommerce Command Center."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

_BACKEND_DIR = Path(__file__).resolve().parents[1]
_PROJECT_ROOT = _BACKEND_DIR.parent
for p in (str(_BACKEND_DIR), str(_PROJECT_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

load_dotenv(_PROJECT_ROOT / ".env")

from app.api.routes import router  # noqa: E402
from app.core.config import AppConfig  # noqa: E402

cfg = AppConfig.from_env()

app = FastAPI(
    title="NeuroSymbioCommerce API",
    description="AI-Catalyzed Trustworthy Autonomous Negotiation & Strategic Profit Optimization Ecosystem (Team TECH AVERIX)",
    version="1.0.0",
)

cors_raw = os.getenv("NSC_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
allow_origins = [o.strip() for o in cors_raw.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
