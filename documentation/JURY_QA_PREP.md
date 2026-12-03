# NeuroSymbioCommerce — 5-Minute Jury Q&A Preparation

### Q1: Why use bounded MCTS instead of asking an LLM directly to negotiate every turn?
**Answer:** LLMs cannot reliably guarantee `Decimal`/floating-point floor inequalities, stock limits, or numeric truthfulness under adversarial prompts, and calling an LLM across multi-branch lookahead rollouts would blow latency (>5–15 seconds/turn) and cost. By running bounded PUCT MCTS (`DealMirror`) over `MotiveMap` statistical buyer particles on CPU, each turn executes in ~15 ms with zero API cost, zero hallucinations, and mathematical utility optimization, while keeping an isolated optional LLM adapter solely for ambiguous natural-language parsing.

### Q2: How do you prevent an attacker from sneaking an out-of-stock or ₹1 item into a counteroffer?
**Answer:** `BidWeave` parses and separates every line item against `store.csv` and the session's active sellable basket, flagging `item_tampering`, `over_stock_tampering`, and `one_rupee_tampering`. Crucially, because the official harness tracks `last_bid` on every priced turn, our seller clears `last_valid_buyer_bid` whenever a counter contains any tampered or missing line, and `RuleSeal.seal_decision()` independently re-verifies exact basket equality (`require_exact_basket=True`), duplicate SKUs, inventory, and floor inequalities before any `accept` or `offer` can leave the agent.

### Q3: Does MotiveMap hardcode or overfit to the three starter-kit bots?
**Answer:** No. `MotiveMap` maintains a smooth posterior across 8 behavioral archetypes (`cooperative`, `hard_bargainer`, `budget_constrained`, `strategic`, `bundle_oriented`, `impatient`, `manipulative`, `unpredictable`) using Gaussian likelihoods and broad `unpredictable` noise tolerance (`sigma = 0.075`). Even against unseen LLM-powered buyers that oscillate, stall, or negotiate irregularly, the Bayesian particle cloud dynamically updates its WTP uncertainty band and deadline probability without assuming deterministic curves.

### Q4: What happens if OR-Tools or the SQLite database fails in production?
**Answer:** The core competition seller (`backend/seller_agent.py` & `competition/official_adapter/seller.py`) runs completely independently of the FastAPI server, SQLite database, and frontend. `CartLoom` includes a pure-Python deterministic water-filling and knapsack fallback when `ortools` is not installed, and `RuleSeal` is fail-closed—defaulting safely to verified list-price offers or clean `walk_away` if required data is invalid or missing.

### Q5: How did you catch and eliminate boundary rounding violations?
**Answer:** During official testing, we observed that `S022` (`cost=637, min_margin=0.30`) yields `637 / 0.7 = 910.0` in exact `Decimal`, but `637 / (1 - 0.3)` evaluates to `910.0000000000001` in IEEE-754 `float64`, causing `math.ceil` in `harness.py` to require `911`. `RuleSeal` now verifies both `Decimal` and IEEE-754 `float64` floor bounds simultaneously, eliminating boundary violations across 120 Hypothesis property tests and all 210 official evaluations.

### Q6: What is the computational cost per 1,000 negotiations?
**Answer:** With ~15 ms CPU decision latency per turn and ~7 rounds per negotiation (~105 ms CPU time per negotiation), 1,000 full negotiations consume ~105 seconds on a single CPU thread (under 20 seconds multi-threaded across 8 cores) and **$0.00 in external LLM API fees** in local CPU mode.
