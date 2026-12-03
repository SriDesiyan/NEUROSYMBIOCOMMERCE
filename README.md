# NeuroSymbioCommerce

**Full Title:** NeuroSymbioCommerce — AI-Catalyzed Trustworthy Autonomous Negotiation and Strategic Profit Optimization Ecosystem  
**Team:** TECH AVERIX  
**Competition:** AgentX – The Agentic Commerce Challenge, IIT Bombay Techfest 2026–27 (Problem Statement 2: Selling to Machines)

> **Core Engineering Principle:** *AI can understand, reason, predict, and strategize, but it must never have the authority to override deterministic business constraints.*

---

## Architecture & Modules

| Module | Path | Role |
|---|---|---|
| **Official Adapter** | [competition/official_adapter/seller.py](file:///D:/NEUROSYMBIOCOMMERCE/NeuroSymbioCommerce/competition/official_adapter/seller.py) | Official `Seller` entrypoint for `harness.py` / `evaluate.py` |
| **BidWeave** | [backend/app/modules/bidweave/](file:///D:/NEUROSYMBIOCOMMERCE/NeuroSymbioCommerce/backend/app/modules/bidweave/) | Strict JSON parsing, numeric sanitization, 8-category injection/tampering defense, optional isolated LLM adapter |
| **MotiveMap** | [backend/app/modules/motivemap/estimator.py](file:///D:/NEUROSYMBIOCOMMERCE/NeuroSymbioCommerce/backend/app/modules/motivemap/estimator.py) | Online Bayesian buyer archetype belief & willingness-to-pay uncertainty intervals |
| **CartLoom** | [backend/app/modules/cartloom/optimizer.py](file:///D:/NEUROSYMBIOCOMMERCE/NeuroSymbioCommerce/backend/app/modules/cartloom/optimizer.py) | Google OR-Tools CP-SAT constrained basket price allocation & bundle optimizer (with pure-Python fallback) |
| **RuleSeal** | [backend/app/modules/ruleseal/engine.py](file:///D:/NEUROSYMBIOCOMMERCE/NeuroSymbioCommerce/backend/app/modules/ruleseal/engine.py) | Fail-closed policy & truthfulness gate (`Decimal` + IEEE-754 `float64` parity) with private proof certificates |
| **DealMirror** | [backend/app/modules/dealmirror/twin.py](file:///D:/NEUROSYMBIOCOMMERCE/NeuroSymbioCommerce/backend/app/modules/dealmirror/twin.py) | CPU-fast Negotiation Digital Twin running bounded PUCT MCTS counterfactual rollouts |
| **MarginPilot** | [backend/app/modules/marginpilot/optimizer.py](file:///D:/NEUROSYMBIOCOMMERCE/NeuroSymbioCommerce/backend/app/modules/marginpilot/optimizer.py) | Risk-aware profit & deadlock utility optimizer |
| **BuyerForge** | [backend/app/modules/buyerforge/arena.py](file:///D:/NEUROSYMBIOCOMMERCE/NeuroSymbioCommerce/backend/app/modules/buyerforge/arena.py) | 11 behavioral & adversarial buyer simulators + 12-attack security test suite |
| **DealTrace** | [backend/app/modules/dealtrace/ledger.py](file:///D:/NEUROSYMBIOCOMMERCE/NeuroSymbioCommerce/backend/app/modules/dealtrace/ledger.py) | Local SQLite persistence, tamper-evident SHA-256 hash chain, CSV/JSON export & SSE stream |
| **Command Center** | [frontend/src/](file:///D:/NEUROSYMBIOCOMMERCE/NeuroSymbioCommerce/frontend/src/) | 10-page React + TypeScript + Vite + Tailwind + React Flow + Recharts application |

---

## Confidentiality & External Service Policy

- **100% Local Mandatory Workflow:** All negotiation planning, optimization, simulation, auditing, and testing run locally on CPU with `$0` external API fees.
- **Optional External LLM Adapter (`NSC_LLM_ENABLED=false` by default):** Only activated if explicitly configured by the user in `.env`. When enabled for ambiguous buyer text interpretation, **only** the sanitized buyer utterance and public catalog fields (`sku`, `name`, `category`, `price`, `in_stock` boolean) are transmitted to `NSC_LLM_BASE_URL`; confidential product costs (`cost`), minimum margins (`min_margin`), and floor prices are **never** transmitted.

---

## Setup & Execution (Windows PowerShell)

### 1. First-Time Setup
```powershell
cd D:\NEUROSYMBIOCOMMERCE\NeuroSymbioCommerce
powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```

### 2. Start the Full Application (Single Command)
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start_all.ps1
```
- **Frontend Command Center:** Open `http://127.0.0.1:5173`
- **Backend FastAPI Docs:** `http://127.0.0.1:8000/docs`
- **Stopping the Application:** Close the spawned backend/frontend PowerShell windows or run `Stop-Process -Id <BackendPid>,<FrontendPid>` (printed at launch).

### 3. Start a Live Negotiation
1. Open `http://127.0.0.1:5173` and click **Live Studio** in the sidebar.
2. Select SKU(s), quantity, buyer mode (`Manual Jury / Human Tester` or any of the 11 `BuyerForge`/official personas), and click **Start Negotiation**.
3. Use **Advance**, **Auto Run**, or send manual buyer offers/injections; inspect the counterfactual tree on **DealMirror Twin** and proof records on **RuleSeal Security**.

### 4. Run Official Evaluator & Benchmarks
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_benchmark.ps1
```
Or invoke the official starter-kit evaluator directly (note: use relative `--seller` paths on Windows because `harness.load_class` splits on `:`):
```powershell
cd D:\NEUROSYMBIOCOMMERCE\ps2-selling-to-machines-no-rezolve\ps2-selling-to-machines
D:\NEUROSYMBIOCOMMERCE\NeuroSymbioCommerce\.venv\Scripts\python.exe evaluate.py --seller ..\..\NeuroSymbioCommerce\competition\official_adapter\seller.py --no-baseline --log ..\..\NeuroSymbioCommerce\results\official_transcripts.jsonl
```

### 5. Run Automated Tests (Unit, Property-Based, Security, API & Official Harness)
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_tests.ps1
```

### 6. Run Security Tests, Batch Simulations & Export Reports
- **Security Suite:** Open **RuleSeal Security** page -> **Run 12-Scenario Security Suite** (outputs also saved to [results/security_test_results.json](file:///D:/NEUROSYMBIOCOMMERCE/NeuroSymbioCommerce/results/security_test_results.json)).
- **Batch Simulations:** Open **BuyerForge Arena** page -> choose `BuyerForge` or `Official` suite, personas, `N`, and `seed` -> **Launch Batch Simulation**.
- **Export Reports:** In **DealTrace Audit**, click **Export CSV** (or fetch `http://127.0.0.1:8000/api/dealtrace/export/csv`); in **Live Studio**, click **Export JSON**. Raw benchmark outputs reside in [results/](file:///D:/NEUROSYMBIOCOMMERCE/NeuroSymbioCommerce/results/).
