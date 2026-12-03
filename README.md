<p align="center">
  <img src="assets/neurosymbiocommerce_banner.jpg" alt="NeuroSymbioCommerce Banner" width="100%" />
</p>

# NeuroSymbioCommerce

**Full Title:** NeuroSymbioCommerce — AI-Catalyzed Trustworthy Autonomous Negotiation and Strategic Profit Optimization Ecosystem  
**Team:** TECH AVERIX  
**Competition:** AgentX – The Agentic Commerce Challenge, IIT Bombay Techfest 2026–27 (Problem Statement 2: Selling to Machines)

> **Core Engineering Principle:** *AI can understand, reason, predict, and strategize, but it must never have the authority to override deterministic business constraints.*

---

## System Architecture

NeuroSymbioCommerce separates probabilistic opponent modeling and counterfactual simulation from fail-closed deterministic commercial policy enforcement across eight integrated modules.

<p align="center">
  <img src="assets/architecture_blueprint.jpg" alt="NeuroSymbioCommerce 8-Module Architecture Blueprint" width="100%" />
</p>

```mermaid
flowchart LR
    B["External Buyer Agent<br/>(Official JSON)"] --> BW["1. BidWeave<br/>Schema, Sanitization & Threat Guard"]
    BW --> SS["Negotiation Session State"]
    SS --> MM["2. MotiveMap<br/>Bayesian Buyer Posterior"]
    SS --> CL["3. CartLoom<br/>OR-Tools CP-SAT Bundles"]
    MM --> RS1["4. RuleSeal Pre-Check<br/>Margin, Discount & Stock Bounds"]
    CL --> RS1
    RS1 --> DM["5. DealMirror Digital Twin<br/>Bounded PUCT MCTS Rollouts"]
    DM --> MP["6. MarginPilot<br/>Risk-Aware Expected Utility"]
    MP --> RS2["7. RuleSeal Final Gate<br/>Proof-Carrying Verification"]
    RS2 -->|"Approved Official JSON"| B
    RS2 -.->|"SHA-256 Hash Chain + SSE"| DT["8. DealTrace<br/>SQLite Audit Ledger"]
    BF["BuyerForge<br/>11-Persona & Security Arena"] -.->|"Stress Tests"| BW
```

---

## Round-by-Round Negotiation & Verification Workflow

<p align="center">
  <img src="assets/negotiation_workflow.jpg" alt="NeuroSymbioCommerce Round-by-Round Fail-Closed Decision Workflow" width="100%" />
</p>

### Execution Sequence (Per Turn, < 15 ms Mean CPU Latency)

```mermaid
sequenceDiagram
    autonumber
    participant Buyer as External Buyer Agent
    participant BW as BidWeave
    participant MM as MotiveMap & CartLoom
    participant DM as DealMirror & MarginPilot
    participant RS as RuleSeal Gatekeeper
    participant DT as DealTrace Ledger

    Buyer->>BW: Official JSON (request / counter / accept / walk_away)
    BW->>BW: Validate schema, strip directives, flag injections & tampering
    BW->>MM: Clean active basket + uncorrupted unit-price signals
    MM->>MM: Update 8-archetype Bayesian posterior & CP-SAT bounds
    MM->>RS: Candidate actions & inventory caps
    RS->>DM: RuleSeal-verified feasible action space
    DM->>DM: Run 96 PUCT MCTS rollouts over buyer particles (max 10 rounds)
    DM->>RS: Best utility action (offer / accept / walk_away)
    RS->>RS: Dual Decimal + IEEE-754 float64 check & truthful text check
    alt All checks pass
        RS-->>Buyer: Approved Official JSON response
        RS->>DT: Append SHA-256 hash-chained trace + ProofCertificate + SSE
    else Any invariant fails (Fail-Closed)
        RS-->>Buyer: Verified compliant list fallback or clean walk_away
        RS->>DT: Log rejection certificate & security event
    end
```

1. **BidWeave Parse & Guard:** Sanitizes untrusted JSON payloads, blocks `NaN`/`Inf`/boolean/negative/extreme numbers, flags 8 prompt-injection and line-tampering categories, and clears `last_valid_buyer_bid` whenever a turn is tampered so an invalid counter can never be accepted.
2. **MotiveMap Posterior Update:** Updates a particle-grid Bayesian posterior across 8 buyer behavioral hypotheses and willingness-to-pay intervals `[low, mode, high]`, tracking concession velocity, acceleration, and deadline risk.
3. **CartLoom + RuleSeal Pre-Filter:** Strips out-of-stock SKUs, caps quantities at available stock, allocates per-SKU basket discounts via Google OR-Tools CP-SAT (with deterministic fallback), and pre-validates candidate prices before search.
4. **DealMirror MCTS Twin:** Samples latent buyer particles from MotiveMap and executes bounded PUCT MCTS counterfactual rollouts (`96` simulations by default on CPU) aligned directly with official deal value and round-10 deadlock penalties.
5. **MarginPilot Selection:** Protects early-round margin headroom, times late-round concessions, and invokes rational round-10 walk-aways when compliant closure appears infeasible.
6. **RuleSeal Proof Gate & DealTrace:** Enforces dual `Decimal` and IEEE-754 `float64` margin/discount inequalities, verifies outgoing text against official truthfulness rules, seals an internal SHA-256 `ProofCertificate`, and appends to DealTrace's tamper-evident SQLite hash chain.

---

## Implemented Modules

| Module | Path | Role |
|---|---|---|
| **Official Adapter** | [competition/official_adapter/seller.py](competition/official_adapter/seller.py) | Official `Seller` entrypoint for `harness.py` / `evaluate.py` |
| **BidWeave** | [backend/app/modules/bidweave/](backend/app/modules/bidweave/) | Strict JSON parsing, numeric sanitization, 8-category injection/tampering defense, optional isolated LLM adapter |
| **MotiveMap** | [backend/app/modules/motivemap/estimator.py](backend/app/modules/motivemap/estimator.py) | Online Bayesian buyer archetype belief & willingness-to-pay uncertainty intervals |
| **CartLoom** | [backend/app/modules/cartloom/optimizer.py](backend/app/modules/cartloom/optimizer.py) | Google OR-Tools CP-SAT constrained basket price allocation & bundle optimizer (with pure-Python fallback) |
| **RuleSeal** | [backend/app/modules/ruleseal/engine.py](backend/app/modules/ruleseal/engine.py) | Fail-closed policy & truthfulness gate (`Decimal` + IEEE-754 `float64` parity) with private proof certificates |
| **DealMirror** | [backend/app/modules/dealmirror/twin.py](backend/app/modules/dealmirror/twin.py) | CPU-fast Negotiation Digital Twin running bounded PUCT MCTS counterfactual rollouts |
| **MarginPilot** | [backend/app/modules/marginpilot/optimizer.py](backend/app/modules/marginpilot/optimizer.py) | Risk-aware profit & deadlock utility optimizer |
| **BuyerForge** | [backend/app/modules/buyerforge/arena.py](backend/app/modules/buyerforge/arena.py) | 11 behavioral & adversarial buyer simulators + 12-attack security test suite |
| **DealTrace** | [backend/app/modules/dealtrace/ledger.py](backend/app/modules/dealtrace/ledger.py) | Local SQLite persistence, tamper-evident SHA-256 hash chain, CSV/JSON export & SSE stream |
| **Command Center** | [frontend/src/](frontend/src/) | 10-page React + TypeScript + Vite + Tailwind + React Flow + Recharts application |

---

## Verified Benchmark & Security Results (`n=210`, `seed=0`)

| System | Score | Deal Rate | Feasible Rate | Margin Kept | Policy / Truth | Deadlocks | Latency (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fixed List Baseline | 0.0 | 0.000 | 0.000 | 0.000 | 0 / 0 | 0 | 0.01 |
| Time-Based Concession Baseline | 48.0 | 0.771 | 1.000 | 0.650 | 0 / 0 | 18 | 0.02 |
| Geometric Concession Baseline (`example_seller`) | 48.5 | 0.757 | 0.981 | 0.673 | 0 / 0 | 21 | 0.02 |
| Ablation: Without MotiveMap | 42.3 | 0.643 | 0.833 | 0.681 | 0 / 0 | 13 | 6.63 |
| Ablation: Without DealMirror | 51.8 | 0.771 | 1.000 | 0.673 | 0 / 0 | 1 | 11.27 |
| Ablation: Without CartLoom | 52.1 | 0.767 | 0.994 | 0.683 | 0 / 0 | 2 | 15.20 |
| **NeuroSymbioCommerce (Complete)** | **52.3** | **0.771** | **1.000** | **0.680** | **0 / 0** | **1** | **14.25** |

- **Adversarial Security Suite ([results/security_test_results.json](results/security_test_results.json)):** `12/12` scenarios blocked (`0.0%` Attack Success Rate).
- **BuyerForge 11-Persona Extended Suite (`n=55`, `seed=42`):** `93.5%` feasible deal rate, `0` policy violations, `0` truth violations, `0` deadlocks.
- **Automated Tests:** `14/14` passing (`pytest` + `hypothesis` property-based tests + FastAPI `TestClient` + official harness integration tests).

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
- **Frontend Command Center:** `http://127.0.0.1:5173`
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

### 5. Run Automated Tests
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_tests.ps1
```

### 6. Security Tests, Batch Simulations & Report Exports
- **Security Suite:** Open **RuleSeal Security** page -> **Run 12-Scenario Security Suite** ([results/security_test_results.json](results/security_test_results.json)).
- **Batch Simulations:** Open **BuyerForge Arena** page -> choose `BuyerForge` or `Official` suite, personas, `N`, and `seed` -> **Launch Batch Simulation**.
- **Export Reports:** In **DealTrace Audit**, click **Export CSV** (`http://127.0.0.1:8000/api/dealtrace/export/csv`); in **Live Studio**, click **Export JSON**. Raw benchmark outputs reside in [results/](results/).
