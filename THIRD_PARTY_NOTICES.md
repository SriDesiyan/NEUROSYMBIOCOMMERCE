# Third-Party Notices and Attribution

NeuroSymbioCommerce is an original software system developed by **Team TECH AVERIX** for AgentX – The Agentic Commerce Challenge (IIT Bombay Techfest 2026–27, Problem Statement 2).

## 1. Original Contributions by Team TECH AVERIX
All source files under `D:\NEUROSYMBIOCOMMERCE\NeuroSymbioCommerce\` are original works unless explicitly noted below, including:
- `BidWeave`: Secure JSON protocol parser, input sanitizer, injection detector, and confidential leak filter.
- `MotiveMap`: Bayesian buyer strategy belief estimator, concession feature tracker, and uncertainty-interval reservation model.
- `DealMirror`: CPU-fast seller-side Negotiation Digital Twin with bounded PUCT MCTS, counterfactual rollout simulator, and tree serializer.
- `MarginPilot`: Policy-aware expected-profit and deadlock-calibrated utility optimizer.
- `CartLoom`: Constrained product bundle, partial-stock, and discount allocation optimizer (integrating Google OR-Tools CP-SAT with pure-Python fallback).
- `RuleSeal`: Fail-closed deterministic commercial policy and truthfulness verification engine with proof-carrying offer certificates.
- `BuyerForge`: Local adversarial and behavioral buyer simulation arena (wrapping official starter-kit buyers without altering them).
- `DealTrace`: Local SQLite persistence, SHA-256 tamper-evident audit hash chain, and real-time SSE telemetry.
- Frontend Command Center (`frontend/`): Original React + TypeScript + Vite + React Flow + Recharts enterprise application.

## 2. Official Competition Starter Kit (Unmodified External Dependency)
- **Source:** `ps2-selling-to-machines-no-rezolve/ps2-selling-to-machines/` (Techfest IIT Bombay 2026–27 PS2 Starter Kit).
- **Usage:** Read-only store catalog (`store.csv`), policy (`policy.json`), evaluation harness (`harness.py`), rule-based test bots (`buyers.py`), and scoring script (`evaluate.py`).

## 3. Installable Third-Party Open-Source Libraries
- **Google OR-Tools** (`ortools`, Apache License 2.0, Copyright Google LLC) — studied via `or-tools-main/` and consumed via official Python package (`ortools.sat.python.cp_model`) inside `CartLoom`.
- **FastAPI / Pydantic / Uvicorn / NumPy / SciPy / Pytest / Hypothesis / SQLite / React / Vite / Tailwind CSS / React Flow (`@xyflow/react`) / Recharts / Lucide** — standard open-source dependencies used under their respective MIT/Apache/BSD/ISC licenses.

## 4. Academic & Architectural References (Conceptual Only — No Source Copied)
- **MCTS-guided-LLM-Negotiation** (MIT License, 2026 NegotiationLLM contributors, `MCTS-guided-LLM-Negotiation-master/`): Studied conceptually for PUCT selection, open-loop realization pooling, and opponent-state-conditioned rollouts. Reimplemented independently in Python for seller-side CPU execution without LLM rollouts or LoRA weights.
- **AgenticPay** (MIT License, 2025 SAIL-Lab, `AgenticPay-main/`): Studied conceptually for multi-product negotiation state representation and multi-objective negotiation scoring.
- **AgentDojo** (MIT License, 2024 ETH Zurich / Invariant Labs, `agentdojo-main/`): Studied conceptually for prompt-injection attack taxonomy and security robustness benchmarking methodology.
- **DealScout** (MIT License noted in README, 2024 HackNYU, `DealScout-main/`): Studied conceptually for FastAPI + SSE negotiation streaming; zero code, UI, or database schema reused.
