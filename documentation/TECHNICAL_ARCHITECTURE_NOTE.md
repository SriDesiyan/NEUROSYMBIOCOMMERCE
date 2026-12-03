# NeuroSymbioCommerce — One-Page Technical Architecture Note

**Team:** TECH AVERIX | **Competition:** AgentX – IIT Bombay Techfest 2026–27 (PS2: Selling to Machines)  
**Core Principle:** *AI can understand, reason, predict, and strategize, but it must never have the authority to override deterministic business constraints.*

## 1. End-to-End Decision Architecture

```mermaid
flowchart LR
    B["External Buyer Agent"] -->|"Official JSON"| BW["BidWeave<br/>Schema, Sanitization & Threat Detection"]
    BW --> SS["Negotiation Session State"]
    SS --> MM["MotiveMap<br/>Bayesian Buyer Belief & WTP Interval"]
    SS --> CL["CartLoom<br/>OR-Tools CP-SAT Basket & Price Allocator"]
    MM --> RS1["RuleSeal Pre-Check<br/>Margin, Discount, Stock Bounds"]
    CL --> RS1
    RS1 --> DM["DealMirror Digital Twin<br/>Bounded PUCT MCTS Rollouts"]
    DM --> MP["MarginPilot<br/>Risk-Aware Expected Utility Optimizer"]
    MP --> RS2["RuleSeal Final Gate<br/>Proof-Carrying Verification & Truthfulness Lock"]
    RS2 -->|"Official JSON"| B
    RS2 -.->|"SHA-256 Hash Chain"| DT["DealTrace<br/>SQLite Audit & SSE Stream"]
```

## 2. Computational Pipeline & Guarantees

1. **BidWeave (Untrusted Boundary):** Validates incoming payloads against strict JSON/numeric types (`NaN`/`Inf`/boolean/negative/extreme overflow protection), strips embedded system/tag directives, classifies 8 injection/tampering categories (instruction override, fake system/manager directives, JSON smuggling, confidential cost exfiltration, item/quantity tampering), and isolates clean per-SKU pricing signals from tampered lines. An optional external LLM intent adapter is disabled by default and never receives confidential costs or floor bounds.
2. **MotiveMap (Online Bayesian Opponent Model):** Updates a calibrated discrete particle grid across 8 buyer archetypes and reservation ratios `[0.50, 1.00]` after every turn using bid velocity, concession acceleration, rejected seller anchors, and security signals—yielding a posterior WTP interval `[low, mode, high]`, deadline estimate, and confidence score in `< 0.5 ms`.
3. **CartLoom (OR-Tools CP-SAT Optimizer):** Filters out-of-stock SKUs, caps quantities at verified inventory, solves constrained integer price allocation (`cp_model.CpModel`) across multi-item baskets to preserve per-SKU margin floors while matching target basket totals, and computes complementary in-stock bundle recommendations (with exact pure-Python fallback if OR-Tools is absent).
4. **DealMirror (Negotiation Digital Twin):** Runs bounded PUCT Monte Carlo Tree Search (default 96 simulations, CPU-only, deterministic seeds, `< 20 ms` mean latency) over `MotiveMap`'s particle cloud. Every candidate entering the tree is pre-cleared by `RuleSeal`. Rollouts model multi-round buyer concessions, early-deadline exits, and round-10 deadlock penalties (`-0.25`) directly aligned with official evaluation scoring.
5. **MarginPilot (Strategic Profit Optimizer):** Evaluates `Action Utility = E[value] - 0.25 * P(deadlock) - risk_aversion * std(value) - round_cost`, protects early-round margin headroom against lowball anchoring, times late-round concessions cleanly, and triggers rational walk-aways on round 10 when compliant deal feasibility is unlikely.
6. **RuleSeal (Fail-Closed Authority):** Dual-checks exact `Decimal` and IEEE-754 `float64` floor inequalities (`cost / (1 - min_margin)` and `price * (1 - max_discount)`), verifies cumulative SKU quantities against inventory, generates truthful text strictly from verified structured figures (mirroring all `harness.check_text` checks plus confidential-leak prevention), and records a private `ProofCertificate`.
7. **DealTrace & BuyerForge:** Persists round-by-round evidence in SQLite with a tamper-evident SHA-256 hash chain, streams real-time SSE events to the React Command Center, and benchmarks against 11 behavioral/adversarial buyer personas plus 7 controlled baselines/ablations.
