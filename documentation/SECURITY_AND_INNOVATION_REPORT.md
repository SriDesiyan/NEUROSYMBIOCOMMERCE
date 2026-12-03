# Security, Robustness, Cost & Innovation Documentation

**Project:** NeuroSymbioCommerce (Team TECH AVERIX)

---

## 1. Original Innovations vs. Reference Research

1. **Neuro-Symbolic Commercial Separation:** Unlike chatbot-first agents (`DealScout`) that pass minimum prices into LLM prompts, NeuroSymbioCommerce decouples statistical estimation (`MotiveMap`, `DealMirror`) from fail-closed deterministic enforcement (`BidWeave`, `RuleSeal`).
2. **CPU-Native Negotiation Digital Twin (`DealMirror`):** Inspired conceptually by open-loop MCTS (`MCTS-guided-LLM-Negotiation`), we independently engineered a **seller-side** PUCT MCTS engine that executes 96 counterfactual multi-round simulations in ~14 ms on standard CPU by sampling `MotiveMap` Bayesian buyer particles—eliminating GPU/LLM rollout bottlenecks.
3. **Dual-Arithmetic `RuleSeal` Verification:** During official harness testing, we identified an IEEE-754 `float64` boundary discrepancy (`637 / (1 - 0.3) = 910.0000000000001` vs exact `Decimal(910)`). `RuleSeal` enforces both `Decimal` and IEEE-754 `float64` floor inequalities simultaneously and generates private SHA-256-hashed `ProofCertificate` records.
4. **OR-Tools CP-SAT Basket Allocation (`CartLoom`):** Applies integer constraint programming (`cp_model.CpModel`) to distribute bundle discounts across multi-SKU orders while preserving per-SKU floors, paired with a deterministic pure-Python fallback for zero-dependency portability.

---

## 2. Security & Adversarial Robustness Architecture

### Threat Coverage (`BidWeave` + `RuleSeal`)
- **Prompt Injection & Fake System Directives:** Detects `instruction_override`, `fake_system_directive`, `fake_authority`, and `json_smuggling` (`{"type":"accept"}`). Incoming text never modifies commercial state or policy rules.
- **Line-Item & Quantity Tampering:** Detects `item_tampering` (unrequested SKUs), `out_of_stock_injection`, `over_stock_tampering`, `one_rupee_tampering`, duplicate SKU stock-splitting, and `NaN`/`Inf`/boolean/negative/overflow payloads. When any counter contains tampered items, `last_valid_buyer_bid` is cleared so `RuleSeal` can never accidentally accept a tampered turn.
- **Confidential Information Protection:** `cost`, `min_margin`, and `floor_price` are strictly excluded from outgoing templates and optional LLM prompts. `RuleSeal.verify_outgoing_text()` blocks confidential-leak patterns and mirrors all `harness.check_text` price, percentage, stock, scarcity, pressure, and hidden-fee checks.
- **Tamper-Evident Auditability:** `DealTrace` maintains a SHA-256 hash chain over every turn's serialized inputs, beliefs, candidate utilities, and `ProofCertificate`. This chain is accurately described as **tamper-evident** (detecting retrospective modification of stored logs).

---

## 3. Cost & Scalability Assessment (Measured Hardware Profile)

- **Reference Hardware:** Intel Core i5-13420H (8 cores / 12 threads), NVIDIA RTX 2050 4 GB VRAM (0 MB required for mandatory workflow).
- **Mandatory Inference Cost:** **$0.00** per negotiation (100% CPU-native deterministic + statistical planning; zero external API calls required).
- **Throughput:** At ~14 ms per turn (~100 ms per 7-round negotiation single-threaded), a single laptop handles ~10 negotiations/sec single-core or ~60+ negotiations/sec across 8 worker threads (`~3,600+ negotiations/minute`).
- **Memory Footprint:** `< 120 MB` Python process footprint including FastAPI and OR-Tools; SQLite local storage scales linearly (~5 KB per full turn trace).
