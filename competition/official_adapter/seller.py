"""Official IIT Bombay Techfest PS2 competition adapter entry point.

Exposes `Seller` directly for `harness.py` and `evaluate.py`:
    python evaluate.py --seller ..\\..\\NeuroSymbioCommerce\\competition\\official_adapter\\seller.py
"""

from __future__ import annotations

import sys
from pathlib import Path

_BACKEND_DIR = Path(__file__).resolve().parents[2] / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from seller_agent import NeuroSymbioSeller

Seller = NeuroSymbioSeller
__all__ = ["Seller", "NeuroSymbioSeller"]
